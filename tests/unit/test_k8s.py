# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import http
from unittest.mock import MagicMock, create_autospec, patch

import pytest
from lightkube import Client
from lightkube.core.exceptions import ApiError
from lightkube.models.core_v1 import LocalObjectReference
from lightkube.models.meta_v1 import Status
from lightkube.resources.apps_v1 import StatefulSet
from lightkube.resources.batch_v1 import CronJob
from lightkube.resources.core_v1 import Secret

from exceptions import KubernetesClientError
from k8s import (
    K8sCronJob,
    K8sSecret,
    KubernetesResourceManager,
    LaunchpadSSOSyncCronJob,
    LPDbCredsSecret,
    SSODbCredsSecret,
    SyncResourceGroup,
    SyncSecretsGroup,
)


class TestK8sSecret:
    def test_k8s_secret(self) -> None:
        secret = K8sSecret("my-secret", {"key": "val"})
        assert secret.name == "my-secret"
        assert secret.resource_type == Secret
        built = secret.build("my-namespace")
        assert built.metadata.name == "my-secret"
        assert built.metadata.namespace == "my-namespace"
        assert built.stringData == {"key": "val"}


class TestDbCredsSecrets:
    @pytest.mark.parametrize(
        "secret_class, expected_name, expected_data",
        [
            (SSODbCredsSecret, "sso-db-creds", {"sso-conn-str": "conn-str"}),
            (LPDbCredsSecret, "lp-db-creds", {"lp-conn-str": "conn-str"}),
        ],
    )
    def test_db_creds_secret(
        self,
        secret_class: type[SSODbCredsSecret | LPDbCredsSecret],
        expected_name: str,
        expected_data: dict[str, str],
    ) -> None:
        secret = secret_class("conn-str")
        assert secret.name == expected_name
        assert secret.data == expected_data

    def test_sso_db_creds_secret_with_ca(self) -> None:
        secret = SSODbCredsSecret("conn-str", "ca-cert-content")
        assert secret.name == "sso-db-creds"
        assert secret.data == {
            "sso-conn-str": "conn-str",
            "ca.pem": "ca-cert-content",
        }


class TestK8sCronJob:
    def test_k8s_cronjob(self) -> None:
        cronjob = K8sCronJob("my-cronjob", "*/5 * * * *", "my-image", ["my-cmd"], [])
        assert cronjob.name == "my-cronjob"
        assert cronjob.resource_type == CronJob
        built = cronjob.build("my-namespace")
        assert built.metadata.name == "my-cronjob"
        assert built.metadata.namespace == "my-namespace"
        assert built.spec.schedule == "*/5 * * * *"
        assert built.spec.jobTemplate.spec.template.spec.containers[0].image == "my-image"
        assert built.spec.jobTemplate.spec.template.spec.containers[0].command == ["my-cmd"]
        assert built.spec.jobTemplate.spec.template.spec.imagePullSecrets is None

    def test_k8s_cronjob_with_image_pull_secrets(self) -> None:
        secrets = [LocalObjectReference(name="reg-cred")]
        cronjob = K8sCronJob(
            "my-cronjob",
            "*/5 * * * *",
            "my-image",
            ["my-cmd"],
            [],
            image_pull_secrets=secrets,
        )
        built = cronjob.build("my-namespace")
        assert built.spec.jobTemplate.spec.template.spec.imagePullSecrets == secrets

    def test_launchpad_sso_sync_cronjob(self) -> None:
        cronjob = LaunchpadSSOSyncCronJob("*/5 * * * *", "sync", "my-image", "INFO")
        assert cronjob.name == "launchpad-sso-sync"
        built = cronjob.build("my-namespace")
        assert built.spec.schedule == "*/5 * * * *"

        container = built.spec.jobTemplate.spec.template.spec.containers[0]
        assert container.image == "my-image"
        assert container.command == [
            "/app/env/bin/sso-db-sync",
            "--mode",
            "sync",
            "--log-level",
            "INFO",
        ]
        assert container.volumeMounts is None
        assert built.spec.jobTemplate.spec.template.spec.volumes is None
        assert built.spec.jobTemplate.spec.template.spec.imagePullSecrets is None

        env_vars = {env.name: env for env in container.env}

        assert "SSO_CONN_STR" in env_vars
        assert env_vars["SSO_CONN_STR"].valueFrom.secretKeyRef.name == "sso-db-creds"
        assert env_vars["SSO_CONN_STR"].valueFrom.secretKeyRef.key == "sso-conn-str"

        assert "LP_CONN_STR" in env_vars
        assert env_vars["LP_CONN_STR"].valueFrom.secretKeyRef.name == "lp-db-creds"
        assert env_vars["LP_CONN_STR"].valueFrom.secretKeyRef.key == "lp-conn-str"

    def test_launchpad_sso_sync_cronjob_with_image_pull_secrets(self) -> None:
        secrets = [LocalObjectReference(name="reg-cred")]
        cronjob = LaunchpadSSOSyncCronJob(
            "*/5 * * * *",
            "sync",
            "my-image",
            "INFO",
            image_pull_secrets=secrets,
        )
        built = cronjob.build("my-namespace")
        assert built.spec.jobTemplate.spec.template.spec.imagePullSecrets == secrets

    def test_launchpad_sso_sync_cronjob_with_ca(self) -> None:
        cronjob = LaunchpadSSOSyncCronJob(
            "*/5 * * * *", "sync", "my-image", "INFO", sso_ca_cert="my-ca"
        )
        built = cronjob.build("my-namespace")

        container = built.spec.jobTemplate.spec.template.spec.containers[0]
        assert container.volumeMounts is not None
        assert len(container.volumeMounts) == 1
        assert container.volumeMounts[0].name == "sso-db-ca"
        assert container.volumeMounts[0].mountPath == "/etc/postgresql"
        assert container.volumeMounts[0].readOnly is True

        pod_spec = built.spec.jobTemplate.spec.template.spec
        assert pod_spec.volumes is not None
        assert len(pod_spec.volumes) == 1
        assert pod_spec.volumes[0].name == "sso-db-ca"
        assert pod_spec.volumes[0].secret.secretName == "sso-db-creds"
        assert pod_spec.volumes[0].secret.items[0].key == "ca.pem"
        assert pod_spec.volumes[0].secret.items[0].path == "ca.pem"


