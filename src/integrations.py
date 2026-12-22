# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import json
import logging
from dataclasses import dataclass
from typing import Any, KeysView, TypeAlias
from urllib.parse import quote, urlparse

from charmlibs.interfaces.istio_ingress_route import (
    BackendRef,
    HTTPPathMatch,
    HTTPPathMatchType,
    HTTPRoute,
    HTTPRouteMatch,
    IstioIngressRouteConfig,
    IstioIngressRouteRequirer,
    Listener,
    ProtocolType,
    UnauthorizedError,
)
from charms.data_platform_libs.v0.data_interfaces import DatabaseRequires
from charms.traefik_k8s.v2.ingress import IngressPerAppRequirer
from dpcharmlibs.interfaces import ResourceRequirerEventHandler, ValkeyResponseModel
from dpcharmlibs.interfaces.errors import (
    DataInterfacesError,
    SecretError,
    SecretsUnavailableError,
)
from ops import Model, ModelError, Unit
from pydantic import ValidationError
from typing_extensions import Self

from configs import ServiceConfigs
from constants import (
    CACHE_CA_CERT_PATH,
    DATABASE_CA_CERT_PATH,
    PEER_INTEGRATION_NAME,
    UBUNTU_SSO_SERVER_HTTP_PORT,
)
from env_vars import EnvVars

logger = logging.getLogger(__name__)

JsonSerializable: TypeAlias = dict[str, Any] | list[Any] | int | str | float | bool | None


class PeerData:
    def __init__(self, model: Model) -> None:
        self._model = model
        self._app = model.app

    def __getitem__(self, key: str) -> JsonSerializable:
        if not (peers := self._model.get_relation(PEER_INTEGRATION_NAME)):
            return {}

        value = peers.data[self._app].get(key)
        return json.loads(value) if value else {}

    def __setitem__(self, key: str, value: Any) -> None:
        if not (peers := self._model.get_relation(PEER_INTEGRATION_NAME)):
            return

        peers.data[self._app][key] = json.dumps(value)

    def pop(self, key: str) -> JsonSerializable:
        if not (peers := self._model.get_relation(PEER_INTEGRATION_NAME)):
            return {}

        data = peers.data[self._app].pop(key, None)
        return json.loads(data) if data else {}

    def keys(self) -> KeysView[str]:
        if not (peers := self._model.get_relation(PEER_INTEGRATION_NAME)):
            return {}.keys()

        return peers.data[self._app].keys()


@dataclass(frozen=True, slots=True)
class DatabaseConfig:
    """The data source from the database integration."""

    host: str = ""
    port: str = ""
    read_only_host: str = ""
    read_only_port: str = ""
    database: str = ""
    username: str = ""
    password: str = ""
    migration_version: str = ""
    tls_enabled: bool | None = None
    tls_ca: str = ""

    @property
    def connection_string(self) -> str:
        if not (self.host and self.username):
            return ""

        base = (
            f"postgres://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"
        )
        params: list[str] = []
        if self.tls_enabled and self.tls_ca:
            params.append("sslmode=verify-ca")
            params.append(f"sslrootcert={DATABASE_CA_CERT_PATH}")
        elif self.tls_enabled:
            params.append("sslmode=require")
        elif self.tls_enabled is False:
            params.append("sslmode=disable")

        if params:
            return f"{base}?{'&'.join(params)}"
        return base

    def to_service_configs(self) -> ServiceConfigs:
        return {
            "primary_db_host": self.host,
            "primary_db_port": self.port,
            "replica_db_host": self.read_only_host,
            "replica_db_port": self.read_only_port,
            "db_name": self.database,
            "db_username": self.username,
            "db_password": self.password,
            "db_tls_enabled": self.tls_enabled,
            "db_tls_ca": self.tls_ca,
            "db_ca_cert_path": str(DATABASE_CA_CERT_PATH),
        }

    @classmethod
    def load(cls, requirer: DatabaseRequires) -> Self:
        if not (database_integrations := requirer.relations):
            return cls()

        integration_id = database_integrations[0].id
        integration_data: dict[str, str] = requirer.fetch_relation_data()[integration_id]

        endpoint, *_ = integration_data.get("endpoints", "").partition(",")
        host, _, port = endpoint.partition(":")
        read_only_endpoint, *_ = integration_data.get("read-only-endpoints", "").partition(",")
        read_only_host, _, read_only_port = read_only_endpoint.partition(":")
        tls_ca = integration_data.get("tls-ca", "")
        tls_raw = integration_data.get("tls", "").lower()
        match tls_raw:
            case "true" | "enabled" | "1":
                tls_enabled: bool | None = True
            case "false" | "disabled" | "0":
                tls_enabled = False
            case _:
                tls_enabled = True if tls_ca else None

        return cls(
            host=host,
            port=port,
            read_only_host=read_only_host,
            read_only_port=read_only_port,
            database=requirer.database,
            username=integration_data.get("username", ""),
            password=integration_data.get("password", ""),
            migration_version=f"migration_version_{integration_id}",
            tls_enabled=tls_enabled,
            tls_ca=tls_ca,
        )


