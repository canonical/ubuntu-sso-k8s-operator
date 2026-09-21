# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from collections.abc import Mapping
from typing import Any
from unittest.mock import MagicMock, call, create_autospec

import pytest
from ops import ConfigMeta, Model, SecretNotFoundError
from ops.pebble import PathError
from pydantic import ValidationError

from configs import (
    CacheCACert,
    CharmConfig,
    ConfigFile,
    ConstrainedConfig,
    DatabaseCACert,
    DbSslMode,
    DjangoSecretKey,
    JujuSecretResolver,
    LogLevel,
)
from constants import CACHE_CA_CERT_PATH, DATABASE_CA_CERT_PATH


class TestJujuSecretResolver:
    @pytest.fixture
    def mocked_model(self) -> MagicMock:
        return create_autospec(Model)

    @pytest.fixture
    def secret_resolver(self, mocked_model: MagicMock) -> JujuSecretResolver:
        return JujuSecretResolver(mocked_model)

    def test_resolve_with_empty_secret_id(
        self,
        mocked_model: MagicMock,
        secret_resolver: JujuSecretResolver,
    ) -> None:
        actual = secret_resolver.resolve("")

        assert actual == {}
        mocked_model.get_secret.assert_not_called()

    def test_resolve_with_invalid_secret_id_prefix(
        self,
        mocked_model: MagicMock,
        secret_resolver: JujuSecretResolver,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        with caplog.at_level("WARNING"):
            actual = secret_resolver.resolve("invalid_id")

        assert actual == {}
        mocked_model.get_secret.assert_not_called()
        assert (
            "Secret ID 'invalid_id' is missing the required 'secret:' prefix. "
            "This likely indicates a misconfiguration." in caplog.text
        )

    def test_resolve_with_secret_not_found(
        self,
        mocked_model: MagicMock,
        secret_resolver: JujuSecretResolver,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        secret_id = "secret:missing"
        mocked_model.get_secret.side_effect = SecretNotFoundError

        with caplog.at_level("ERROR"):
            actual = secret_resolver.resolve(secret_id)

        assert actual == {}
        mocked_model.get_secret.assert_called_once_with(id=secret_id)
        assert f"Juju secret with id {secret_id} not found." in caplog.text

    def test_resolve_with_valid_secret_id(
        self,
        mocked_model: MagicMock,
        secret_resolver: JujuSecretResolver,
    ) -> None:
        secret_id = "secret:my-secret"
        expected = {"username": "foo", "password": "bar"}
        mocked_secret = MagicMock()
        mocked_secret.get_content.return_value = expected
        mocked_model.get_secret.return_value = mocked_secret

        actual = secret_resolver.resolve(secret_id)

        assert actual == expected
        mocked_model.get_secret.assert_called_once_with(id=secret_id)
        mocked_secret.get_content.assert_called_once_with(refresh=True)


class TestCharmConfig:
    @pytest.fixture
    def mocked_secret_resolver(self) -> MagicMock:
        return MagicMock()

    def test_to_service_configs(self, mocked_secret_resolver: MagicMock) -> None:
        config = {
            "dev": True,
            "smtp_host": "smtp.example.com",
            "recaptcha": "secret:recaptcha",
            "smtp_auth": "secret:smtp-auth",
        }
        meta_config = {
            "dev": ConfigMeta("dev", "boolean", False, ""),
            "smtp_host": ConfigMeta("smtp_host", "string", "", ""),
            "recaptcha": ConfigMeta("recaptcha", "secret", None, ""),
            "smtp_auth": ConfigMeta("smtp_auth", "secret", None, ""),
        }
        mocked_secret_resolver.resolve.side_effect = lambda secret_id: (
            {"resolved": secret_id} if secret_id else {}
        )
        charm_config = CharmConfig(config, meta_config, mocked_secret_resolver)

        actual = charm_config.to_service_configs()

        assert actual["dev"] is True
        assert actual["smtp_host"] == "smtp.example.com"
        assert actual["recaptcha"] == {"resolved": "secret:recaptcha"}
        assert actual["smtp_auth"] == {"resolved": "secret:smtp-auth"}
        assert set(actual) == set(meta_config.keys())
        mocked_secret_resolver.resolve.assert_has_calls(
            [call("secret:recaptcha"), call("secret:smtp-auth")],
            any_order=True,
        )
        assert mocked_secret_resolver.resolve.call_count == 2

    def test_to_service_configs_with_empty_values(self, mocked_secret_resolver: MagicMock) -> None:
        config: Mapping[str, str] = {}
        meta_config = {
            "dev": ConfigMeta("dev", "boolean", False, ""),
            "smtp_host": ConfigMeta("smtp_host", "string", "", ""),
            "recaptcha": ConfigMeta("recaptcha", "secret", None, ""),
            "smtp_auth": ConfigMeta("smtp_auth", "secret", None, ""),
        }
        mocked_secret_resolver.resolve.return_value = {}
        charm_config = CharmConfig(config, meta_config, mocked_secret_resolver)

        actual = charm_config.to_service_configs()

        assert actual["dev"] is False
        assert actual["smtp_host"] == ""
        assert actual["recaptcha"] == {}
        assert actual["smtp_auth"] == {}

    @pytest.mark.parametrize(
        "config_input, expected_env_vars",
        [
            (
                {
                    "statsd_hostport": "statsd.example.com:8125",
                    "statsd_prefix": "ubuntu-sso",
                },
                {"STATSD_DSN": "udp://statsd.example.com:8125/ubuntu-sso"},
            ),
            (
                {"log_level": "DEBUG"},
                {"DJANGO_LOG_LEVEL": "DEBUG"},
            ),
            (
                {
                    "statsd_hostport": "statsd.example.com:8125",
                    "statsd_prefix": "ubuntu-sso",
                    "log_level": "WARNING",
                },
                {
                    "STATSD_DSN": "udp://statsd.example.com:8125/ubuntu-sso",
                    "DJANGO_LOG_LEVEL": "WARNING",
                },
            ),
            (
                {},
                {},
            ),
        ],
        ids=[
            "only_statsd",
            "only_log_level",
            "both_statsd_and_log_level",
            "no_config_vars",
        ],
    )
    def test_to_env_vars(
        self,
        mocked_secret_resolver: MagicMock,
        config_input: dict[str, str],
        expected_env_vars: dict[str, str],
    ) -> None:
        charm_config = CharmConfig(config_input, {}, mocked_secret_resolver)
        assert charm_config.to_env_vars() == expected_env_vars

    def test_error_when_config_is_valid(self, mocked_secret_resolver: MagicMock) -> None:
        # Arrange
        config = {"db_sslmode": "verify-full", "log_level": "DEBUG"}
        charm_config = CharmConfig(config, {}, mocked_secret_resolver)

        # Act
        actual = charm_config.error

        # Assert
        assert actual is None

    def test_error_when_config_is_unset(self, mocked_secret_resolver: MagicMock) -> None:
        # Arrange
        config: Mapping[str, str] = {}
        charm_config = CharmConfig(config, {}, mocked_secret_resolver)

        # Act
        actual = charm_config.error

        # Assert
        assert actual is None

    def test_error_when_db_sslmode_is_invalid(self, mocked_secret_resolver: MagicMock) -> None:
        # Arrange
        config = {"db_sslmode": "invalid_sslmode"}
        charm_config = CharmConfig(config, {}, mocked_secret_resolver)

        # Act
        actual = charm_config.error

        # Assert
        assert actual is not None
        assert "db_sslmode='invalid_sslmode'" in actual
        assert "verify-full" in actual
        assert "log_level" not in actual

    def test_error_when_log_level_is_invalid(self, mocked_secret_resolver: MagicMock) -> None:
        # Arrange
        config = {"log_level": "verbose"}
        charm_config = CharmConfig(config, {}, mocked_secret_resolver)

        # Act
        actual = charm_config.error

        # Assert
        assert actual is not None
        assert "log_level='verbose'" in actual
        assert "CRITICAL" in actual
        assert "db_sslmode" not in actual

    def test_error_when_multiple_options_are_invalid(
        self, mocked_secret_resolver: MagicMock
    ) -> None:
        # Arrange
        config = {"db_sslmode": "invalid_sslmode", "log_level": "verbose"}
        charm_config = CharmConfig(config, {}, mocked_secret_resolver)

        # Act
        actual = charm_config.error

        # Assert
        assert actual is not None
        assert "db_sslmode='invalid_sslmode'" in actual
        assert "log_level='verbose'" in actual

    def test_error_is_cached(self, mocked_secret_resolver: MagicMock) -> None:
        # Arrange
        config = {"db_sslmode": "invalid_sslmode"}
        charm_config = CharmConfig(config, {}, mocked_secret_resolver)

        # Act
        first, second = charm_config.error, charm_config.error

        # Assert
        assert first is second


class TestConstrainedConfig:
    def test_when_unknown_options_are_provided(self) -> None:
        # Arrange
        config: dict[str, Any] = {
            "db_sslmode": "require",
            "log_level": "ERROR",
            "smtp_port": 25,
            "dev": True,
            "recaptcha": "secret:recaptcha",
        }

        # Act
        actual = ConstrainedConfig(**config)

        # Assert
        assert actual.db_sslmode == "require"
        assert actual.log_level == "ERROR"
        assert not hasattr(actual, "smtp_port")

    def test_when_no_options_are_provided(self) -> None:
        # Act
        actual = ConstrainedConfig()

        # Assert
        assert actual.db_sslmode == ""
        assert actual.log_level == "INFO"

    @pytest.mark.parametrize(
        "db_sslmode",
        ["", "disable", "allow", "prefer", "require", "verify-ca", "verify-full"],
    )
    def test_when_db_sslmode_is_valid(self, db_sslmode: DbSslMode) -> None:
        # Act
        actual = ConstrainedConfig(db_sslmode=db_sslmode)

        # Assert
        assert actual.db_sslmode == db_sslmode

    @pytest.mark.parametrize("log_level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
    def test_when_log_level_is_valid(self, log_level: LogLevel) -> None:
        # Act
        actual = ConstrainedConfig(log_level=log_level)

        # Assert
        assert actual.log_level == log_level

    @pytest.mark.parametrize(
        "config",
        [
            {"db_sslmode": "invalid_sslmode"},
            {"db_sslmode": "VERIFY-FULL"},
            {"log_level": "verbose"},
            {"log_level": "info"},
        ],
        ids=["unknown_sslmode", "uppercased_sslmode", "unknown_log_level", "lowercased_log_level"],
    )
    def test_when_option_is_invalid(self, config: dict[str, Any]) -> None:
        # Act & Assert
        with pytest.raises(ValidationError):
            ConstrainedConfig(**config)


class TestDjangoSecretKey:
    @pytest.fixture
    def mocked_model(self) -> MagicMock:
        return create_autospec(Model)

    @pytest.fixture
    def django_secret_key(self, mocked_model: MagicMock) -> DjangoSecretKey:
        return DjangoSecretKey(mocked_model)

    def test_create_when_unit_is_not_leader(
        self,
        mocked_model: MagicMock,
        django_secret_key: DjangoSecretKey,
    ) -> None:
        mocked_model.unit.is_leader.return_value = False

        django_secret_key.create()

        mocked_model.get_secret.assert_not_called()
        mocked_model.app.add_secret.assert_not_called()

    def test_to_service_configs_when_secret_not_ready(
        self,
        mocked_model: MagicMock,
        django_secret_key: DjangoSecretKey,
    ) -> None:
        mocked_model.get_secret.side_effect = SecretNotFoundError()

        assert django_secret_key.to_service_configs() == {"secret_key": ""}

    def test_to_service_configs_when_secret_is_ready(
        self,
        mocked_model: MagicMock,
        django_secret_key: DjangoSecretKey,
    ) -> None:
        mocked_secret = MagicMock()
        mocked_secret.get_content.return_value = {"secret": "test-secret-key"}
        mocked_model.get_secret.return_value = mocked_secret

        assert django_secret_key.to_service_configs() == {"secret_key": "test-secret-key"}


class TestDatabaseCACert:
    def test_from_sources_with_ca_cert(self) -> None:
        source = MagicMock()
        source.to_service_configs.return_value = {"db_tls_ca": "ca-cert-content"}

        ca_cert = DatabaseCACert.from_sources(source)

        assert ca_cert.file_path == DATABASE_CA_CERT_PATH
        assert ca_cert.content == "ca-cert-content"

    def test_from_sources_without_ca_cert(self) -> None:
        source = MagicMock()
        source.to_service_configs.return_value = {}

        ca_cert = DatabaseCACert.from_sources(source)

        assert ca_cert.file_path == DATABASE_CA_CERT_PATH
        assert ca_cert.content == ""

    def test_from_workload_container(self) -> None:
        mock_container = MagicMock()
        mock_container.pull.return_value.__enter__.return_value.read.return_value = "cert-data"

        ca_cert = DatabaseCACert.from_workload_container(mock_container)

        assert ca_cert.content == "cert-data"

    def test_from_workload_container_path_error(self) -> None:
        mock_container = MagicMock()
        mock_container.pull.side_effect = PathError("not found", "error")

        ca_cert = DatabaseCACert.from_workload_container(mock_container)

        assert ca_cert.content == ""


class TestCacheCACert:
    def test_from_sources_with_ca_cert_and_tls_enabled(self) -> None:
        source = MagicMock()
        source.to_service_configs.return_value = {
            "cache_tls_enabled": True,
            "cache_tls_ca": "valkey-ca-cert-content",
        }

        ca_cert = CacheCACert.from_sources(source)

        assert ca_cert.file_path == CACHE_CA_CERT_PATH
        assert ca_cert.content == "valkey-ca-cert-content"

    def test_from_sources_with_ca_cert_but_tls_disabled(self) -> None:
        source = MagicMock()
        source.to_service_configs.return_value = {
            "cache_tls_enabled": False,
            "cache_tls_ca": "valkey-ca-cert-content",
        }

        ca_cert = CacheCACert.from_sources(source)

        assert ca_cert.file_path == CACHE_CA_CERT_PATH
        assert ca_cert.content == ""

    def test_from_sources_without_ca_cert(self) -> None:
        source = MagicMock()
        source.to_service_configs.return_value = {}

        ca_cert = CacheCACert.from_sources(source)

        assert ca_cert.file_path == CACHE_CA_CERT_PATH
        assert ca_cert.content == ""

    def test_from_workload_container(self) -> None:
        mock_container = MagicMock()
        mock_container.pull.return_value.__enter__.return_value.read.return_value = "cert-data"

        ca_cert = CacheCACert.from_workload_container(mock_container)

        assert ca_cert.content == "cert-data"

    def test_from_workload_container_path_error(self) -> None:
        mock_container = MagicMock()
        mock_container.pull.side_effect = PathError("not found", "error")

        ca_cert = CacheCACert.from_workload_container(mock_container)

        assert ca_cert.content == ""


class TestConfigFile:
    @pytest.fixture
    def base_service_configs(self) -> dict[str, Any]:
        return {
            "dev": False,
            "hostnames": [],
            "admin_hostnames": [],
            "secret_key": "secret",
            "cache_location": "redis://127.0.0.1:6379",
            "cache_tls_enabled": False,
            "cache_tls_ca": "",
            "cache_ca_cert_path": "/etc/valkey/ca.pem",
            "recaptcha": {},
            "http_captcha_proxy": "",
            "https_captcha_proxy": "",
            "combine": False,
            "crypto_private_key": {},
            "primary_db_host": "primary.db",
            "primary_db_port": "5432",
            "replica_db_host": "replica.db",
            "replica_db_port": "5432",
            "db_name": "sso",
            "db_username": "user",
            "db_password": "pwd",
            "db_tls_enabled": False,
            "db_tls_ca": "",
            "db_ca_cert_path": "/etc/postgresql/ca.pem",
            "smtp_auth": {},
            "smtp_relay_hostport": "",
            "smtp_host": "",
            "smtp_port": 25,
            "smtp_tls": False,
            "email_whitelist_regexp_list": [],
            "noreply_from_address": "",
            "embedded_trust_root": "",
            "google_analytics_id": "",
            "google_tag_manager_id": "",
            "gpg_service_endpoint": "",
            "gpg_service_timeout": 30,
            "honeypot_field_name": "",
            "lp_api_url": "",
            "lp_api_credentials": {},
            "openid_launchpad_staff_teams": [],
            "openid_launchpad_teams_mapping": {},
            "openid_token_limit": 0,
            "openid_token_ttl": 0,
            "saml_remotes": [],
            "google_saml_credentials": {},
            "throttle_whitelist_email_regexp_list": [],
            "twofactor_failure_notification_emails": [],
            "twofactor_failure_notification_teams": [],
            "twofactor_mandatory_teams": [],
            "twofactor_service_identifier": "",
            "admin_audit_emails_recipients": [],
            "statsd_hostport": "",
            "statsd_prefix": "",
            "raven_sentry_dsn": "",
        }

    def test_from_sources_with_db_ssl_enabled_and_ca(
        self, base_service_configs: dict[str, Any]
    ) -> None:
        source = MagicMock()
        configs = dict(base_service_configs)
        configs["db_tls_enabled"] = True
        configs["db_tls_ca"] = "ca-cert-content"
        source.to_service_configs.return_value = configs

        config_file = ConfigFile.from_sources(source)

        assert (
            "DATABASES['default'].setdefault('OPTIONS', {})['sslmode'] = 'verify-ca'"
            in config_file.content
        )
        assert (
            "DATABASES['default']['OPTIONS']['sslrootcert'] = \"/etc/postgresql/ca.pem\""
            in config_file.content
        )
        assert (
            "DATABASES['replica'].setdefault('OPTIONS', {})['sslmode'] = 'verify-ca'"
            in config_file.content
        )
        assert (
            "DATABASES['replica']['OPTIONS']['sslrootcert'] = \"/etc/postgresql/ca.pem\""
            in config_file.content
        )

    def test_from_sources_with_db_ssl_enabled_without_ca(
        self, base_service_configs: dict[str, Any]
    ) -> None:
        source = MagicMock()
        configs = dict(base_service_configs)
        configs["db_tls_enabled"] = True
        configs["db_tls_ca"] = ""
        source.to_service_configs.return_value = configs

        config_file = ConfigFile.from_sources(source)

        assert (
            "DATABASES['default'].setdefault('OPTIONS', {})['sslmode'] = 'require'"
            in config_file.content
        )
        assert (
            "DATABASES['replica'].setdefault('OPTIONS', {})['sslmode'] = 'require'"
            in config_file.content
        )
        assert "sslrootcert" not in config_file.content

    def test_from_sources_with_db_ssl_unannounced(
        self, base_service_configs: dict[str, Any]
    ) -> None:
        source = MagicMock()
        configs = dict(base_service_configs)
        configs["db_tls_enabled"] = None
        configs["db_tls_ca"] = ""
        source.to_service_configs.return_value = configs

        config_file = ConfigFile.from_sources(source)

        assert (
            "DATABASES['default'].setdefault('OPTIONS', {})['sslmode'] = 'prefer'"
            in config_file.content
        )
        assert (
            "DATABASES['replica'].setdefault('OPTIONS', {})['sslmode'] = 'prefer'"
            in config_file.content
        )
        assert "sslrootcert" not in config_file.content

    def test_from_sources_with_db_ssl_disabled(self, base_service_configs: dict[str, Any]) -> None:
        source = MagicMock()
        configs = dict(base_service_configs)
        configs["db_tls_enabled"] = False
        configs["db_tls_ca"] = ""
        source.to_service_configs.return_value = configs

        config_file = ConfigFile.from_sources(source)

        assert (
            "DATABASES['default'].setdefault('OPTIONS', {})['sslmode'] = 'disable'"
            in config_file.content
        )
        assert (
            "DATABASES['replica'].setdefault('OPTIONS', {})['sslmode'] = 'disable'"
            in config_file.content
        )
        assert "sslrootcert" not in config_file.content

    def test_from_sources_with_db_sslmode_override_verify_full(
        self, base_service_configs: dict[str, Any]
    ) -> None:
        source = MagicMock()
        configs = dict(base_service_configs)
        configs["db_sslmode"] = "verify-full"
        configs["db_tls_enabled"] = True
        configs["db_tls_ca"] = "ca-cert-content"
        source.to_service_configs.return_value = configs

        config_file = ConfigFile.from_sources(source)

        assert (
            "DATABASES['default'].setdefault('OPTIONS', {})['sslmode'] = 'verify-full'"
            in config_file.content
        )
        assert (
            "DATABASES['replica'].setdefault('OPTIONS', {})['sslmode'] = 'verify-full'"
            in config_file.content
        )
        assert (
            "DATABASES['default']['OPTIONS']['sslrootcert'] = \"/etc/postgresql/ca.pem\""
            in config_file.content
        )

    def test_from_sources_with_db_sslmode_override_disable_with_tls(
        self, base_service_configs: dict[str, Any]
    ) -> None:
        source = MagicMock()
        configs = dict(base_service_configs)
        configs["db_sslmode"] = "disable"
        configs["db_tls_enabled"] = True
        configs["db_tls_ca"] = "ca-cert-content"
        source.to_service_configs.return_value = configs

        config_file = ConfigFile.from_sources(source)

        assert (
            "DATABASES['default'].setdefault('OPTIONS', {})['sslmode'] = 'disable'"
            in config_file.content
        )
        assert (
            "DATABASES['replica'].setdefault('OPTIONS', {})['sslmode'] = 'disable'"
            in config_file.content
        )
        assert "sslrootcert" not in config_file.content

    def test_from_sources_with_cache_tls_enabled_and_ca(
        self, base_service_configs: dict[str, Any]
    ) -> None:
        source = MagicMock()
        configs = dict(base_service_configs)
        configs["cache_tls_enabled"] = True
        configs["cache_tls_ca"] = "ca-cert-content"
        source.to_service_configs.return_value = configs

        config_file = ConfigFile.from_sources(source)

        assert "'ssl_cert_reqs': 'required'" in config_file.content
        assert "'ssl_ca_certs': '/etc/valkey/ca.pem'" in config_file.content

    def test_from_sources_with_cache_tls_disabled(
        self, base_service_configs: dict[str, Any]
    ) -> None:
        source = MagicMock()
        configs = dict(base_service_configs)
        configs["cache_tls_enabled"] = False
        configs["cache_tls_ca"] = ""
        source.to_service_configs.return_value = configs

        config_file = ConfigFile.from_sources(source)

        assert "CONNECTION_POOL_KWARGS" not in config_file.content
