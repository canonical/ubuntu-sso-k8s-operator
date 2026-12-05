# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging
from unittest.mock import MagicMock, create_autospec
from urllib.parse import unquote, urlsplit

import pytest
from charmlibs.interfaces.istio_ingress_route import (
    BackendRef,
    HTTPPathMatchType,
    IstioIngressRouteConfig,
    ProtocolType,
    UnauthorizedError,
)
from charms.data_platform_libs.v0.data_interfaces import DatabaseRequires
from dpcharmlibs.interfaces import ResourceRequirerEventHandler, ValkeyResponseModel
from dpcharmlibs.interfaces.errors import DataInterfacesError

from constants import UBUNTU_SSO_SERVER_HTTP_PORT
from integrations import (
    CacheConfig,
    DatabaseConfig,
    InternalEndpointIntegration,
    InternalIngressIntegration,
    InternalRouteIntegration,
    PeerData,
    PublicEndpointIntegration,
    PublicIngressIntegration,
    PublicRouteIntegration,
)


class TestPeerData:
    @pytest.fixture
    def mocked_app(self) -> MagicMock:
        return MagicMock()

    @pytest.fixture
    def mocked_model(self, mocked_app: MagicMock) -> MagicMock:
        model = MagicMock()
        model.app = mocked_app
        return model

    @pytest.fixture
    def peer_data(self, mocked_model: MagicMock) -> PeerData:
        return PeerData(mocked_model)

    @pytest.fixture
    def mocked_peer_integration_data(self, mocked_app: MagicMock, mocked_model: MagicMock) -> dict:
        peer_integration = MagicMock()
        peer_integration.data = {mocked_app: {}}
        mocked_model.get_relation.return_value = peer_integration
        return peer_integration.data[mocked_app]

    def test_get_with_existing_key(
        self, mocked_peer_integration_data: dict, peer_data: PeerData
    ) -> None:
        mocked_peer_integration_data["key"] = '"val"'
        assert peer_data["key"] == "val"

    def test_get_with_missing_key(
        self, mocked_peer_integration_data: dict, peer_data: PeerData
    ) -> None:
        assert not peer_data["missing"]

    def test_get_without_peer_integration(
        self, mocked_model: MagicMock, peer_data: PeerData
    ) -> None:
        mocked_model.get_relation.return_value = None
        assert not peer_data["key"]

    def test_set(self, mocked_peer_integration_data: dict, peer_data: PeerData) -> None:
        peer_data["key"] = "val"
        assert mocked_peer_integration_data["key"] == '"val"'

    def test_set_without_integration(
        self,
        mocked_model: MagicMock,
        mocked_peer_integration_data: dict,
        peer_data: PeerData,
    ) -> None:
        mocked_model.get_relation.return_value = None
        peer_data["key"] = "val"

        assert not mocked_peer_integration_data

    def test_pop_with_existing_key(
        self, mocked_peer_integration_data: dict, peer_data: PeerData
    ) -> None:
        mocked_peer_integration_data["key"] = '"val"'

        actual = peer_data.pop("key")
        assert actual == "val"
        assert "key" not in mocked_peer_integration_data

    def test_pop_with_missing_key(
        self, mocked_peer_integration_data: dict, peer_data: PeerData
    ) -> None:
        assert not peer_data.pop("key")

    def test_pop_without_integration(
        self,
        mocked_model: MagicMock,
        mocked_peer_integration_data: dict,
        peer_data: PeerData,
    ) -> None:
        mocked_model.get_relation.return_value = None
        assert not peer_data.pop("key")

    def test_keys(self, mocked_peer_integration_data: dict, peer_data: PeerData) -> None:
        mocked_peer_integration_data.update({"x": "1", "y": "2"})
        assert list(peer_data.keys()) == ["x", "y"]

    def test_keys_without_integration(self, mocked_model: MagicMock, peer_data: PeerData) -> None:
        mocked_model.get_relation.return_value = None
        assert not peer_data.keys()


