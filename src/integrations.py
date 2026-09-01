# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import json
import logging
from dataclasses import dataclass
from typing import Any, KeysView, TypeAlias
from urllib.parse import urlparse

from charms.data_platform_libs.v0.data_interfaces import DatabaseRequires
from charms.redis_k8s.v0.redis import RedisRequires
from charms.traefik_k8s.v2.ingress import IngressPerAppRequirer
from ops import Model
from typing_extensions import Self

from configs import ServiceConfigs
from constants import DATABASE_CA_CERT_PATH, PEER_INTEGRATION_NAME, UBUNTU_SSO_SERVER_HTTP_PORT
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


class PublicIngressIntegration:
    def __init__(self, requirer: IngressPerAppRequirer) -> None:
        self.ingress_requirer = requirer
        self._charm = requirer.charm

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


class CacheIntegration:
    def __init__(self, requirer: RedisRequires) -> None:
        self.requirer = requirer

    def to_service_configs(self) -> ServiceConfigs:
        return {
            "cache_location": self.requirer.url or "redis://127.0.0.1:6379",
        }