class TestResourceGroups:
    def test_sync_secrets_group(self) -> None:
        group = SyncSecretsGroup("sso-conn", "lp-conn", "ca-cert")
        resources = group.build_resources()
        assert len(resources) == 2

        assert isinstance(resources[0], SSODbCredsSecret)
        assert resources[0].name == "sso-db-creds"
        assert resources[0].data["ca.pem"] == "ca-cert"

        assert isinstance(resources[1], LPDbCredsSecret)
        assert resources[1].name == "lp-db-creds"

        locators = group.build_locators()
        assert len(locators) == 2
        assert locators[0].name == "sso-db-creds"
        assert locators[0].resource_type == Secret
        assert locators[1].name == "lp-db-creds"
        assert locators[1].resource_type == Secret

    def test_sync_resource_group(self) -> None:
        group = SyncResourceGroup(
            "sso-conn", "lp-conn", "*/5 * * * *", "sync", "my-image", "INFO", "ca-cert"
        )
        resources = group.build_resources()
        assert len(resources) == 3

        assert isinstance(resources[0], SSODbCredsSecret)
        assert resources[0].name == "sso-db-creds"
        assert resources[0].data["ca.pem"] == "ca-cert"

        assert isinstance(resources[1], LPDbCredsSecret)
        assert resources[1].name == "lp-db-creds"

        assert isinstance(resources[2], LaunchpadSSOSyncCronJob)
        assert resources[2].name == "launchpad-sso-sync"
        assert len(resources[2].volumes) == 1
        assert resources[2].image_pull_secrets == []

        locators = group.build_locators()
        assert len(locators) == 3
        assert locators[2].name == "launchpad-sso-sync"
        assert locators[2].resource_type == CronJob

    def test_sync_resource_group_with_image_pull_secrets(self) -> None:
        secrets = [LocalObjectReference(name="reg-cred")]
        group = SyncResourceGroup(
            "sso-conn",
            "lp-conn",
            "*/5 * * * *",
            "sync",
            "my-image",
            "INFO",
            "ca-cert",
            image_pull_secrets=secrets,
        )
        resources = group.build_resources()
        assert isinstance(resources[2], LaunchpadSSOSyncCronJob)
        assert resources[2].image_pull_secrets == secrets


