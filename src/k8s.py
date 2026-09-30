# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import http
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable

from lightkube import Client
from lightkube.core.exceptions import ApiError
from lightkube.core.resource import Resource
from lightkube.models.batch_v1 import CronJobSpec, JobSpec, JobTemplateSpec
from lightkube.models.core_v1 import (
    Container,
    EnvVar,
    EnvVarSource,
    KeyToPath,
    LocalObjectReference,
    PodSpec,
    PodTemplateSpec,
    SecretKeySelector,
    SecretVolumeSource,
    Volume,
    VolumeMount,
)
from lightkube.models.meta_v1 import ObjectMeta, OwnerReference
from lightkube.resources.apps_v1 import StatefulSet
from lightkube.resources.batch_v1 import CronJob
from lightkube.resources.core_v1 import Secret

from constants import DATABASE_CA_CERT_PATH
from exceptions import KubernetesClientError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class K8sResourceLocator:
    """Identifier for locating a Kubernetes resource."""

    resource_type: type[Resource]
    name: str


class K8sResource(ABC):
    """Abstract base class representing an individual Kubernetes resource."""

    def __init__(self, name: str):
        self.name = name

    @property
    @abstractmethod
    def resource_type(self) -> type[Resource]:
        """The lightkube resource class (e.g. Secret, CronJob)."""
        pass

    @property
    def locator(self) -> K8sResourceLocator:
        return K8sResourceLocator(resource_type=self.resource_type, name=self.name)

    @abstractmethod
    def build(self, namespace: str, owner_reference: OwnerReference | None = None) -> Resource:
        """Build the lightkube resource object."""
        pass


class K8sResourceGroup(ABC):
    """Abstract base class representing a logical group of Kubernetes resources."""

    @abstractmethod
    def build_resources(self) -> list[K8sResource]:
        """Returns the list of individual resources in this group."""
        pass

    @classmethod
    @abstractmethod
    def build_locators(cls) -> list[K8sResourceLocator]:
        """Returns a list of K8sResourceLocator representing Kubernetes resources."""
        pass


class K8sSecret(K8sResource):
    """Represents a Kubernetes Secret resource."""

    def __init__(self, name: str, data: dict[str, str]):
        super().__init__(name)
        self.data = data

    @property
    def resource_type(self) -> type[Secret]:
        return Secret

    def build(self, namespace: str, owner_reference: OwnerReference | None = None) -> Secret:
        owner_references = [owner_reference] if owner_reference else None
        return Secret(
            metadata=ObjectMeta(
                name=self.name,
                namespace=namespace,
                ownerReferences=owner_references,
            ),
            stringData=self.data,
        )


class SSODbCredsSecret(K8sSecret):
    """Kubernetes Secret for Ubuntu SSO Database Credentials."""

    NAME = "sso-db-creds"
    SSO_CONN_STR_KEY = "sso-conn-str"
    CA_CERT_KEY = "ca.pem"

    def __init__(self, sso_conn_str: str, ca_cert: str = ""):
        data = {self.SSO_CONN_STR_KEY: sso_conn_str}
        if ca_cert:
            data[self.CA_CERT_KEY] = ca_cert
        super().__init__(self.NAME, data)


class LPDbCredsSecret(K8sSecret):
    """Kubernetes Secret for Launchpad Database Credentials."""

    NAME = "lp-db-creds"
    LP_CONN_STR_KEY = "lp-conn-str"

    def __init__(self, lp_conn_str: str):
        super().__init__(self.NAME, {self.LP_CONN_STR_KEY: lp_conn_str})


class K8sCronJob(K8sResource):
    """Represents a Kubernetes CronJob resource."""

    def __init__(
        self,
        name: str,
        schedule: str,
        image: str,
        command: list[str],
        env: list[EnvVar],
        volumes: list[Volume] | None = None,
        volume_mounts: list[VolumeMount] | None = None,
        image_pull_secrets: list[LocalObjectReference] | None = None,
    ):
        super().__init__(name)
        self.schedule = schedule
        self.image = image
        self.command = command
        self.env = env
        self.volumes = volumes or []
        self.volume_mounts = volume_mounts or []
        self.image_pull_secrets = image_pull_secrets or []

    @property
    def resource_type(self) -> type[CronJob]:
        return CronJob

    def build(self, namespace: str, owner_reference: OwnerReference | None = None) -> CronJob:
        container = Container(
            name="sync",
            image=self.image,
            imagePullPolicy="IfNotPresent",
            command=self.command,
            env=self.env,
            volumeMounts=self.volume_mounts if self.volume_mounts else None,
        )

        pod_spec = PodSpec(
            restartPolicy="Never",
            containers=[container],
            volumes=self.volumes if self.volumes else None,
            imagePullSecrets=self.image_pull_secrets if self.image_pull_secrets else None,
        )

        pod_template_spec = PodTemplateSpec(
            spec=pod_spec,
        )

        job_spec = JobSpec(
            backoffLimit=0,
            template=pod_template_spec,
        )

        job_template_spec = JobTemplateSpec(
            spec=job_spec,
        )

        cron_spec = CronJobSpec(
            schedule=self.schedule,
            concurrencyPolicy="Forbid",
            successfulJobsHistoryLimit=3,
            failedJobsHistoryLimit=3,
            jobTemplate=job_template_spec,
        )

        owner_references = [owner_reference] if owner_reference else None
        return CronJob(
            metadata=ObjectMeta(
                name=self.name,
                namespace=namespace,
                ownerReferences=owner_references,
            ),
            spec=cron_spec,
        )


