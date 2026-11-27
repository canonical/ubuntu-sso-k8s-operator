# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import json
from unittest.mock import MagicMock, PropertyMock, create_autospec

import pytest
from ops import ActiveStatus, Container, Unit, testing
from pytest_mock import MockerFixture


@pytest.fixture(autouse=True)
def mocked_k8s_resource_patch(mocker: MockerFixture) -> None:
    mocker.patch(
        "charms.observability_libs.v0.kubernetes_compute_resources_patch.ResourcePatcher",
        autospec=True,
    )
    mocker.patch.multiple(
        "charm.KubernetesComputeResourcesPatch",
        _namespace="testing",
        _patch=lambda *args, **kwargs: None,
        is_ready=lambda *args, **kwargs: True,
        get_status=lambda *args, **kwargs: ActiveStatus(),
    )


@pytest.fixture(autouse=True)
def mocked_k8s_manager(mocker: MockerFixture) -> MagicMock:
    return mocker.patch("charm.KubernetesResourceManager", autospec=True)


@pytest.fixture
def mocked_container() -> MagicMock:
    return create_autospec(Container)


@pytest.fixture
def mocked_unit(mocked_container: MagicMock) -> MagicMock:
    mocked = create_autospec(Unit)
    mocked.get_container.return_value = mocked_container
    return mocked


@pytest.fixture
def mocked_workload_service(mocker: MockerFixture) -> MagicMock:
    return mocker.patch("charm.WorkloadService", autospec=True)


@pytest.fixture
def mocked_workload_service_version(mocker: MockerFixture) -> MagicMock:
    return mocker.patch(
        "charm.WorkloadService.version", new_callable=PropertyMock, return_value="1.0.0"
    )


@pytest.fixture
def mocked_workload_service_running(mocker: MockerFixture) -> MagicMock:
    return mocker.patch(
        "charm.WorkloadService.is_running", new_callable=PropertyMock, return_value=True
    )


@pytest.fixture
def mocked_database_resource_created(mocker: MockerFixture) -> MagicMock:
    return mocker.patch("charm.DatabaseRequires.is_resource_created", return_value=True)


@pytest.fixture
def mocked_charm_holistic_handler(mocker: MockerFixture) -> MagicMock:
    return mocker.patch("charm.UbuntuSSOCharm._holistic_handler")


@pytest.fixture
def mocked_migration_needed(mocker: MockerFixture) -> MagicMock:
    return mocker.patch(
        "charm.UbuntuSSOCharm.migration_needed", new_callable=PropertyMock, return_value=True
    )


@pytest.fixture
def peer_integration() -> testing.PeerRelation:
    return testing.PeerRelation(
        endpoint="peer",
        interface="ubuntu-sso-peer",
    )


@pytest.fixture
def database_integration() -> testing.Relation:
    return testing.Relation(
        endpoint="database",
        interface="postgresql_client",
        remote_app_name="postgresql-k8s",
        remote_app_data={
            "data": '{"database": "identityprovider", "extra-user-roles": "SUPERUSER"}',
            "database": "database",
            "endpoints": "endpoints",
            "username": "username",
            "password": "password",
        },
    )


@pytest.fixture
def public_ingress_integration() -> testing.Relation:
    return testing.Relation(
        endpoint="public-ingress",
        interface="ingress",
        remote_app_name="public-ingress",
        remote_app_data={"ingress": '{"url": "https://test.example.com"}'},
    )


@pytest.fixture
def internal_ingress_integration() -> testing.Relation:
    return testing.Relation(
        endpoint="internal-ingress",
        interface="ingress",
        remote_app_name="internal-ingress",
        remote_app_data={"ingress": '{"url": "https://admin.internal.example.com"}'},
    )


@pytest.fixture
def public_route_integration() -> testing.Relation:
    return testing.Relation(
        endpoint="public-route",
        interface="istio_ingress_route",
        remote_app_name="istio-ingress-public",
        remote_app_data={"external_host": "sso.example.com", "tls_enabled": "True"},
    )


@pytest.fixture
def internal_route_integration() -> testing.Relation:
    return testing.Relation(
        endpoint="internal-route",
        interface="istio_ingress_route",
        remote_app_name="istio-ingress-admin",
        remote_app_data={"external_host": "admin.sso.internal", "tls_enabled": "True"},
    )


@pytest.fixture
def cache_secret() -> testing.Secret:
    return testing.Secret(
        {"username": "sso_user", "password": "sso_password"},
    )


@pytest.fixture
def cache_integration(cache_secret: testing.Secret) -> testing.Relation:
    req_id = "req1"
    return testing.Relation(
        endpoint="cache",
        interface="valkey_client",
        remote_app_name="valkey",
        remote_app_data={
            "version": "v1",
            "requests": json.dumps([
                {
                    "request-id": req_id,
                    "resource": "*",
                    "endpoints": "valkey-0.valkey-endpoints.testing.svc.cluster.local:6379",
                    "secret-user": cache_secret.id,
                }
            ]),
            "data": json.dumps({
                req_id: {
                    "resource": "*",
                    "request-id": req_id,
                }
            }),
        },
    )


@pytest.fixture
def django_secret() -> testing.Secret:
    return testing.Secret(
        {"secret": "test-secret-key"},
        label="django_secret_key",
    )
