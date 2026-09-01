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
    InternalIngressIntegration,
    PeerData,
    PublicIngressIntegration,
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