class TestKubernetesResourceManager:
    @pytest.fixture
    def manager(self) -> KubernetesResourceManager:
        return KubernetesResourceManager("my-namespace", "my-app")

    @pytest.fixture
    def mock_client(self) -> MagicMock:
        return MagicMock(spec=Client)

    @pytest.fixture
    def configured_manager(
        self, manager: KubernetesResourceManager, mock_client: MagicMock
    ) -> KubernetesResourceManager:
        manager._client = mock_client
        return manager

    @pytest.fixture
    def mock_statefulset(self) -> MagicMock:
        mock_sfs = create_autospec(StatefulSet, instance=True)
        mock_sfs.apiVersion = "apps/v1"
        mock_sfs.kind = "StatefulSet"
        mock_sfs.metadata = MagicMock()
        mock_sfs.metadata.name = "my-app"
        mock_sfs.metadata.uid = "12345"
        return mock_sfs

    @pytest.fixture
    def sample_secret(self) -> K8sSecret:
        return K8sSecret("my-secret", {"key": "val"})

    def test_client_property(self, manager: KubernetesResourceManager) -> None:
        with patch("k8s.Client") as mock_client_class:
            client = manager.client
            assert client is not None
            mock_client_class.assert_called_once_with(
                namespace="my-namespace", field_manager="my-app"
            )

    def test_get_owner_reference_success(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
    ) -> None:
        mock_client.get.return_value = mock_statefulset

        owner_ref = configured_manager._get_owner_reference()
        assert owner_ref.apiVersion == "apps/v1"
        assert owner_ref.kind == "StatefulSet"
        assert owner_ref.name == "my-app"
        assert owner_ref.uid == "12345"
        assert owner_ref.controller is True
        assert owner_ref.blockOwnerDeletion is True
        mock_client.get.assert_called_once_with(
            StatefulSet, name="my-app", namespace="my-namespace"
        )

    def test_get_owner_reference_failure(
        self, configured_manager: KubernetesResourceManager, mock_client: MagicMock
    ) -> None:
        mock_client.get.side_effect = ApiError(
            status=Status(code=http.HTTPStatus.INTERNAL_SERVER_ERROR.value)
        )

        with pytest.raises(
            KubernetesClientError, match="Failed to get StatefulSet my-app"
        ) as exc_info:
            configured_manager._get_owner_reference()

        assert isinstance(exc_info.value.__cause__, ApiError)

    def test_get_image_pull_secrets_success(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
    ) -> None:
        mock_statefulset.spec = MagicMock()
        mock_statefulset.spec.template.spec.imagePullSecrets = [
            LocalObjectReference(name="my-pull-secret")
        ]
        mock_client.get.return_value = mock_statefulset

        secrets = configured_manager.get_image_pull_secrets()
        assert secrets == [LocalObjectReference(name="my-pull-secret")]
        mock_client.get.assert_called_once_with(
            StatefulSet, name="my-app", namespace="my-namespace"
        )

    def test_get_image_pull_secrets_when_none(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
    ) -> None:
        mock_statefulset.spec = MagicMock()
        mock_statefulset.spec.template.spec.imagePullSecrets = None
        mock_client.get.return_value = mock_statefulset

        assert configured_manager.get_image_pull_secrets() == []

    def test_get_image_pull_secrets_when_spec_missing(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
    ) -> None:
        mock_statefulset.spec = None
        mock_client.get.return_value = mock_statefulset

        assert configured_manager.get_image_pull_secrets() == []

    def test_get_image_pull_secrets_failure(
        self, configured_manager: KubernetesResourceManager, mock_client: MagicMock
    ) -> None:
        mock_client.get.side_effect = ApiError(
            status=Status(code=http.HTTPStatus.INTERNAL_SERVER_ERROR.value)
        )

        with pytest.raises(
            KubernetesClientError, match="Failed to get StatefulSet my-app"
        ) as exc_info:
            configured_manager.get_image_pull_secrets()

        assert isinstance(exc_info.value.__cause__, ApiError)

    def test_apply_success_single_resource(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        mock_client.get.return_value = mock_statefulset

        configured_manager.apply(sample_secret, with_owner_ref=True)

        mock_client.apply.assert_called_once()
        args, _ = mock_client.apply.call_args
        applied_resource = args[0]
        assert applied_resource.metadata.name == "my-secret"
        assert applied_resource.metadata.ownerReferences[0].uid == "12345"

    def test_apply_success_group_resource(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
    ) -> None:
        mock_client.get.return_value = mock_statefulset
        group = SyncSecretsGroup("sso-conn", "lp-conn")

        configured_manager.apply(group, with_owner_ref=True)

        assert mock_client.apply.call_count == 2
        for call in mock_client.apply.call_args_list:
            args, _ = call
            applied_resource = args[0]
            assert applied_resource.metadata.ownerReferences[0].uid == "12345"

    def test_apply_without_owner_ref(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        configured_manager.apply(sample_secret, with_owner_ref=False)

        mock_client.get.assert_not_called()
        mock_client.apply.assert_called_once()
        args, _ = mock_client.apply.call_args
        applied_resource = args[0]
        assert applied_resource.metadata.ownerReferences is None

    def test_apply_failure(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        mock_client.get.return_value = mock_statefulset
        mock_client.apply.side_effect = ApiError(
            status=Status(code=http.HTTPStatus.BAD_REQUEST.value)
        )

        with pytest.raises(
            KubernetesClientError, match="Failed to apply Secret my-secret"
        ) as exc_info:
            configured_manager.apply(sample_secret, with_owner_ref=True)

        assert isinstance(exc_info.value.__cause__, ApiError)

    def test_update_resource_exists(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        mock_client.get.side_effect = [
            mock_statefulset,
            MagicMock(),
        ]

        configured_manager.update(sample_secret, with_owner_ref=True)

        mock_client.get.assert_any_call(Secret, name="my-secret", namespace="my-namespace")
        mock_client.apply.assert_called_once()

    def test_update_resource_does_not_exist(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        mock_client.get.side_effect = [
            mock_statefulset,
            ApiError(status=Status(code=http.HTTPStatus.NOT_FOUND.value)),
        ]

        configured_manager.update(sample_secret, with_owner_ref=True)

        mock_client.apply.assert_not_called()

    def test_update_multiple_resources_in_group(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
    ) -> None:
        mock_client.get.side_effect = [
            mock_statefulset,
            MagicMock(),
            ApiError(status=Status(code=http.HTTPStatus.NOT_FOUND.value)),
        ]

        group = SyncSecretsGroup("sso-conn", "lp-conn")
        configured_manager.update(group, with_owner_ref=True)

        assert mock_client.get.call_count == 3
        mock_client.apply.assert_called_once()

    def test_update_get_raises_other_api_error(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        mock_client.get.side_effect = [
            mock_statefulset,
            ApiError(status=Status(code=http.HTTPStatus.FORBIDDEN.value)),
        ]

        with pytest.raises(
            KubernetesClientError, match="Failed to get existing Secret my-secret"
        ) as exc_info:
            configured_manager.update(sample_secret, with_owner_ref=True)

        assert isinstance(exc_info.value.__cause__, ApiError)

    def test_update_apply_raises_api_error(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        mock_statefulset: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        mock_client.get.side_effect = [mock_statefulset, MagicMock()]
        mock_client.apply.side_effect = ApiError(
            status=Status(code=http.HTTPStatus.BAD_REQUEST.value)
        )

        with pytest.raises(
            KubernetesClientError, match="Failed to update existing Secret my-secret"
        ) as exc_info:
            configured_manager.update(sample_secret, with_owner_ref=True)

        assert isinstance(exc_info.value.__cause__, ApiError)

    def test_delete_success(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        configured_manager.delete([sample_secret.locator])

        mock_client.delete.assert_called_once_with(
            Secret, name="my-secret", namespace="my-namespace"
        )

    def test_delete_multiple_locators_and_continue_on_404(
        self, configured_manager: KubernetesResourceManager, mock_client: MagicMock
    ) -> None:
        locators = [
            K8sSecret("secret-1", {"k": "v"}).locator,
            K8sSecret("secret-2", {"k": "v"}).locator,
            K8sSecret("secret-3", {"k": "v"}).locator,
        ]

        mock_client.delete.side_effect = [
            None,
            ApiError(status=Status(code=http.HTTPStatus.NOT_FOUND.value)),
            None,
        ]

        configured_manager.delete(locators)

        assert mock_client.delete.call_count == 3

    def test_delete_not_found(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        mock_client.delete.side_effect = ApiError(
            status=Status(code=http.HTTPStatus.NOT_FOUND.value)
        )

        configured_manager.delete([sample_secret.locator])

        mock_client.delete.assert_called_once_with(
            Secret, name="my-secret", namespace="my-namespace"
        )

    def test_delete_other_api_error(
        self,
        configured_manager: KubernetesResourceManager,
        mock_client: MagicMock,
        sample_secret: K8sSecret,
    ) -> None:
        mock_client.delete.side_effect = ApiError(status=Status(code=403))

        with pytest.raises(
            KubernetesClientError, match="Failed to delete Secret my-secret"
        ) as exc_info:
            configured_manager.delete([sample_secret.locator])

        assert isinstance(exc_info.value.__cause__, ApiError)