class TestDatabaseConfig:
    @pytest.fixture
    def database_config(self) -> DatabaseConfig:
        return DatabaseConfig(
            host="host",
            port="port",
            read_only_host="read-only-host",
            read_only_port="read-only-port",
            database="database",
            username="username",
            password="password",
            migration_version="migration_version",
            tls_enabled=True,
            tls_ca="ca-cert-content",
        )

    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        return create_autospec(DatabaseRequires)

    def test_to_service_configs(self, database_config: DatabaseConfig) -> None:
        service_configs = database_config.to_service_configs()
        assert service_configs == {
            "primary_db_host": "host",
            "primary_db_port": "port",
            "replica_db_host": "read-only-host",
            "replica_db_port": "read-only-port",
            "db_name": "database",
            "db_username": "username",
            "db_password": "password",
            "db_tls_enabled": True,
            "db_tls_ca": "ca-cert-content",
            "db_ca_cert_path": "/etc/postgresql/ca.pem",
        }

    def test_connection_string_empty(self) -> None:
        assert DatabaseConfig().connection_string == ""
        assert DatabaseConfig(host="host").connection_string == ""
        assert DatabaseConfig(username="user").connection_string == ""

    def test_connection_string_with_tls_and_ca(self, database_config: DatabaseConfig) -> None:
        assert (
            database_config.connection_string
            == "postgres://username:password@host:port/database?sslmode=verify-ca&sslrootcert=/etc/postgresql/ca.pem"
        )

    def test_connection_string_with_tls_no_ca(self) -> None:
        config = DatabaseConfig(
            host="host",
            port="5432",
            database="db",
            username="user",
            password="pwd",
            tls_enabled=True,
            tls_ca="",
        )
        assert config.connection_string == "postgres://user:pwd@host:5432/db?sslmode=require"

    def test_connection_string_tls_disabled(self) -> None:
        config = DatabaseConfig(
            host="host",
            port="5432",
            database="db",
            username="user",
            password="pwd",
            tls_enabled=False,
        )
        assert config.connection_string == "postgres://user:pwd@host:5432/db?sslmode=disable"

    def test_connection_string_tls_unannounced(self) -> None:
        config = DatabaseConfig(
            host="host",
            port="5432",
            database="db",
            username="user",
            password="pwd",
            tls_enabled=None,
        )
        assert config.connection_string == "postgres://user:pwd@host:5432/db"

    def test_load_with_integration(self, mocked_requirer: MagicMock) -> None:
        integration_id = 1
        mocked_requirer.relations = [MagicMock(id=integration_id)]
        mocked_requirer.database = "database"
        mocked_requirer.fetch_relation_data.return_value = {
            integration_id: {
                "endpoints": "host:port",
                "read-only-endpoints": "read-only-host:read-only-port",
                "username": "username",
                "password": "password",
            }
        }

        actual = DatabaseConfig.load(mocked_requirer)
        assert actual == DatabaseConfig(
            host="host",
            port="port",
            read_only_host="read-only-host",
            read_only_port="read-only-port",
            username="username",
            password="password",
            database="database",
            migration_version="migration_version_1",
            tls_enabled=None,
            tls_ca="",
        )

    def test_load_with_integration_tls_enabled(self, mocked_requirer: MagicMock) -> None:
        integration_id = 1
        mocked_requirer.relations = [MagicMock(id=integration_id)]
        mocked_requirer.database = "database"
        mocked_requirer.fetch_relation_data.return_value = {
            integration_id: {
                "endpoints": "host:port",
                "read-only-endpoints": "read-only-host:read-only-port",
                "username": "username",
                "password": "password",
                "tls": "True",
                "tls-ca": "ca-cert-content",
            }
        }

        actual = DatabaseConfig.load(mocked_requirer)
        assert actual == DatabaseConfig(
            host="host",
            port="port",
            read_only_host="read-only-host",
            read_only_port="read-only-port",
            username="username",
            password="password",
            database="database",
            migration_version="migration_version_1",
            tls_enabled=True,
            tls_ca="ca-cert-content",
        )

    def test_load_with_integration_tls_disabled(self, mocked_requirer: MagicMock) -> None:
        integration_id = 1
        mocked_requirer.relations = [MagicMock(id=integration_id)]
        mocked_requirer.database = "database"
        mocked_requirer.fetch_relation_data.return_value = {
            integration_id: {
                "endpoints": "host:port",
                "read-only-endpoints": "read-only-host:read-only-port",
                "username": "username",
                "password": "password",
                "tls": "False",
            }
        }

        actual = DatabaseConfig.load(mocked_requirer)
        assert actual == DatabaseConfig(
            host="host",
            port="port",
            read_only_host="read-only-host",
            read_only_port="read-only-port",
            username="username",
            password="password",
            database="database",
            migration_version="migration_version_1",
            tls_enabled=False,
            tls_ca="",
        )

    def test_load_without_integration(self, mocked_requirer: MagicMock) -> None:
        mocked_requirer.database = "database"
        mocked_requirer.relations = []

        actual = DatabaseConfig.load(mocked_requirer)
        assert actual == DatabaseConfig()