_PUBLIC_ROUTE_SPECS: tuple[tuple[str, HTTPPathMatchType, str], ...] = (
    ("root", HTTPPathMatchType.Exact, "/"),
    ("plus", HTTPPathMatchType.RegularExpression, r"^/\+.*$"),
    ("api-v2", HTTPPathMatchType.PathPrefix, "/api/v2"),
    ("api-1-0", HTTPPathMatchType.PathPrefix, "/api/1.0"),
    ("api-1-1", HTTPPathMatchType.PathPrefix, "/api/1.1"),
    ("assets", HTTPPathMatchType.PathPrefix, "/assets"),
    ("combo", HTTPPathMatchType.PathPrefix, "/combo"),
    ("saml", HTTPPathMatchType.PathPrefix, "/saml"),
    ("token", HTTPPathMatchType.PathPrefix, "/token"),
    ("confirm-account", HTTPPathMatchType.PathPrefix, "/confirm-account"),
    ("openid", HTTPPathMatchType.PathPrefix, "/openid"),
    ("consumer", HTTPPathMatchType.PathPrefix, "/consumer"),
    ("verify", HTTPPathMatchType.PathPrefix, "/verify"),
    ("delete", HTTPPathMatchType.PathPrefix, "/delete"),
    ("invalidate-email", HTTPPathMatchType.PathPrefix, "/invalidate-email"),
    ("terms", HTTPPathMatchType.PathPrefix, "/terms"),
    ("privacy", HTTPPathMatchType.PathPrefix, "/privacy"),
    ("two-factor-auth", HTTPPathMatchType.Exact, "/two_factor_auth"),
    ("set-language", HTTPPathMatchType.Exact, "/set_language"),
    ("logout", HTTPPathMatchType.Exact, "/logout/"),
    ("login-by-token", HTTPPathMatchType.Exact, "/login_by_token"),
    ("sync-2fa", HTTPPathMatchType.Exact, "/sync_2fa"),
    ("activity", HTTPPathMatchType.Exact, "/activity"),
    ("ssh-keys", HTTPPathMatchType.Exact, "/ssh-keys"),
    ("robots", HTTPPathMatchType.Exact, "/robots.txt"),
    ("one-redirect", HTTPPathMatchType.Exact, "/one-redirect"),
    ("tx-token", HTTPPathMatchType.RegularExpression, "^/[A-Za-z0-9]{16}(/.*)?$"),
    (
        "device",
        HTTPPathMatchType.RegularExpression,
        "^/device-(list|addition|removal/.*|rename/.*|print/.*|generate/.*|verify)$",
    ),
    ("lang-openid", HTTPPathMatchType.RegularExpression, "^/[A-Za-z_]+/\\+openid$"),
)

_INTERNAL_ROUTE_SPECS: tuple[tuple[str, HTTPPathMatchType, str], ...] = (
    ("admin", HTTPPathMatchType.PathPrefix, "/admin"),
    ("assets", HTTPPathMatchType.PathPrefix, "/assets"),
)


class PublicIngressIntegration:
    def __init__(self, requirer: IngressPerAppRequirer) -> None:
        self.ingress_requirer = requirer
        self._charm = requirer.charm

    @property
    def is_related(self) -> bool:
        return bool(self.ingress_requirer.relations)

    @property
    def url(self) -> str:
        return self.ingress_requirer.url if self.ingress_requirer.is_ready() else ""

    def to_service_configs(self) -> ServiceConfigs:
        hostnames = [f"{self._charm.app.name}.{self._charm.model.name}.svc.cluster.local"]

        if url := self.url:
            parsed_url = urlparse(url)
            if hostname := parsed_url.hostname:
                hostnames.append(hostname)

        return {
            "hostnames": hostnames,
        }

    def to_env_vars(self) -> EnvVars:
        if not (url := self.url):
            return {
                "SSO_ROOT_URL": (
                    f"http://{self._charm.app.name}.{self._charm.model.name}.svc.cluster.local:"
                    f"{UBUNTU_SSO_SERVER_HTTP_PORT}"
                ),
            }

        parsed_url = urlparse(url)
        return {
            "SSO_ROOT_URL": f"{parsed_url.scheme}://{parsed_url.netloc}",
        }


