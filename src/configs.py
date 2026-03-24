# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging
import secrets
from collections import ChainMap
from dataclasses import dataclass
from pathlib import PurePath
from typing import Any, ClassVar, MutableMapping, Protocol, TypeAlias

from charms.observability_libs.v0.kubernetes_compute_resources_patch import (
    adjust_resource_requirements,
)
from jinja2 import Template
from lightkube import ApiError, Client
from lightkube.models.core_v1 import ResourceRequirements
from lightkube.resources.apps_v1 import StatefulSet
from lightkube.resources.core_v1 import Pod, ServiceAccount
from ops import ConfigData, Container, Model, SecretNotFoundError
from ops.pebble import PathError
from typing_extensions import Self

from constants import CONFIG_FILE_PATH
from env_vars import EnvVars
from exceptions import StatefulSetError
from secret import Secrets

logger = logging.getLogger(__name__)

ServiceConfigs: TypeAlias = MutableMapping[str, Any]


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


class CharmConfig:
    """A class representing the data source of charm configurations."""

    CONFIGS = {
        "dev",
        "http_captcha_proxy",
        "https_captcha_proxy",
        "combine",
        "smtp_relay_hostport",
        "smtp_host",
        "smtp_port",
        "smtp_tls",
        "email_whitelist_regexp_list",
        "noreply_from_address",
        "embedded_trust_root",
        "google_analytics_id",
        "google_tag_manager_id",
        "gpg_service_endpoint",
        "gpg_service_timeout",
        "lp_api_url",
        "honeypot_field_name",
        "openid_launchpad_staff_teams",
        "openid_launchpad_teams_mapping",
        "openid_token_limit",
        "openid_token_ttl",
        "saml_remotes",
        "twofactor_failure_notification_emails",
        "twofactor_failure_notification_teams",
        "twofactor_mandatory_teams",
        "twofactor_service_identifier",
        "throttle_whitelist_email_regexp_list",
        "admin_audit_emails_recipients",
        "statsd_hostport",
        "statsd_prefix",
        "raven_sentry_dsn",
    }

    SECRET_CONFIGS = {
        "recaptcha",
        "crypto_private_key",
        "smtp_auth",
        "lp_api_credentials",
        "google_saml_credentials",
    }

    def __init__(self, config: ConfigData, secret_resolver: SecretResolver) -> None:
        self._config = config
        self._secret_resolver = secret_resolver

    def to_service_configs(self) -> ServiceConfigs:
        configs = {key: self._config.get(key, "") for key in self.CONFIGS}

        secret_configs = {
            key: self._secret_resolver.resolve(self._config.get(key))
            for key in self.SECRET_CONFIGS
        }

        return {**configs, **secret_configs}

    def to_env_vars(self) -> EnvVars:
        if not (statsd_hostport := self._config.get("statsd_hostport")):
            return {}

        statsd_prefix = self._config.get("statsd_prefix")
        return {
            "STATSD_DSN": f"udp://{statsd_hostport}/{statsd_prefix}",
        }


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


class StatefulSetResource:
    """An abstraction of the Kubernetes StatefulSet resource representing the application."""

    def __init__(self, client: Client, namespace: str, name: str) -> None:
        self._client = client
        self._namespace = namespace
        self._name = name

    def get(self) -> StatefulSet:
        try:
            return self._client.get(StatefulSet, name=self._name, namespace=self._namespace)
        except ApiError as e:
            logger.error("Failed to get the StatefulSet resource: %s", e)
            raise StatefulSetError(
                f"Failed to get the StatefulSet resource {self._name} in namespace {self._namespace}"
            ) from e

    def patch_service_account(self) -> None:
        sts = self.get()
        service_account = sts.spec.template.spec.serviceAccountName
        patch_body = {"imagePullSecrets": [{"name": "regcred"}]}

        try:
            self._client.patch(
                ServiceAccount,
                name=service_account,
                namespace=self._namespace,
                obj=patch_body,
            )
        except ApiError as e:
            logger.error("Failed to patch the ServiceAccount resource: %s", e)
            raise StatefulSetError(
                f"Failed to patch the ServiceAccount resource {service_account} in namespace {self._namespace}"
            ) from e

    def delete_pods(self) -> None:
        sts = self.get()
        selector = sts.spec.selector.matchLabels

        try:
            pods = self._client.list(Pod, namespace=self._namespace, labels=selector)
        except ApiError as e:
            logger.error("Failed to list pods for the StatefulSet: %s", e)
            raise StatefulSetError(
                f"Failed to list pods for the StatefulSet resource {self._name} in namespace {self._namespace}"
            ) from e

        for pod in pods:
            conditions = pod.status.conditions or []
            ready = any(
                condition.type == "Ready" and condition.status == "True"
                for condition in conditions
            )

            if not ready:
                try:
                    self._client.delete(Pod, namespace=self._namespace, name=pod.metadata.name)
                except ApiError as e:
                    logger.error("Failed to delete pod %s: %s", pod.metadata.name, e)