class TestPublicIngressIntegration:
    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        requirer = MagicMock()
        requirer.charm = MagicMock()
        requirer.charm.model.name = "test-model"
        requirer.charm.app.name = "ubuntu-sso"
        requirer.url = ""
        requirer.is_ready.return_value = False
        return requirer

    @pytest.fixture
    def public_ingress_integration(self, mocked_requirer: MagicMock) -> PublicIngressIntegration:
        return PublicIngressIntegration(mocked_requirer)

    def test_url_when_not_ready(
        self, public_ingress_integration: PublicIngressIntegration
    ) -> None:
        assert public_ingress_integration.url == ""

    def test_url_when_ready(
        self,
        mocked_requirer: MagicMock,
        public_ingress_integration: PublicIngressIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.url = "https://public.example.com"

        assert public_ingress_integration.url == "https://public.example.com"

    def test_to_service_configs_when_not_ready(
        self,
        public_ingress_integration: PublicIngressIntegration,
    ) -> None:
        assert public_ingress_integration.to_service_configs() == {
            "hostnames": ["ubuntu-sso.test-model.svc.cluster.local"],
        }

    def test_to_service_configs_when_ready(
        self,
        mocked_requirer: MagicMock,
        public_ingress_integration: PublicIngressIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.url = "https://public.example.com"

        assert public_ingress_integration.to_service_configs() == {
            "hostnames": ["ubuntu-sso.test-model.svc.cluster.local", "public.example.com"],
        }

    def test_to_env_vars_when_not_ready(
        self,
        public_ingress_integration: PublicIngressIntegration,
    ) -> None:
        assert public_ingress_integration.to_env_vars() == {
            "SSO_ROOT_URL": (
                f"http://ubuntu-sso.test-model.svc.cluster.local:{UBUNTU_SSO_SERVER_HTTP_PORT}"
            ),
        }

    def test_to_env_vars_when_ready(
        self,
        mocked_requirer: MagicMock,
        public_ingress_integration: PublicIngressIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.url = "https://public.example.com"

        assert public_ingress_integration.to_env_vars() == {
            "SSO_ROOT_URL": "https://public.example.com",
        }


class TestInternalIngressIntegration:
    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        requirer = MagicMock()
        requirer.charm = MagicMock()
        requirer.charm.model.name = "test-model"
        requirer.charm.app.name = "ubuntu-sso"
        requirer.url = ""
        requirer.is_ready.return_value = False
        return requirer

    @pytest.fixture
    def internal_ingress_integration(
        self, mocked_requirer: MagicMock
    ) -> InternalIngressIntegration:
        return InternalIngressIntegration(mocked_requirer)

    def test_url_when_not_ready(
        self, internal_ingress_integration: InternalIngressIntegration
    ) -> None:
        assert internal_ingress_integration.url == ""

    def test_url_when_ready(
        self,
        mocked_requirer: MagicMock,
        internal_ingress_integration: InternalIngressIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.url = "https://internal.example.com"

        assert internal_ingress_integration.url == "https://internal.example.com"

    def test_to_service_configs_when_not_ready(
        self,
        internal_ingress_integration: InternalIngressIntegration,
    ) -> None:
        assert internal_ingress_integration.to_service_configs() == {
            "admin_hostnames": [],
        }

    def test_to_service_configs_when_ready(
        self,
        mocked_requirer: MagicMock,
        internal_ingress_integration: InternalIngressIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.url = "https://internal.example.com"

        assert internal_ingress_integration.to_service_configs() == {
            "admin_hostnames": ["internal.example.com"],
        }


class TestCacheConfig:
    def test_url_defaults(self) -> None:
        assert CacheConfig().url == ""

    def test_url_without_credentials(self) -> None:
        config = CacheConfig(host="valkey-0", port="6379")
        assert config.url == "redis://valkey-0:6379"

    def test_url_with_credentials(self) -> None:
        config = CacheConfig(
            host="valkey-0",
            port="6379",
            username="sso_user",
            password="sso_password",
        )
        assert config.url == "redis://sso_user:sso_password@valkey-0:6379"

    def test_url_with_special_characters_in_credentials(self) -> None:
        config = CacheConfig(
            host="valkey-0",
            port="6379",
            username="sso user",
            password="p@ss:word with spaces",
        )
        assert config.url == "redis://sso%20user:p%40ss%3Aword%20with%20spaces@valkey-0:6379"
        parsed = urlsplit(config.url)
        assert unquote(parsed.username or "") == "sso user"
        assert unquote(parsed.password or "") == "p@ss:word with spaces"

    def test_url_with_tls_enabled(self) -> None:
        config = CacheConfig(
            host="valkey-0",
            port="6379",
            username="sso_user",
            password="sso_password",
            tls_enabled=True,
        )
        assert config.url == "rediss://sso_user:sso_password@valkey-0:6379"

    def test_to_service_configs(self) -> None:
        config = CacheConfig(
            host="valkey-0",
            port="6379",
            username="sso_user",
            password="sso_password",
        )
        assert config.to_service_configs() == {
            "cache_location": "redis://sso_user:sso_password@valkey-0:6379",
            "cache_tls_enabled": False,
            "cache_tls_ca": "",
            "cache_ca_cert_path": "/etc/valkey/ca.pem",
        }

    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        requirer = create_autospec(ResourceRequirerEventHandler)
        requirer.interface = MagicMock()
        return requirer

    def test_load_without_relation(self, mocked_requirer: MagicMock) -> None:
        mocked_requirer.relations = []

        config = CacheConfig.load(mocked_requirer)
        assert config == CacheConfig()
        assert config.to_service_configs() == {
            "cache_location": "",
            "cache_tls_enabled": False,
            "cache_tls_ca": "",
            "cache_ca_cert_path": "/etc/valkey/ca.pem",
        }

    def test_load_with_relation(self, mocked_requirer: MagicMock) -> None:
        mocked_relation = MagicMock(id=1, app=MagicMock())
        mocked_requirer.relations = [mocked_relation]
        mock_model = MagicMock()
        mock_model.requests = [
            ValkeyResponseModel(
                endpoints="10.0.0.10:6379",
                username="sso_user",
                password="sso_password",
            )
        ]
        mocked_requirer.interface.build_model.return_value = mock_model

        config = CacheConfig.load(mocked_requirer)
        assert config == CacheConfig(
            host="10.0.0.10",
            port="6379",
            username="sso_user",
            password="sso_password",
            tls_enabled=None,
            tls_ca="",
        )
        assert config.to_service_configs() == {
            "cache_location": "redis://sso_user:sso_password@10.0.0.10:6379",
            "cache_tls_enabled": False,
            "cache_tls_ca": "",
            "cache_ca_cert_path": "/etc/valkey/ca.pem",
        }

    def test_load_with_tls(self, mocked_requirer: MagicMock) -> None:
        mocked_relation = MagicMock(id=1, app=MagicMock())
        mocked_requirer.relations = [mocked_relation]
        mock_model = MagicMock()
        mock_model.requests = [
            ValkeyResponseModel(
                endpoints="10.0.0.10:6379",
                username="sso_user",
                password="sso_password",
                tls=True,
                tls_ca="ca-cert",
            )
        ]
        mocked_requirer.interface.build_model.return_value = mock_model

        config = CacheConfig.load(mocked_requirer)
        assert config == CacheConfig(
            host="10.0.0.10",
            port="6379",
            username="sso_user",
            password="sso_password",
            tls_enabled=True,
            tls_ca="ca-cert",
        )
        assert config.to_service_configs() == {
            "cache_location": "rediss://sso_user:sso_password@10.0.0.10:6379",
            "cache_tls_enabled": True,
            "cache_tls_ca": "ca-cert",
            "cache_ca_cert_path": "/etc/valkey/ca.pem",
        }

    def test_load_when_build_model_fails(
        self, mocked_requirer: MagicMock, caplog: pytest.LogCaptureFixture
    ) -> None:
        mocked_relation = MagicMock(id=1, app=MagicMock())
        mocked_requirer.relations = [mocked_relation]
        mocked_requirer.interface.build_model.side_effect = DataInterfacesError("Invalid databag")

        config = CacheConfig.load(mocked_requirer)
        assert config == CacheConfig()
        assert "Failed to load cache configuration" in caplog.text

    def test_load_when_no_requests(self, mocked_requirer: MagicMock) -> None:
        mocked_relation = MagicMock(id=1, app=MagicMock())
        mocked_requirer.relations = [mocked_relation]
        mock_model = MagicMock()
        mock_model.requests = []
        mocked_requirer.interface.build_model.return_value = mock_model

        config = CacheConfig.load(mocked_requirer)
        assert config == CacheConfig()

    def test_load_when_no_endpoints(self, mocked_requirer: MagicMock) -> None:
        mocked_relation = MagicMock(id=1, app=MagicMock())
        mocked_requirer.relations = [mocked_relation]
        mock_model = MagicMock()
        mock_model.requests = [ValkeyResponseModel(endpoints="")]
        mocked_requirer.interface.build_model.return_value = mock_model

        config = CacheConfig.load(mocked_requirer)
        assert config == CacheConfig()


class TestPublicRouteIntegration:
    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        requirer = MagicMock()
        requirer.is_ready.return_value = False
        requirer.external_host = ""
        requirer.tls_enabled = False
        return requirer

    @pytest.fixture
    def mocked_model(self) -> MagicMock:
        model = MagicMock()
        model.name = "test-model"
        model.app.name = "ubuntu-sso"
        return model

    @pytest.fixture
    def mocked_unit(self) -> MagicMock:
        unit = MagicMock()
        unit.is_leader.return_value = True
        return unit

    @pytest.fixture
    def public_route_integration(
        self,
        mocked_requirer: MagicMock,
        mocked_model: MagicMock,
        mocked_unit: MagicMock,
    ) -> PublicRouteIntegration:
        return PublicRouteIntegration(mocked_requirer, mocked_model, mocked_unit)

    def test_url_when_not_ready(self, public_route_integration: PublicRouteIntegration) -> None:
        assert not public_route_integration.is_related
        assert public_route_integration.url == ""

    def test_url_when_ready_without_tls(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.external_host = "sso.example.com"
        mocked_requirer.tls_enabled = False

        assert public_route_integration.is_related
        assert public_route_integration.url == "http://sso.example.com"

    def test_url_when_ready_with_tls(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.external_host = "sso.example.com"
        mocked_requirer.tls_enabled = True

        assert public_route_integration.url == "https://sso.example.com"

    def test_to_service_configs_when_empty_external_host(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.external_host = ""

        assert public_route_integration.to_service_configs() == {
            "hostnames": ["ubuntu-sso.test-model.svc.cluster.local"],
        }

    def test_to_service_configs_when_external_host_set(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.external_host = "sso.example.com"
        mocked_requirer.tls_enabled = True

        assert public_route_integration.to_service_configs() == {
            "hostnames": ["ubuntu-sso.test-model.svc.cluster.local", "sso.example.com"],
        }

    def test_to_env_vars_fallback_when_empty_external_host(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.external_host = ""

        assert public_route_integration.to_env_vars() == {
            "SSO_ROOT_URL": (
                f"http://ubuntu-sso.test-model.svc.cluster.local:{UBUNTU_SSO_SERVER_HTTP_PORT}"
            ),
        }

    def test_to_env_vars_when_external_host_set(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.external_host = "sso.example.com"
        mocked_requirer.tls_enabled = True

        assert public_route_integration.to_env_vars() == {
            "SSO_ROOT_URL": "https://sso.example.com",
        }

    def test_sync_routes_when_not_ready(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        public_route_integration.sync_routes()
        mocked_requirer.submit_config.assert_not_called()

    def test_sync_routes_when_non_leader(
        self,
        mocked_requirer: MagicMock,
        mocked_unit: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_unit.is_leader.return_value = False

        public_route_integration.sync_routes()
        mocked_requirer.submit_config.assert_not_called()

    def test_sync_routes_when_unauthorized_error_raised(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.submit_config.side_effect = UnauthorizedError()

        with caplog.at_level(logging.DEBUG):
            public_route_integration.sync_routes()

        assert "Skipping route submission on non-leader unit." in caplog.text

    @pytest.mark.parametrize(
        ("tls_enabled", "expected_port"),
        [(False, 80), (True, 443)],
    )
    def test_sync_routes_submits_full_public_contract(
        self,
        tls_enabled: bool,
        expected_port: int,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.tls_enabled = tls_enabled

        public_route_integration.sync_routes()

        mocked_requirer.submit_config.assert_called_once()
        config: IstioIngressRouteConfig = mocked_requirer.submit_config.call_args.args[0]
        assert config.model == "test-model"
        assert len(config.listeners) == 1
        assert config.listeners[0].port == expected_port
        assert config.listeners[0].protocol == ProtocolType.HTTP
        assert config.grpc_routes == []

        expected_matchers = {
            (HTTPPathMatchType.Exact, "/"),
            (HTTPPathMatchType.RegularExpression, r"^/\+.*$"),
            (HTTPPathMatchType.PathPrefix, "/api/v2"),
            (HTTPPathMatchType.PathPrefix, "/api/1.0"),
            (HTTPPathMatchType.PathPrefix, "/api/1.1"),
            (HTTPPathMatchType.PathPrefix, "/assets"),
            (HTTPPathMatchType.PathPrefix, "/combo"),
            (HTTPPathMatchType.PathPrefix, "/saml"),
            (HTTPPathMatchType.PathPrefix, "/token"),
            (HTTPPathMatchType.PathPrefix, "/confirm-account"),
            (HTTPPathMatchType.PathPrefix, "/openid"),
            (HTTPPathMatchType.PathPrefix, "/consumer"),
            (HTTPPathMatchType.PathPrefix, "/verify"),
            (HTTPPathMatchType.PathPrefix, "/delete"),
            (HTTPPathMatchType.PathPrefix, "/invalidate-email"),
            (HTTPPathMatchType.PathPrefix, "/terms"),
            (HTTPPathMatchType.PathPrefix, "/privacy"),
            (HTTPPathMatchType.Exact, "/two_factor_auth"),
            (HTTPPathMatchType.Exact, "/set_language"),
            (HTTPPathMatchType.Exact, "/logout/"),
            (HTTPPathMatchType.Exact, "/login_by_token"),
            (HTTPPathMatchType.Exact, "/sync_2fa"),
            (HTTPPathMatchType.Exact, "/activity"),
            (HTTPPathMatchType.Exact, "/ssh-keys"),
            (HTTPPathMatchType.Exact, "/robots.txt"),
            (HTTPPathMatchType.Exact, "/one-redirect"),
            (HTTPPathMatchType.RegularExpression, "^/[A-Za-z0-9]{16}(/.*)?$"),
            (
                HTTPPathMatchType.RegularExpression,
                "^/device-(list|addition|removal/.*|rename/.*|print/.*|generate/.*|verify)$",
            ),
            (HTTPPathMatchType.RegularExpression, "^/[A-Za-z_]+/\\+openid$"),
        }

        actual_matchers: set[tuple[HTTPPathMatchType, str]] = set()
        for route in config.http_routes:
            assert route.listener == config.listeners[0]
            assert route.backends == [BackendRef(service="ubuntu-sso", port=8000)]
            assert not route.filters
            assert route.matches is not None
            assert len(route.matches) == 1
            path_match = route.matches[0].path
            assert path_match is not None
            assert path_match.value not in {"/admin", "/preflight"}
            actual_matchers.add((path_match.type, path_match.value))

        assert actual_matchers == expected_matchers


class TestInternalRouteIntegration:
    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        requirer = MagicMock()
        requirer.is_ready.return_value = False
        requirer.external_host = ""
        requirer.tls_enabled = False
        return requirer

    @pytest.fixture
    def mocked_model(self) -> MagicMock:
        model = MagicMock()
        model.name = "test-model"
        model.app.name = "ubuntu-sso"
        return model

    @pytest.fixture
    def mocked_unit(self) -> MagicMock:
        unit = MagicMock()
        unit.is_leader.return_value = True
        return unit

    @pytest.fixture
    def internal_route_integration(
        self,
        mocked_requirer: MagicMock,
        mocked_model: MagicMock,
        mocked_unit: MagicMock,
    ) -> InternalRouteIntegration:
        return InternalRouteIntegration(mocked_requirer, mocked_model, mocked_unit)

    def test_to_service_configs_when_not_ready(
        self,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        assert internal_route_integration.to_service_configs() == {"admin_hostnames": []}

    def test_to_service_configs_when_ready(
        self,
        mocked_requirer: MagicMock,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.external_host = "admin.sso.internal"

        assert internal_route_integration.to_service_configs() == {
            "admin_hostnames": ["admin.sso.internal"],
        }

    def test_sync_routes_submits_admin_and_assets_only(
        self,
        mocked_requirer: MagicMock,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_requirer.tls_enabled = True

        internal_route_integration.sync_routes()

        mocked_requirer.submit_config.assert_called_once()
        config: IstioIngressRouteConfig = mocked_requirer.submit_config.call_args.args[0]
        assert config.listeners[0].port == 443
        assert len(config.http_routes) == 2

        matchers = set()
        for route in config.http_routes:
            assert route.backends == [BackendRef(service="ubuntu-sso", port=8000)]
            assert route.matches is not None
            assert len(route.matches) == 1
            path_match = route.matches[0].path
            assert path_match is not None
            matchers.add((path_match.type, path_match.value))

        assert matchers == {
            (HTTPPathMatchType.PathPrefix, "/admin"),
            (HTTPPathMatchType.PathPrefix, "/assets"),
        }

    def test_sync_routes_when_non_leader(
        self,
        mocked_requirer: MagicMock,
        mocked_unit: MagicMock,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        mocked_requirer.is_ready.return_value = True
        mocked_unit.is_leader.return_value = False

        internal_route_integration.sync_routes()
        mocked_requirer.submit_config.assert_not_called()


class TestPublicEndpointIntegration:
    @pytest.fixture
    def mocked_ingress(self) -> MagicMock:
        ingress = MagicMock()
        ingress.is_related = False
        ingress.to_service_configs.return_value = {"hostnames": ["svc.cluster.local"]}
        ingress.to_env_vars.return_value = {"SSO_ROOT_URL": "http://svc.cluster.local:8000"}
        return ingress

    @pytest.fixture
    def mocked_route(self) -> MagicMock:
        route = MagicMock()
        route.is_related = False
        route.to_service_configs.return_value = {
            "hostnames": ["svc.cluster.local", "sso.example.com"]
        }
        route.to_env_vars.return_value = {"SSO_ROOT_URL": "https://sso.example.com"}
        return route

    def test_uses_route_when_only_route_is_related(
        self, mocked_ingress: MagicMock, mocked_route: MagicMock
    ) -> None:
        mocked_route.is_related = True
        facade = PublicEndpointIntegration(mocked_ingress, mocked_route)

        assert not facade.is_conflicted
        assert facade.to_service_configs() == {
            "hostnames": ["svc.cluster.local", "sso.example.com"]
        }
        assert facade.to_env_vars() == {"SSO_ROOT_URL": "https://sso.example.com"}

        facade.sync_routes()
        mocked_route.sync_routes.assert_called_once()

    def test_skips_sync_when_conflicted(
        self, mocked_ingress: MagicMock, mocked_route: MagicMock
    ) -> None:
        mocked_ingress.is_related = True
        mocked_route.is_related = True
        facade = PublicEndpointIntegration(mocked_ingress, mocked_route)

        assert facade.is_conflicted
        facade.sync_routes()
        mocked_route.sync_routes.assert_not_called()


class TestInternalEndpointIntegration:
    @pytest.fixture
    def mocked_ingress(self) -> MagicMock:
        ingress = MagicMock()
        ingress.is_related = False
        ingress.to_service_configs.return_value = {"admin_hostnames": ["ingress-admin.test"]}
        return ingress

    @pytest.fixture
    def mocked_route(self) -> MagicMock:
        route = MagicMock()
        route.is_related = False
        route.to_service_configs.return_value = {"admin_hostnames": ["admin.sso.internal"]}
        return route

    def test_uses_route_when_only_route_is_related(
        self, mocked_ingress: MagicMock, mocked_route: MagicMock
    ) -> None:
        mocked_route.is_related = True
        facade = InternalEndpointIntegration(mocked_ingress, mocked_route)

        assert not facade.is_conflicted
        assert facade.to_service_configs() == {"admin_hostnames": ["admin.sso.internal"]}

        facade.sync_routes()
        mocked_route.sync_routes.assert_called_once()

    def test_clears_hostnames_and_skips_sync_when_conflicted(
        self,
        mocked_ingress: MagicMock,
        mocked_route: MagicMock,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        mocked_ingress.is_related = True
        mocked_route.is_related = True
        facade = InternalEndpointIntegration(mocked_ingress, mocked_route)

        assert facade.is_conflicted
        assert facade.to_service_configs() == {"admin_hostnames": []}

        with caplog.at_level(logging.WARNING):
            facade.sync_routes()

        mocked_route.sync_routes.assert_not_called()
        assert "mutually exclusive" in caplog.text