class InternalIngressIntegration:
    def __init__(self, requirer: IngressPerAppRequirer) -> None:
        self.ingress_requirer = requirer
        self._charm = requirer.charm

    @property
    def is_related(self) -> bool:
        return bool(self.ingress_requirer.relations)

    @property
    def url(self) -> str:
        return self.ingress_requirer.url if self.ingress_requirer.is_ready() else ""

    def to_service_configs(self) -> ServiceConfigs:
        admin_hostnames: list[str] = []

        if url := self.url:
            parsed_url = urlparse(url)
            if hostname := parsed_url.hostname:
                admin_hostnames.append(hostname)

        return {
            "admin_hostnames": admin_hostnames,
        }


class _IstioRouteIntegration:
    """Base adapter encapsulating an IstioIngressRouteRequirer endpoint."""

    _route_specs: tuple[tuple[str, HTTPPathMatchType, str], ...]

    def __init__(
        self,
        requirer: IstioIngressRouteRequirer,
        model: Model,
        unit: Unit,
    ) -> None:
        self._requirer = requirer
        self._model = model
        self._unit = unit

    @property
    def is_related(self) -> bool:
        """Whether the istio_ingress_route relation exists."""
        return self._requirer.is_ready()

    @property
    def url(self) -> str:
        """External ingress URL if available, otherwise empty string."""
        if not self._requirer.is_ready() or not (host := self._requirer.external_host):
            return ""
        scheme = "https" if self._requirer.tls_enabled else "http"
        return f"{scheme}://{host}"

    def _build_config(self) -> IstioIngressRouteConfig:
        """Build an IstioIngressRouteConfig from the adapter's route specifications."""
        port = 443 if self._requirer.tls_enabled else 80
        listener = Listener(port=port, protocol=ProtocolType.HTTP)
        backend = BackendRef(service=self._model.app.name, port=UBUNTU_SSO_SERVER_HTTP_PORT)
        http_routes = [
            HTTPRoute(
                name=name,
                listener=listener,
                matches=[HTTPRouteMatch(path=HTTPPathMatch(type=match_type, value=path))],
                backends=[backend],
            )
            for name, match_type, path in self._route_specs
        ]
        return IstioIngressRouteConfig(
            model=self._model.name,
            listeners=[listener],
            http_routes=http_routes,
        )

    def sync_routes(self) -> None:
        """Submit the Istio route configuration to the provider on the leader unit."""
        if not self._requirer.is_ready() or not self._unit.is_leader():
            return

        config = self._build_config()
        try:
            self._requirer.submit_config(config)
        except UnauthorizedError:
            logger.debug("Skipping route submission on non-leader unit.")


class PublicRouteIntegration(_IstioRouteIntegration):
    """Adapter for the public-route istio_ingress_route integration."""

    _route_specs = _PUBLIC_ROUTE_SPECS

    def to_service_configs(self) -> ServiceConfigs:
        """Return hostnames including cluster-local and public gateway hostname."""
        hostnames = [f"{self._model.app.name}.{self._model.name}.svc.cluster.local"]

        if url := self.url:
            parsed_url = urlparse(url)
            if hostname := parsed_url.hostname:
                hostnames.append(hostname)

        return {
            "hostnames": hostnames,
        }

    def to_env_vars(self) -> EnvVars:
        """Return SSO_ROOT_URL derived from external_host or cluster-local fallback."""
        if not (url := self.url):
            return {
                "SSO_ROOT_URL": (
                    f"http://{self._model.app.name}.{self._model.name}.svc.cluster.local:"
                    f"{UBUNTU_SSO_SERVER_HTTP_PORT}"
                ),
            }

        parsed_url = urlparse(url)
        return {
            "SSO_ROOT_URL": f"{parsed_url.scheme}://{parsed_url.netloc}",
        }


