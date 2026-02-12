# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import hashlib
import logging
import secrets
from collections import ChainMap
from typing import Any, Mapping, Protocol, TypeAlias

from jinja2 import Template
from ops import ConfigData, Container, Model
from ops.pebble import PathError
from typing_extensions import Self

from constants import CONFIG_FILE_PATH
from secret import Secrets

logger = logging.getLogger(__name__)

ServiceConfigs: TypeAlias = Mapping[str, Any]


class ServiceConfigSource(Protocol):
    """An interface enforcing the contribution to workload service configs."""

    def to_service_configs(self) -> ServiceConfigs:
        pass


class ConfigFile:
    """An abstraction of the workload service configuration file."""

    def __init__(self, content: str) -> None:
        self.content = content

    @classmethod
    def from_sources(cls, *service_config_sources: ServiceConfigSource) -> Self:
        with open("templates/settings.py.j2", "r") as file:
            template = Template(file.read())

        configs = ChainMap(*(source.to_service_configs() for source in service_config_sources))  # type: ignore

        rendered = template.render(configs)
        return cls(rendered)

    @classmethod
    def from_workload_container(cls, workload_container: Container) -> Self:
        try:
            with workload_container.pull(CONFIG_FILE_PATH, encoding="utf-8") as config_file:
                return cls(config_file.read())
        except PathError:
            return cls("")

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, ConfigFile):
            return NotImplemented

        return self.content == other.content

    def __hash__(self) -> int:
        return int(hashlib.md5(self.content.encode()).hexdigest(), 16)


class CharmConfig:
    """A class representing the data source of charm configurations."""

    def __init__(self, config: ConfigData) -> None:
        self._config = config

    def to_service_configs(self) -> ServiceConfigs:
        return {
            "captcha_private_key": self._config.get("captcha_private_key", ""),
            "captcha_public_key": self._config.get("captcha_public_key", ""),
            "http_captcha_proxy": self._config["http_captcha_proxy"],
            "https_captcha_proxy": self._config["https_captcha_proxy"],
            "combine": self._config["combine"],
            "crypto_sso_private_key": self._config.get("crypto_private_key", ""),
            "email_hostport": self._config["email_hostport"],
            "email_host": self._config["email_host"],
            "email_port": self._config["email_port"],
            "email_user": self._config["email_user"],
            "email_password": self._config["email_password"],
            "email_use_tls": self._config["email_use_tls"],
            "email_whitelist_regexp_list": self._config["email_whitelist_regexp_list"],
            "noreply_from_address": self._config["noreply_from_address"],
            "embedded_trust_root": self._config["embedded_trust_root"],
            "google_analytics_id": self._config["google_analytics_id"],
            "google_tag_manager_id": self._config["google_tag_manager_id"],
            "gpgservice_endpoint": self._config["gpgservice_endpoint"],
            "gpgservice_timeout": self._config["gpgservice_timeout"],
            "lp_api_url": self._config["lp_api_url"],
            "lp_api_consumer_key": self._config["lp_api_consumer_key"],
            "lp_api_token": self._config["lp_api_token"],
            "lp_api_token_secret": self._config["lp_api_token_secret"],
            "honeypot_field_name": self._config["honeypot_field_name"],
            "openid_launchpad_staff_teams": self._config["openid_launchpad_staff_teams"],
            "openid_launchpad_teams_mapping": self._config["openid_launchpad_teams_mapping"],
            "openid_token_limit": self._config["openid_token_limit"],
            "openid_token_ttl": self._config["openid_token_ttl"],
            "saml_remotes": self._config["saml_remotes"],
            "google_saml_cert": self._config["google_saml_cert"],
            "google_saml_key": self._config["google_saml_key"],
            "twofactor_failure_notification_emails": self._config[
                "twofactor_failure_notification_emails"
            ],
            "twofactor_failure_notification_teams": self._config[
                "twofactor_failure_notification_teams"
            ],
            "twofactor_mandatory_teams": self._config["twofactor_mandatory_teams"],
            "twofactor_service_identifier": self._config["twofactor_service_identifier"],
            "throttle_whitelist_email_regexp_list": self._config[
                "throttle_whitelist_email_regexp_list"
            ],
            "adminaudit_emails_recipients": self._config["adminaudit_emails_recipients"],
        }


class DjangoSecretKey(Secrets):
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