class LaunchpadSSOSyncCronJob(K8sCronJob):
    """Kubernetes CronJob for Launchpad to SSO Synchronization."""

    NAME = "launchpad-sso-sync"

    def __init__(
        self,
        schedule: str,
        mode: str,
        image: str,
        log_level: str,
        sso_ca_cert: str = "",
        image_pull_secrets: list[LocalObjectReference] | None = None,
    ):
        command = [
            "/app/env/bin/sso-db-sync",
            "--mode",
            mode,
            "--log-level",
            log_level,
        ]
        env = [
            EnvVar(
                name="SSO_CONN_STR",
                valueFrom=EnvVarSource(
                    secretKeyRef=SecretKeySelector(
                        name=SSODbCredsSecret.NAME,
                        key=SSODbCredsSecret.SSO_CONN_STR_KEY,
                    )
                ),
            ),
            EnvVar(
                name="LP_CONN_STR",
                valueFrom=EnvVarSource(
                    secretKeyRef=SecretKeySelector(
                        name=LPDbCredsSecret.NAME,
                        key=LPDbCredsSecret.LP_CONN_STR_KEY,
                    )
                ),
            ),
        ]
        volumes: list[Volume] = []
        volume_mounts: list[VolumeMount] = []
        if sso_ca_cert:
            volumes.append(
                Volume(
                    name="sso-db-ca",
                    secret=SecretVolumeSource(
                        secretName=SSODbCredsSecret.NAME,
                        items=[KeyToPath(key=SSODbCredsSecret.CA_CERT_KEY, path="ca.pem")],
                    ),
                )
            )
            volume_mounts.append(
                VolumeMount(
                    name="sso-db-ca",
                    mountPath=str(DATABASE_CA_CERT_PATH.parent),
                    readOnly=True,
                )
            )

        super().__init__(
            self.NAME,
            schedule,
            image,
            command,
            env,
            volumes=volumes,
            volume_mounts=volume_mounts,
            image_pull_secrets=image_pull_secrets,
        )


class SyncSecretsGroup(K8sResourceGroup):
    """Logical grouping of all DB credential Secrets needed for the sync feature."""

    def __init__(self, sso_conn_str: str, lp_conn_str: str, sso_ca_cert: str = ""):
        self.sso_secret = SSODbCredsSecret(sso_conn_str, sso_ca_cert)
        self.lp_secret = LPDbCredsSecret(lp_conn_str)

    def build_resources(self) -> list[K8sResource]:
        return [self.sso_secret, self.lp_secret]

    @classmethod
    def build_locators(cls) -> list[K8sResourceLocator]:
        return [
            K8sResourceLocator(Secret, SSODbCredsSecret.NAME),
            K8sResourceLocator(Secret, LPDbCredsSecret.NAME),
        ]


class SyncResourceGroup(K8sResourceGroup):
    """Logical grouping of the synchronization CronJob and its composed DB credential Secrets."""

    def __init__(
        self,
        sso_conn_str: str,
        lp_conn_str: str,
        schedule: str,
        mode: str,
        image: str,
        log_level: str,
        sso_ca_cert: str = "",
        image_pull_secrets: list[LocalObjectReference] | None = None,
    ):
        self.secrets = SyncSecretsGroup(sso_conn_str, lp_conn_str, sso_ca_cert)
        self.cronjob = LaunchpadSSOSyncCronJob(
            schedule=schedule,
            mode=mode,
            image=image,
            log_level=log_level,
            sso_ca_cert=sso_ca_cert,
            image_pull_secrets=image_pull_secrets,
        )

    def build_resources(self) -> list[K8sResource]:
        return self.secrets.build_resources() + [self.cronjob]

    @classmethod
    def build_locators(cls) -> list[K8sResourceLocator]:
        return [
            K8sResourceLocator(Secret, SSODbCredsSecret.NAME),
            K8sResourceLocator(Secret, LPDbCredsSecret.NAME),
            K8sResourceLocator(CronJob, LaunchpadSSOSyncCronJob.NAME),
        ]