class InternalRouteIntegration(_IstioRouteIntegration):
    """Adapter for the internal-route istio_ingress_route integration."""

    _route_specs = _INTERNAL_ROUTE_SPECS

    def to_service_configs(self) -> ServiceConfigs:
        """Return admin_hostnames derived from internal gateway external_host."""
        admin_hostnames: list[str] = []

        if url := self.url:
            parsed_url = urlparse(url)
            if hostname := parsed_url.hostname:
                admin_hostnames.append(hostname)

        return {
            "admin_hostnames": admin_hostnames,
        }


class PublicEndpointIntegration:
    """Facade selecting the active public ingress adapter."""

    def __init__(
        self,
        ingress: PublicIngressIntegration,
        route: PublicRouteIntegration,
    ) -> None:
        self._ingress = ingress
        self._route = route

    @property
    def is_conflicted(self) -> bool:
        """Whether both public-ingress and public-route are related."""
        return self._ingress.is_related and self._route.is_related

    @property
    def _active(self) -> PublicIngressIntegration | PublicRouteIntegration:
        if self._route.is_related and not self._ingress.is_related:
            return self._route
        return self._ingress

    def to_service_configs(self) -> ServiceConfigs:
        """Return hostnames from the active public ingress integration."""
        return self._active.to_service_configs()

    def to_env_vars(self) -> EnvVars:
        """Return SSO_ROOT_URL from the active public ingress integration."""
        return self._active.to_env_vars()

    def sync_routes(self) -> None:
        """Submit public-route configuration when public-route is exclusively active."""
        if self.is_conflicted or not self._route.is_related:
            return
        self._route.sync_routes()


class InternalEndpointIntegration:
    """Facade selecting the active internal ingress adapter."""

    def __init__(
        self,
        ingress: InternalIngressIntegration,
        route: InternalRouteIntegration,
    ) -> None:
        self._ingress = ingress
        self._route = route

    @property
    def is_conflicted(self) -> bool:
        """Whether both internal-ingress and internal-route are related."""
        return self._ingress.is_related and self._route.is_related

    def to_service_configs(self) -> ServiceConfigs:
        """Return admin_hostnames from the active internal ingress integration."""
        if self.is_conflicted:
            return {"admin_hostnames": []}

        if self._route.is_related:
            return self._route.to_service_configs()

        return self._ingress.to_service_configs()

    def sync_routes(self) -> None:
        """Submit internal-route configuration when internal-route is exclusively active."""
        if self.is_conflicted:
            logger.warning(
                "Skipping internal-route sync: internal-ingress and internal-route are mutually exclusive."
            )
            return
        if not self._route.is_related:
            return
        self._route.sync_routes()


@dataclass(frozen=True, slots=True)
class CacheConfig:
    """The data source from the cache integration."""

    host: str = ""
    port: str = ""
    username: str = ""
    password: str = ""
    tls_enabled: bool | None = None
    tls_ca: str = ""

    def to_service_configs(self) -> ServiceConfigs:
        return {
            "cache_location": self.url,
            "cache_tls_enabled": bool(self.tls_enabled),
            "cache_tls_ca": self.tls_ca,
            "cache_ca_cert_path": str(CACHE_CA_CERT_PATH),
        }

    @property
    def url(self) -> str:
        if not self.host or not self.port:
            return ""

        scheme = "rediss" if self.tls_enabled else "redis"
        auth = (
            f"{quote(self.username, safe='')}:{quote(self.password, safe='')}@"
            if self.username and self.password
            else ""
        )
        return f"{scheme}://{auth}{self.host}:{self.port}"

    @classmethod
    def load(cls, requirer: ResourceRequirerEventHandler[ValkeyResponseModel]) -> Self:
        if not (cache_relations := requirer.relations):
            return cls()

        relation = cache_relations[0]
        try:
            model = requirer.interface.build_model(relation.id, component=relation.app)
        except (
            DataInterfacesError,
            ValidationError,
            SecretError,
            SecretsUnavailableError,
            ModelError,
        ) as err:
            logger.warning("Failed to load cache configuration: %s", err)
            return cls()

        if not model.requests:
            return cls()

        response: ValkeyResponseModel = model.requests[0]
        if not response.endpoints:
            return cls()

        endpoint, *_ = response.endpoints.partition(",")
        host, _, port = endpoint.partition(":")
        if not host or not port:
            return cls()

        tls_enabled = response.tls
        if tls_enabled is None and response.tls_ca:
            tls_enabled = True

        return cls(
            host=host,
            port=port,
            username=response.username or "",
            password=response.password or "",
            tls_enabled=tls_enabled,
            tls_ca=response.tls_ca or "",
        )
