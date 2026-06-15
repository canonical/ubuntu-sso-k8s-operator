# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from unittest.mock import MagicMock, create_autospec

import pytest
from charms.data_platform_libs.v0.data_interfaces import DatabaseRequires
from charms.redis_k8s.v0.redis import RedisRequires

from constants import UBUNTU_SSO_SERVER_HTTP_PORT
from integrations import (
    CacheIntegration,
    DatabaseConfig,
    InternalRouteIntegration,
    PeerData,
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
        }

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
        )

    def test_load_without_integration(self, mocked_requirer: MagicMock) -> None:
        mocked_requirer.database = "database"
        mocked_requirer.relations = []

        actual = DatabaseConfig.load(mocked_requirer)
        assert actual == DatabaseConfig()


class TestPublicRouteIntegration:
    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        requirer = MagicMock()
        requirer._charm = MagicMock()
        requirer._charm.model.name = "test-model"
        requirer._charm.app.name = "ubuntu-sso"
        requirer.scheme = "https"
        requirer.external_host = ""
        return requirer

    @pytest.fixture
    def public_route_integration(self, mocked_requirer: MagicMock) -> PublicRouteIntegration:
        return PublicRouteIntegration(mocked_requirer)

    def test_url_without_external_host(
        self, public_route_integration: PublicRouteIntegration
    ) -> None:
        assert public_route_integration.url == ""

    def test_url_with_external_host(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.external_host = "public.example.com"

        assert public_route_integration.url == "https://public.example.com"

    def test_config_without_url(self, public_route_integration: PublicRouteIntegration) -> None:
        assert public_route_integration.config == {}

    def test_config_with_url(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.external_host = "public.example.com"

        config = public_route_integration.config

        routers = config["http"]["routers"]
        # Spec: every public-route router rule MUST exclude `/admin`.
        expected_rule = "PathPrefix(`/`) && !PathPrefix(`/admin`)"
        for router in routers.values():
            assert router["rule"] == expected_rule
            assert "!PathPrefix(`/admin`)" in router["rule"]
        assert (
            routers["juju-test-model-ubuntu-sso-root-router"]["service"]
            == "juju-test-model-ubuntu-sso-service"
        )
        assert (
            routers["juju-test-model-ubuntu-sso-root-router-tls"]["tls"]["domains"][0]["main"]
            == "public.example.com"
        )
        assert config["http"]["services"]["juju-test-model-ubuntu-sso-service"]["loadBalancer"][
            "servers"
        ][0]["url"] == (
            f"http://ubuntu-sso.test-model.svc.cluster.local:{UBUNTU_SSO_SERVER_HTTP_PORT}"
        )

    def test_to_service_configs_without_url(
        self,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        assert public_route_integration.to_service_configs() == {
            "hostnames": ["ubuntu-sso.test-model.svc.cluster.local"],
        }

    def test_to_service_configs_with_url(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.external_host = "public.example.com"

        assert public_route_integration.to_service_configs() == {
            "hostnames": ["ubuntu-sso.test-model.svc.cluster.local", "public.example.com"],
        }

    def test_to_env_vars_without_url(
        self,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        assert public_route_integration.to_env_vars() == {
            "SSO_ROOT_URL": (
                f"http://ubuntu-sso.test-model.svc.cluster.local:{UBUNTU_SSO_SERVER_HTTP_PORT}"
            ),
        }

    def test_to_env_vars_with_url(
        self,
        mocked_requirer: MagicMock,
        public_route_integration: PublicRouteIntegration,
    ) -> None:
        mocked_requirer.external_host = "public.example.com"

        assert public_route_integration.to_env_vars() == {
            "SSO_ROOT_URL": "https://public.example.com",
        }


class TestInternalRouteIntegration:
    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        requirer = MagicMock()
        requirer._charm = MagicMock()
        requirer._charm.model.name = "test-model"
        requirer._charm.app.name = "ubuntu-sso"
        requirer.scheme = "https"
        requirer.external_host = ""
        return requirer

    @pytest.fixture
    def internal_route_integration(self, mocked_requirer: MagicMock) -> InternalRouteIntegration:
        return InternalRouteIntegration(mocked_requirer)

    def test_when_url_without_external_host(
        self, internal_route_integration: InternalRouteIntegration
    ) -> None:
        assert internal_route_integration.url == ""

    def test_when_url_with_external_host(
        self,
        mocked_requirer: MagicMock,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        mocked_requirer.external_host = "internal.example.com"

        assert internal_route_integration.url == "https://internal.example.com"

    def test_when_config_without_url(
        self, internal_route_integration: InternalRouteIntegration
    ) -> None:
        assert internal_route_integration.config == {}

    def test_when_config_with_url_admin_and_assets_rules(
        self,
        mocked_requirer: MagicMock,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        mocked_requirer.external_host = "internal.example.com"

        config = internal_route_integration.config

        routers = config["http"]["routers"]
        # Spec: every router rule MUST match exactly /admin OR /assets
        expected_rule = "PathPrefix(`/admin`) || PathPrefix(`/assets`)"
        for router in routers.values():
            assert router["rule"] == expected_rule
        # Spec: exactly one web and one websecure router
        entry_points = sorted(ep for router in routers.values() for ep in router["entryPoints"])
        assert entry_points == ["web", "websecure"]

    def test_when_config_with_url_service_url(
        self,
        mocked_requirer: MagicMock,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        mocked_requirer.external_host = "internal.example.com"

        config = internal_route_integration.config

        services = config["http"]["services"]
        assert len(services) == 1
        service = next(iter(services.values()))
        assert service["loadBalancer"]["servers"][0]["url"] == (
            f"http://ubuntu-sso.test-model.svc.cluster.local:{UBUNTU_SSO_SERVER_HTTP_PORT}"
        )

    def test_to_service_configs_without_url(
        self,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        actual = internal_route_integration.to_service_configs()

        assert actual == {"admin_hostnames": []}
        assert "hostnames" not in actual

    def test_to_service_configs_with_url(
        self,
        mocked_requirer: MagicMock,
        internal_route_integration: InternalRouteIntegration,
    ) -> None:
        # Spec: integration SHALL contribute the internal Traefik's
        # external hostname under `admin_hostnames` (NOT `hostnames`).
        mocked_requirer.external_host = "internal.example.com"

        actual = internal_route_integration.to_service_configs()

        assert actual == {"admin_hostnames": ["internal.example.com"]}
        assert "hostnames" not in actual


class TestCacheIntegration:
    @pytest.fixture
    def mocked_requirer(self) -> MagicMock:
        return create_autospec(RedisRequires)

    @pytest.fixture
    def cache_integration(self, mocked_requirer: MagicMock) -> CacheIntegration:
        return CacheIntegration(mocked_requirer)

    def test_to_service_configs_with_redis_url(
        self,
        mocked_requirer: MagicMock,
        cache_integration: CacheIntegration,
    ) -> None:
        mocked_requirer.url = "redis://10.0.0.10:6379"

        assert cache_integration.to_service_configs() == {
            "cache_location": "redis://10.0.0.10:6379",
        }

    def test_to_service_configs_without_redis_url(
        self,
        mocked_requirer: MagicMock,
        cache_integration: CacheIntegration,
    ) -> None:
        mocked_requirer.url = ""

        assert cache_integration.to_service_configs() == {
            "cache_location": "redis://127.0.0.1:6379",
        }