class KubernetesResourceManager:
    """Manages creation, update, and deletion of individual or grouped Kubernetes resources."""

    def __init__(self, namespace: str, app_name: str):
        self.namespace = namespace
        self.app_name = app_name
        self._client: Client | None = None

    @property
    def client(self) -> Client:
        if self._client is None:
            try:
                self._client = Client(namespace=self.namespace, field_manager=self.app_name)
            except Exception as e:
                logger.error("Failed to create lightkube Client: %s", e)
                raise KubernetesClientError("Failed to create lightkube Client") from e

        return self._client

    def _get_statefulset(self) -> StatefulSet:
        """Get the Juju Application's StatefulSet."""
        try:
            return self.client.get(StatefulSet, name=self.app_name, namespace=self.namespace)
        except ApiError as e:
            logger.error("Failed to get StatefulSet %s: %s", self.app_name, e)
            raise KubernetesClientError(f"Failed to get StatefulSet {self.app_name}") from e

    def _get_owner_reference(self) -> OwnerReference:
        """Get the OwnerReference pointing to the Juju Application's StatefulSet."""
        statefulset = self._get_statefulset()
        return OwnerReference(
            apiVersion="apps/v1",
            kind="StatefulSet",
            name=statefulset.metadata.name,
            uid=statefulset.metadata.uid,
            controller=True,
            blockOwnerDeletion=True,
        )

    def get_image_pull_secrets(self) -> list[LocalObjectReference]:
        """Get imagePullSecrets from the Juju Application's StatefulSet."""
        statefulset = self._get_statefulset()
        if (
            statefulset.spec
            and statefulset.spec.template
            and statefulset.spec.template.spec
            and statefulset.spec.template.spec.imagePullSecrets
        ):
            return list(statefulset.spec.template.spec.imagePullSecrets)
        return []

    def apply(self, target: K8sResource | K8sResourceGroup, with_owner_ref: bool = True) -> None:
        """Apply (create/update) a single resource or a group of resources."""
        owner_ref = self._get_owner_reference() if with_owner_ref else None

        resources = target.build_resources() if isinstance(target, K8sResourceGroup) else [target]
        for resource in resources:
            built_resource = resource.build(self.namespace, owner_ref)
            try:
                self.client.apply(built_resource)
            except ApiError as e:
                logger.error(
                    "Failed to apply %s '%s': %s",
                    resource.resource_type.__name__,
                    resource.name,
                    e,
                )
                raise KubernetesClientError(
                    f"Failed to apply {resource.resource_type.__name__} {resource.name}"
                ) from e
            logger.info(
                "Successfully applied %s '%s'", resource.resource_type.__name__, resource.name
            )

    def update(self, target: K8sResource | K8sResourceGroup, with_owner_ref: bool = True) -> None:
        """Update the resource(s) in the cluster only if they already exist.

        If a resource does not exist, the update is skipped to prevent orphaned resources.
        """
        owner_ref = self._get_owner_reference() if with_owner_ref else None

        resources = target.build_resources() if isinstance(target, K8sResourceGroup) else [target]
        for resource in resources:
            try:
                self.client.get(
                    resource.resource_type, name=resource.name, namespace=self.namespace
                )
            except ApiError as e:
                if e.status.code == http.HTTPStatus.NOT_FOUND:
                    logger.debug(
                        "Resource %s '%s' does not exist, skipping update.",
                        resource.resource_type.__name__,
                        resource.name,
                    )
                    continue

                logger.error(
                    "Failed to get existing %s '%s': %s",
                    resource.resource_type.__name__,
                    resource.name,
                    e,
                )
                raise KubernetesClientError(
                    f"Failed to get existing {resource.resource_type.__name__} {resource.name}"
                ) from e

            built_resource = resource.build(self.namespace, owner_ref)
            try:
                self.client.apply(built_resource)
            except ApiError as e:
                logger.error(
                    "Failed to update existing %s '%s': %s",
                    resource.resource_type.__name__,
                    resource.name,
                    e,
                )
                raise KubernetesClientError(
                    f"Failed to update existing {resource.resource_type.__name__} {resource.name}"
                ) from e

            logger.info(
                "Successfully updated existing %s '%s'",
                resource.resource_type.__name__,
                resource.name,
            )

    def delete(self, locators: Iterable[K8sResourceLocator]) -> None:
        """Delete a single resource or a group of resources."""
        for locator in locators:
            try:
                self.client.delete(
                    locator.resource_type, name=locator.name, namespace=self.namespace
                )
            except ApiError as e:
                if e.status.code == http.HTTPStatus.NOT_FOUND:
                    logger.debug(
                        "Resource %s '%s' not found, skipping deletion.",
                        locator.resource_type.__name__,
                        locator.name,
                    )
                    continue

                logger.error(
                    "Failed to delete %s '%s': %s",
                    locator.resource_type.__name__,
                    locator.name,
                    e,
                )
                raise KubernetesClientError(
                    f"Failed to delete {locator.resource_type.__name__} {locator.name}"
                ) from e

            logger.info(
                "Successfully deleted %s '%s'", locator.resource_type.__name__, locator.name
            )
