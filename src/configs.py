# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging
import secrets
from collections import ChainMap
from dataclasses import dataclass
from functools import cached_property
from pathlib import PurePath
from typing import Any, ClassVar, Literal, MutableMapping, Protocol, TypeAlias

from charms.observability_libs.v0.kubernetes_compute_resources_patch import (
    adjust_resource_requirements,
)
from jinja2 import Template
from lightkube.models.core_v1 import ResourceRequirements
from ops import ConfigData, ConfigMeta, Container, Model, SecretNotFoundError
from ops.pebble import PathError
from pydantic import BaseModel, ValidationError
from typing_extensions import Self

from constants import CACHE_CA_CERT_PATH, CONFIG_FILE_PATH, DATABASE_CA_CERT_PATH
from env_vars import EnvVars
from k8s import LPDbCredsSecret
from secret import Secrets

logger = logging.getLogger(__name__)

ServiceConfigs: TypeAlias = MutableMapping[str, Any]

DbSslMode: TypeAlias = Literal[
    "", "disable", "allow", "prefer", "require", "verify-ca", "verify-full"
]
LogLevel: TypeAlias = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class ServiceConfigSource(Protocol):
    """An interface enforcing the contribution to workload service configs."""

    def to_service_configs(self) -> ServiceConfigs:
        pass


class ContainerFile(Protocol):
    """An interface representing a file in the workload container that can be used as a source of service configuration."""

    file_path: ClassVar[str | PurePath]

    @property
    def content(self) -> str: ...

    @classmethod
    def from_sources(cls, *service_config_sources: ServiceConfigSource) -> Self: ...

    @classmethod
    def from_workload_container(cls, workload_container: Container) -> Self: ...


@dataclass(frozen=True)
class ConfigFile:
    """An abstraction of the workload service configuration file."""

    file_path: ClassVar[str | PurePath] = CONFIG_FILE_PATH
    content: str

    @classmethod
    def from_sources(cls, *service_config_sources: ServiceConfigSource) -> Self:
        with open("templates/settings.py.j2", "r") as file:
            template = Template(file.read())

        configs: MutableMapping[str, Any] = ChainMap(
            *(source.to_service_configs() for source in service_config_sources)
        )

        rendered = template.render(configs)
        return cls(rendered)

    @classmethod
    def from_workload_container(cls, workload_container: Container) -> Self:
        try:
            with workload_container.pull(cls.file_path, encoding="utf-8") as f:
                return cls(f.read())
        except PathError:
            return cls("")


@dataclass(frozen=True)
class DatabaseCACert:
    file_path: ClassVar[str | PurePath] = DATABASE_CA_CERT_PATH
    content: str

    @classmethod
    def from_sources(cls, *service_config_sources: ServiceConfigSource) -> Self:
        configs: MutableMapping[str, Any] = ChainMap(
            *(source.to_service_configs() for source in service_config_sources)
        )
        return cls(configs.get("db_tls_ca", ""))

    @classmethod
    def from_workload_container(cls, workload_container: Container) -> Self:
        try:
            with workload_container.pull(cls.file_path, encoding="utf-8") as f:
                return cls(f.read())
        except PathError:
            return cls("")


@dataclass(frozen=True)
class CacheCACert:
    file_path: ClassVar[str | PurePath] = CACHE_CA_CERT_PATH
    content: str

    @classmethod
    def from_sources(cls, *service_config_sources: ServiceConfigSource) -> Self:
        configs: MutableMapping[str, Any] = ChainMap(
            *(source.to_service_configs() for source in service_config_sources)
        )
        return cls(configs.get("cache_tls_ca", "") if configs.get("cache_tls_enabled") else "")

    @classmethod
    def from_workload_container(cls, workload_container: Container) -> Self:
        try:
            with workload_container.pull(cls.file_path, encoding="utf-8") as f:
                return cls(f.read())
        except PathError:
            return cls("")


@dataclass(frozen=True)
class GoogleSAMLKey:
    file_path: ClassVar[str | PurePath] = "/etc/google_saml_key.pem"
    content: str

    @classmethod
    def from_sources(cls, *service_config_sources: ServiceConfigSource) -> Self:
        configs: MutableMapping[str, Any] = ChainMap(
            *(source.to_service_configs() for source in service_config_sources)
        )

        saml_credentials = configs.get("google_saml_credentials", {})
        private_key = saml_credentials.get("private-key", "")
        return cls(private_key)

    @classmethod
    def from_workload_container(cls, workload_container: Container) -> Self:
        try:
            with workload_container.pull(cls.file_path, encoding="utf-8") as f:
                return cls(f.read())
        except PathError:
            return cls("")


@dataclass(frozen=True)
class GoogleSAMLCert:
    file_path: ClassVar[str | PurePath] = "/etc/google_saml_cert.pem"
    content: str

    @classmethod
    def from_sources(cls, *service_config_sources: ServiceConfigSource) -> Self:
        configs: MutableMapping[str, Any] = ChainMap(
            *(source.to_service_configs() for source in service_config_sources)
        )

        saml_credentials = configs.get("google_saml_credentials", {})
        public_cert = saml_credentials.get("public-cert", "")
        return cls(public_cert)

    @classmethod
    def from_workload_container(cls, workload_container: Container) -> Self:
        try:
            with workload_container.pull(cls.file_path, encoding="utf-8") as f:
                return cls(f.read())
        except PathError:
            return cls("")


class SecretResolver(Protocol):
    """An interface for resolving Juju secrets."""

    def resolve(self, secret_id: str) -> dict[str, str]:
        pass


class JujuSecretResolver:
    def __init__(self, model: Model) -> None:
        self._model = model

    def resolve(self, secret_id: str) -> dict[str, str]:
        if not secret_id:
            return {}

        if not secret_id.startswith("secret:"):
            logger.warning(
                "Secret ID '%s' is missing the required 'secret:' prefix. "
                "This likely indicates a misconfiguration.",
                secret_id,
            )
            return {}

        try:
            secret = self._model.get_secret(id=secret_id)
        except SecretNotFoundError:
            logger.error("Juju secret with id %s not found.", secret_id)
            return {}

        return secret.get_content(refresh=True)


class ConstrainedConfig(BaseModel):
    """The charm configuration options restricted to a fixed set of valid values.

    Declares the legal values of every configuration option whose values form a
    closed set. Options that are not declared here are ignored.
    """

    db_sslmode: DbSslMode = ""
    log_level: LogLevel = "INFO"


class CharmConfig:
    """A class representing the data source of charm configurations.

    Iterates over the configuration schema declared in charmcraft.yaml
    and resolves secret-typed configs via the provided SecretResolver.
    """

    def __init__(
        self,
        config: ConfigData,
        meta_config: dict[str, ConfigMeta],
        secret_resolver: SecretResolver,
    ) -> None:
        self._config = config
        self._meta_config = meta_config
        self._secret_resolver = secret_resolver

    @cached_property
    def error(self) -> str | None:
        """The charm configuration validation error, or None when it is valid.

        Returns:
            A message naming every offending option and its rejected value, or
            None when the configuration satisfies the declared schema.
        """
        try:
            ConstrainedConfig(**self._config)
        except ValidationError as e:
            return "; ".join(
                f"{err['loc'][0]}={err['input']!r}: {err['msg']}" for err in e.errors()
            )

        return None

    def to_service_configs(self) -> ServiceConfigs:
        """Build a flat mapping of all charm config keys to their values.

        Secret-typed configs are resolved through the SecretResolver;
        all other configs are returned with their current or default values.
        """
        configs: ServiceConfigs = {}
        for key, meta in self._meta_config.items():
            if meta.type == "secret":
                configs[key] = self._secret_resolver.resolve(self._config.get(key))
            else:
                configs[key] = self._config.get(key, meta.default)

        return configs

    def to_env_vars(self) -> EnvVars:
        env_vars = {}
        if statsd_hostport := self._config.get("statsd_hostport"):
            statsd_prefix = self._config.get("statsd_prefix")
            env_vars["STATSD_DSN"] = f"udp://{statsd_hostport}/{statsd_prefix}"

        if log_level := self._config.get("log_level"):
            env_vars["DJANGO_LOG_LEVEL"] = log_level

        return env_vars


class KubernetesResources:
    """A Callable class for Kubernetes resource requirements."""

    def __init__(
        self,
        config: ConfigData,
    ) -> None:
        self._config = config

    def __call__(self) -> ResourceRequirements:
        requests = {"cpu": "1", "memory": "1Gi"}
        limits = {
            "cpu": self._config.get("cpu_limit"),
            "memory": self._config.get("memory_limit"),
        }

        return adjust_resource_requirements(limits, requests, adhere_to_requests=True)


class DjangoSecretKey(Secrets):
    """A class representing the Django secret key owned by the workload service."""

    LABEL = "django_secret_key"
    CONTENT_KEY = "secret"

    def __init__(self, model: Model) -> None:
        super().__init__(model, labels=(self.LABEL,), content_keys=(self.CONTENT_KEY,))

    def create(self) -> None:
        if not self._model.unit.is_leader():
            return

        if not self[self.LABEL]:
            self[self.LABEL] = {self.CONTENT_KEY: secrets.token_urlsafe(32)}

    def to_service_configs(self) -> ServiceConfigs:
        if not (content := self[self.LABEL]):
            return {
                "secret_key": "",
            }

        return {
            "secret_key": content.get(self.CONTENT_KEY, ""),
        }


@dataclass(frozen=True)
class LPDbConfig:
    connection_string: str

    @classmethod
    def load(cls, charm_config: CharmConfig) -> Self:
        secret = charm_config.to_service_configs().get("lp_sync_db_secret", {})
        return cls(connection_string=secret.get(LPDbCredsSecret.LP_CONN_STR_KEY, ""))
