#!/usr/bin/env python3
# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""A Juju charm for Ubuntu SSO."""

import logging
from typing import Any, Iterable, TypeVar

from charmlibs.interfaces.istio_ingress_route import IstioIngressRouteRequirer
from charms.data_platform_libs.v0.data_interfaces import (
    DatabaseCreatedEvent,
    DatabaseEndpointsChangedEvent,
    DatabaseRequires,
)
from charms.loki_k8s.v1.loki_push_api import LogForwarder
from charms.observability_libs.v0.kubernetes_compute_resources_patch import (
    KubernetesComputeResourcesPatch,
)
from charms.traefik_k8s.v2.ingress import (
    IngressPerAppReadyEvent,
    IngressPerAppRequirer,
    IngressPerAppRevokedEvent,
)
from dpcharmlibs.interfaces import (
    RequirerCommonModel,
    ResourceRequirerEvent,
    ResourceRequirerEventHandler,
    ValkeyResponseModel,
)
from dpcharmlibs.interfaces.errors import (
    DataInterfacesError,
    SecretError,
    SecretsUnavailableError,
)
from ops import (
    CollectStatusEvent,
    ConfigChangedEvent,
    EventBase,
    LeaderElectedEvent,
    ModelError,
    PebbleReadyEvent,
    StartEvent,
    UpdateStatusEvent,
)
from ops.charm import (
    ActionEvent,
    CharmBase,
    RelationBrokenEvent,
    RelationChangedEvent,
    RelationEvent,
    RelationJoinedEvent,
    SecretChangedEvent,
)
from ops.main import main
from ops.model import ActiveStatus, BlockedStatus, WaitingStatus
from ops.pebble import Layer
from pydantic import ValidationError

from cli import CommandLine
from configs import (
    CacheCACert,
    CharmConfig,
    ConfigFile,
    ContainerFile,
    DatabaseCACert,
    DjangoSecretKey,
    GoogleSAMLCert,
    GoogleSAMLKey,
    JujuSecretResolver,
    KubernetesResources,
    LPDbConfig,
)
from constants import (
    CACHE_INTEGRATION_NAME,
    DATABASE_INTEGRATION_NAME,
    DATABASE_NAME,
    INTERNAL_INGRESS_INTEGRATION_NAME,
    INTERNAL_ROUTE_INTEGRATION_NAME,
    LOGGING_INTEGRATION_NAME,
    PEER_INTEGRATION_NAME,
    PUBLIC_INGRESS_INTEGRATION_NAME,
    PUBLIC_ROUTE_INTEGRATION_NAME,
    UBUNTU_SSO_SERVER_HTTP_PORT,
    WORKLOAD_CONTAINER,
)
from exceptions import (
    CommandLineError,
    KubernetesClientError,
    MigrationError,
    PebbleServiceError,
    UnverifiedAccountFoundError,
)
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
from k8s import KubernetesResourceManager, SyncResourceGroup, SyncSecretsGroup
from services import PebbleService, WorkloadService
from utils import (
    EVENT_DEFER_CONDITIONS,
    NOOP_CONDITIONS,
    cache_integration_exists,
    cache_resource_is_created,
    container_connectivity,
    database_integration_exists,
    database_resource_is_created,
    migration_is_ready,
    no_conflicting_internal_ingress,
    no_conflicting_public_ingress,
    peer_integration_exists,
    public_endpoint_integration_exists,
    secrets_is_ready,
    utcnow,
)

logger = logging.getLogger(__name__)

HookEventType = TypeVar("HookEventType", bound=EventBase)


class UbuntuSSOCharm(CharmBase):
    def __init__(self, *args: Any) -> None:
        super().__init__(*args)

        self.peer_data = PeerData(self.model)
        self.charm_config = CharmConfig(
            self.config, self.meta.config, JujuSecretResolver(self.model)
        )
        self.django_secret = DjangoSecretKey(self.model)

        self._container = self.unit.get_container(WORKLOAD_CONTAINER)
        self._workload_service = WorkloadService(self.unit)
        self._pebble_service = PebbleService(self.unit)
        self._cli = CommandLine(self._container)
        self._k8s_manager = KubernetesResourceManager(self.model.name, self.app.name)

        # Lifecycle event handlers
        self.framework.observe(self.on.leader_elected, self._on_leader_elected)
        self.framework.observe(self.on.config_changed, self._on_config_changed)
        self.framework.observe(self.on.start, self._on_start)
        self.framework.observe(self.on.ubuntu_sso_pebble_ready, self._on_ubuntu_sso_pebble_ready)
        self.framework.observe(self.on.update_status, self._on_update_status)
        self.framework.observe(self.on.peer_relation_changed, self._on_peer_relation_changed)
        self.framework.observe(self.on.collect_unit_status, self._on_collect_status)

        # Secrets
        self.framework.observe(self.on.secret_changed, self._on_secret_changed)

        # Database integration
        self.database_requirer = DatabaseRequires(
            self,
            relation_name=DATABASE_INTEGRATION_NAME,
            database_name=DATABASE_NAME,
            extra_user_roles="SUPERUSER",
        )
        self.framework.observe(
            self.database_requirer.on.database_created,
            self._on_database_created,
        )
        self.framework.observe(
            self.database_requirer.on.endpoints_changed,
            self._on_database_changed,
        )
        self.framework.observe(
            self.on[DATABASE_INTEGRATION_NAME].relation_broken,
            self._on_database_relation_broken,
        )

        # Public ingress & Istio route integrations
        self.public_ingress_requirer = IngressPerAppRequirer(
            self,
            relation_name=PUBLIC_INGRESS_INTEGRATION_NAME,
            port=UBUNTU_SSO_SERVER_HTTP_PORT,
            strip_prefix=True,
        )
        self.public_ingress_integration = PublicIngressIntegration(self.public_ingress_requirer)
        self.framework.observe(
            self.public_ingress_requirer.on.ready,
            self._on_public_ingress_ready,
        )
        self.framework.observe(
            self.public_ingress_requirer.on.revoked,
            self._on_public_ingress_revoked,
        )

        self.public_route_requirer = IstioIngressRouteRequirer(
            self,
            relation_name=PUBLIC_ROUTE_INTEGRATION_NAME,
        )
        self.public_route_integration = PublicRouteIntegration(
            self.public_route_requirer, self.model, self.unit
        )
        self.framework.observe(
            self.on[PUBLIC_ROUTE_INTEGRATION_NAME].relation_joined,
            self._on_public_route_joined,
        )
        self.framework.observe(
            self.public_route_requirer.on.ready,
            self._on_public_route_ready,
        )
        self.public_endpoint_integration = PublicEndpointIntegration(
            self.public_ingress_integration, self.public_route_integration
        )

        # Internal ingress & Istio route integrations
        self.internal_ingress_requirer = IngressPerAppRequirer(
            self,
            relation_name=INTERNAL_INGRESS_INTEGRATION_NAME,
            port=UBUNTU_SSO_SERVER_HTTP_PORT,
            strip_prefix=True,
        )
        self.internal_ingress_integration = InternalIngressIntegration(
            self.internal_ingress_requirer
        )
        self.framework.observe(
            self.internal_ingress_requirer.on.ready,
            self._on_internal_ingress_ready,
        )
        self.framework.observe(
            self.internal_ingress_requirer.on.revoked,
            self._on_internal_ingress_revoked,
        )

        self.internal_route_requirer = IstioIngressRouteRequirer(
            self,
            relation_name=INTERNAL_ROUTE_INTEGRATION_NAME,
        )
        self.internal_route_integration = InternalRouteIntegration(
            self.internal_route_requirer, self.model, self.unit
        )
        self.framework.observe(
            self.on[INTERNAL_ROUTE_INTEGRATION_NAME].relation_joined,
            self._on_internal_route_joined,
        )
        self.framework.observe(
            self.internal_route_requirer.on.ready,
            self._on_internal_route_ready,
        )
        self.internal_endpoint_integration = InternalEndpointIntegration(
            self.internal_ingress_integration, self.internal_route_integration
        )

        # Cache integration
        # Ubuntu SSO uses the cache integration for sessions, rate limiting, and general caching
        # across the whole keyspace, so it requires wildcard resource access ("*").
        self.cache_requirer = ResourceRequirerEventHandler(
            self,
            relation_name=CACHE_INTEGRATION_NAME,
            requests=[RequirerCommonModel(resource="*")],
            response_model=ValkeyResponseModel,
        )
        self.framework.observe(
            self.cache_requirer.on.resource_created,
            self._on_cache_relation_updated,
        )
        self.framework.observe(
            self.cache_requirer.on.endpoints_changed,
            self._on_cache_relation_updated,
        )
        self.framework.observe(
            self.cache_requirer.on.read_only_endpoints_changed,
            self._on_cache_relation_updated,
        )
        self.framework.observe(
            self.cache_requirer.on.authentication_updated,
            self._on_cache_relation_updated,
        )
        self.framework.observe(
            self.cache_requirer.on.status_raised,
            self._on_cache_relation_updated,
        )
        self.framework.observe(
            self.cache_requirer.on.status_resolved,
            self._on_cache_relation_updated,
        )
        self.framework.observe(
            self.on[CACHE_INTEGRATION_NAME].relation_broken,
            self._on_cache_relation_broken,
        )

        # Logging integration
        self._log_forwarder = LogForwarder(self, relation_name=LOGGING_INTEGRATION_NAME)

        # Kubernetes resources management
        self._resource_patch = KubernetesComputeResourcesPatch(
            self,
            WORKLOAD_CONTAINER,
            resource_reqs_func=KubernetesResources(self.config),
        )

        # Actions
        self.framework.observe(self.on.run_migration_action, self._on_run_migration_action)
        self.framework.observe(self.on.get_secret_key_action, self._on_get_secret_key_action)
        self.framework.observe(self.on.create_sync_action, self._on_create_sync_action)
        self.framework.observe(self.on.remove_sync_action, self._on_remove_sync_action)
        self.framework.observe(self.on.clean_auth_tokens_action, self._on_clean_auth_tokens_action)
        self.framework.observe(self.on.clean_sessions_action, self._on_clean_sessions_action)
        self.framework.observe(self.on.clean_nonces_action, self._on_clean_nonces_action)
        self.framework.observe(self.on.clean_testdata_action, self._on_clean_testdata_action)
        self.framework.observe(
            self.on.check_unverified_accounts_action, self._on_check_unverified_accounts_action
        )
        self.framework.observe(
            self.on.suspend_unverified_accounts_action, self._on_suspend_unverified_accounts_action
        )
        self.framework.observe(
            self.on.delete_suspended_accounts_action, self._on_delete_suspended_accounts_action
        )

    @property
    def migration_needed(self) -> bool:
        if not peer_integration_exists(self):
            return False

        if not container_connectivity(self):
            return False

        if not database_resource_is_created(self):
            return False

        database_config = DatabaseConfig.load(self.database_requirer)
        if not database_config.migration_version:
            return False

        return self.peer_data[database_config.migration_version] != self._workload_service.version

    @property
    def _pebble_layer(self) -> Layer:
        return self._pebble_service.render_pebble_layer(
            self.public_endpoint_integration,
            self.charm_config,
        )

    @property
    def config_files(self) -> Iterable[ContainerFile]:
        database_config = DatabaseConfig.load(self.database_requirer)
        cache_config = CacheConfig.load(self.cache_requirer)
        return [
            ConfigFile.from_sources(
                self.charm_config,
                database_config,
                self.django_secret,
                self.public_endpoint_integration,
                self.internal_endpoint_integration,
                cache_config,
            ),
            DatabaseCACert.from_sources(database_config),
            CacheCACert.from_sources(cache_config),
            GoogleSAMLCert.from_sources(self.charm_config),
            GoogleSAMLKey.from_sources(self.charm_config),
        ]

    def _on_leader_elected(self, event: LeaderElectedEvent) -> None:
        self._holistic_handler(event)

    def _on_config_changed(self, event: ConfigChangedEvent) -> None:
        self._holistic_handler(event)

    def _on_start(self, event: StartEvent) -> None:
        self._holistic_handler(event)

    def _on_ubuntu_sso_pebble_ready(self, event: PebbleReadyEvent) -> None:
        if not container_connectivity(self):
            event.defer()
            return

        self._workload_service.open_ports()

        service_version = self._workload_service.version
        self._workload_service.version = service_version

        self._holistic_handler(event)

    def _on_update_status(self, event: UpdateStatusEvent) -> None:
        self._holistic_handler(event)

    def _on_peer_relation_changed(self, event: RelationChangedEvent) -> None:
        self._holistic_handler(event)

    def _on_secret_changed(self, event: SecretChangedEvent) -> None:
        self._holistic_handler(event)

    def _on_database_created(self, event: DatabaseCreatedEvent) -> None:
        self._holistic_handler(event)

    def _on_database_changed(self, event: DatabaseEndpointsChangedEvent) -> None:
        self._holistic_handler(event)

    def _on_database_relation_broken(self, event: RelationBrokenEvent) -> None:
        self._holistic_handler(event)

    def _on_public_ingress_ready(self, event: IngressPerAppReadyEvent) -> None:
        self._holistic_handler(event)

    def _on_public_ingress_revoked(self, event: IngressPerAppRevokedEvent) -> None:
        self._holistic_handler(event)

    def _on_internal_ingress_ready(self, event: IngressPerAppReadyEvent) -> None:
        self._holistic_handler(event)

    def _on_internal_ingress_revoked(self, event: IngressPerAppRevokedEvent) -> None:
        self._holistic_handler(event)

    def _on_public_route_joined(self, event: RelationJoinedEvent) -> None:
        self._holistic_handler(event)

    def _on_public_route_ready(self, event: RelationEvent) -> None:
        self._holistic_handler(event)

    def _on_internal_route_joined(self, event: RelationJoinedEvent) -> None:
        self._holistic_handler(event)

    def _on_internal_route_ready(self, event: RelationEvent) -> None:
        self._holistic_handler(event)

    def _on_cache_relation_updated(self, event: ResourceRequirerEvent) -> None:
        self._holistic_handler(event)

    def _on_cache_relation_broken(self, event: RelationBrokenEvent) -> None:
        self._holistic_handler(event)

    def _on_collect_status(self, event: CollectStatusEvent) -> None:  # noqa: C901
        if not (can_connect := container_connectivity(self)):
            event.add_status(WaitingStatus("Container is not connected yet"))

        if not peer_integration_exists(self):
            event.add_status(WaitingStatus(f"Missing integration {PEER_INTEGRATION_NAME}"))

        for condition, name in (
            (database_integration_exists, DATABASE_INTEGRATION_NAME),
            (cache_integration_exists, CACHE_INTEGRATION_NAME),
            (
                public_endpoint_integration_exists,
                f"{PUBLIC_INGRESS_INTEGRATION_NAME} or {PUBLIC_ROUTE_INTEGRATION_NAME}",
            ),
        ):
            if not condition(self):
                event.add_status(BlockedStatus(f"Missing integration {name}"))

        if not no_conflicting_public_ingress(self):
            event.add_status(
                BlockedStatus(
                    f"Conflicting integrations: {PUBLIC_INGRESS_INTEGRATION_NAME} and "
                    f"{PUBLIC_ROUTE_INTEGRATION_NAME} are mutually exclusive"
                )
            )

        if not no_conflicting_internal_ingress(self):
            event.add_status(
                BlockedStatus(
                    f"Conflicting integrations: {INTERNAL_INGRESS_INTEGRATION_NAME} and "
                    f"{INTERNAL_ROUTE_INTEGRATION_NAME} are mutually exclusive"
                )
            )

        if not database_resource_is_created(self):
            event.add_status(WaitingStatus("Waiting for database creation"))

        if cache_integration_exists(self):
            if not cache_resource_is_created(self):
                event.add_status(WaitingStatus("Waiting for cache creation"))

            for rel in self.cache_requirer.relations:
                try:
                    statuses = self.cache_requirer.get_statuses(rel.id)
                except (
                    DataInterfacesError,
                    ValidationError,
                    SecretError,
                    SecretsUnavailableError,
                    ModelError,
                ) as err:
                    logger.debug("Failed to get cache status for relation %s: %s", rel.id, err)
                    continue
                for rel_status in statuses.values():
                    if rel_status.is_fatal:
                        event.add_status(BlockedStatus(f"Cache error: {rel_status.message}"))
                    elif rel_status.is_transitory:
                        event.add_status(WaitingStatus(f"Cache: {rel_status.message}"))

        if not secrets_is_ready(self):
            event.add_status(WaitingStatus("Waiting for secrets creation"))

        if not migration_is_ready(self):
            if self.unit.is_leader():
                event.add_status(WaitingStatus("Waiting for database migration"))
            else:
                event.add_status(WaitingStatus("Waiting for leader unit to run the migration"))

        if error := self.charm_config.error:
            event.add_status(BlockedStatus(f"Invalid configuration: {error}"))

        if can_connect and self._workload_service.is_down:
            event.add_status(
                BlockedStatus(
                    f"Failed to start the service, please check the {WORKLOAD_CONTAINER} container logs"
                )
            )

        event.add_status(self._resource_patch.get_status())

        event.add_status(ActiveStatus())

    def _holistic_handler(self, event: HookEventType) -> None:
        if not self.django_secret.is_ready:
            self.django_secret.create()

        if not all(condition(self) for condition in NOOP_CONDITIONS):
            return

        if not all(condition(self) for condition in EVENT_DEFER_CONDITIONS):
            event.defer()
            return

        if self.unit.is_leader():
            db_config = DatabaseConfig.load(self.database_requirer)
            sso_conn_str = db_config.connection_string

            lp_db_config = LPDbConfig.load(self.charm_config)
            lp_conn_str = lp_db_config.connection_string

            self._k8s_manager.update(
                SyncSecretsGroup(sso_conn_str, lp_conn_str, sso_ca_cert=db_config.tls_ca)
            )

        try:
            self._pebble_service.plan(self._pebble_layer, *self.config_files)
        except PebbleServiceError:
            logger.error("Failed to start the service, please check the container logs")
            return

        self.public_endpoint_integration.sync_routes()
        self.internal_endpoint_integration.sync_routes()

        if not self.migration_needed:
            return

        if not self.unit.is_leader():
            logger.info(
                "Unit does not have leadership. Wait for leader unit to run the migration."
            )
            return

        try:
            self._cli.migrate()
        except MigrationError:
            logger.error(
                "Auto migration job failed. Please use the run-migration Juju action to run the migration manually"
            )
            return

        migration_version = DatabaseConfig.load(self.database_requirer).migration_version
        self.peer_data[migration_version] = self._workload_service.version

    def _on_run_migration_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            event.fail("Only the leader unit can run the database migration")
            return

        if not container_connectivity(self):
            event.fail("Container is not connected yet")
            return

        if not peer_integration_exists(self):
            event.fail("Peer integration is not ready")
            return

        if not database_resource_is_created(self):
            event.fail("Database resource is not created yet")
            return

        if error := self.charm_config.error:
            event.fail(f"Invalid configuration: {error}")
            return

        try:
            self._pebble_service.plan(self._pebble_layer, *self.config_files)
        except PebbleServiceError as err:
            event.fail(f"Failed to sync configuration files: {err}")
            return

        event.log("Started migrating the database")

        timeout = float(event.params.get("timeout"))
        try:
            self._cli.migrate(timeout=timeout)
        except MigrationError as err:
            event.fail(f"Database migration failed: {err}")
            return
        else:
            event.log("Successfully migrated the database")

        migration_version = DatabaseConfig.load(self.database_requirer).migration_version
        self.peer_data[migration_version] = self._workload_service.version
        event.log("Successfully updated migration version")

    def _on_get_secret_key_action(self, event: ActionEvent) -> None:
        if not self.django_secret.is_ready:
            event.fail(
                "The Django secret key is not ready yet. Please check if the Juju secret has been created successfully."
            )
            return

        secret_key = self.django_secret[DjangoSecretKey.LABEL]
        event.log("Successfully fetched the Django secret key")
        event.set_results({"secret-key": secret_key})

    def _on_create_sync_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            event.fail("Only the leader unit can provision the sync CronJob")
            return

        if not database_integration_exists(self):
            event.fail("Missing database integration. Cannot provision sync.")
            return

        db_config = DatabaseConfig.load(self.database_requirer)
        if not (sso_conn_str := db_config.connection_string):
            event.fail("Database integration is not fully ready.")
            return

        lp_db_config = LPDbConfig.load(self.charm_config)
        if not (lp_conn_str := lp_db_config.connection_string):
            event.fail("Missing lp_sync_db_secret config or it does not contain 'lp-conn-str'.")
            return

        schedule = event.params.get("schedule")
        mode = event.params.get("mode")
        image = event.params.get("image")
        log_level = event.params.get("log-level")

        try:
            image_pull_secrets = self._k8s_manager.get_image_pull_secrets()
            group = SyncResourceGroup(
                sso_conn_str=sso_conn_str,
                lp_conn_str=lp_conn_str,
                schedule=schedule,
                image=image,
                mode=mode,
                log_level=log_level,
                sso_ca_cert=db_config.tls_ca,
                image_pull_secrets=image_pull_secrets,
            )
            self._k8s_manager.apply(group)
        except KubernetesClientError as e:
            logger.error("Failed to provision sync: %s", e)
            event.fail(f"Failed to provision sync: {e}")
            return

        event.set_results({"result": "success"})

    def _on_remove_sync_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            event.fail("Only the leader unit can remove the sync CronJob")
            return

        locators = SyncResourceGroup.build_locators()
        try:
            self._k8s_manager.delete(locators)
        except KubernetesClientError as e:
            logger.error("Failed to remove sync: %s", e)
            event.fail(f"Failed to remove sync: {e}")
            return

        event.set_results({"result": "success"})

    def _on_clean_auth_tokens_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            logger.error(
                "Failed to clean the authentication tokens: Only the leader unit can run this action"
            )
            event.fail()
            return

        if not container_connectivity(self):
            logger.error(
                "Failed to clean the authentication tokens: Container is not connected yet"
            )
            event.fail()
            return

        started_at = utcnow()
        older_than = event.params.get("older-than")
        dry_run = event.params.get("dry-run")

        logger.info(
            "Started cleaning the authentication tokens older than %s days (dry-run=%s)",
            older_than,
            dry_run,
        )

        try:
            result = self._cli.clean_auth_tokens(older_than=older_than, dry_run=dry_run)
        except CommandLineError:
            event.fail()
            return

        logger.info(
            "Successfully cleaned the authentication tokens older than %s days (dry-run=%s)",
            older_than,
            dry_run,
        )

        event.set_results({
            "action": "clean-auth-tokens",
            "status": "completed",
            "dry-run": dry_run,
            "message": result,
            "started-at": started_at,
            "completed-at": utcnow(),
        })

    def _on_clean_sessions_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            logger.error("Failed to clean the sessions: Only the leader unit can run this action")
            event.fail()
            return

        if not container_connectivity(self):
            logger.error("Failed to clean the sessions: Container is not connected yet")
            event.fail()
            return

        started_at = utcnow()
        batch_size = event.params.get("batch-size")

        logger.info("Started cleaning the sessions with batch size %s", batch_size)

        try:
            self._cli.clean_sessions(batch_size=batch_size)
        except CommandLineError:
            event.fail()
            return

        logger.info("Successfully cleaned the sessions with batch size %s", batch_size)

        event.set_results({
            "action": "clean-sessions",
            "status": "completed",
            "batch-size": batch_size,
            "started-at": started_at,
            "completed-at": utcnow(),
        })

    def _on_clean_nonces_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            logger.error("Failed to clean the nonces: Only the leader unit can run this action")
            event.fail()
            return

        if not container_connectivity(self):
            logger.error("Failed to clean the nonces: Container is not connected yet")
            event.fail()
            return

        started_at = utcnow()
        batch_size = event.params.get("batch-size")

        logger.info("Started cleaning the nonces with batch size %s", batch_size)

        try:
            self._cli.clean_nonces(batch_size=batch_size)
        except CommandLineError:
            event.fail()
            return

        logger.info("Successfully cleaned the nonces with batch size %s", batch_size)

        event.set_results({
            "action": "clean-nonces",
            "status": "completed",
            "batch-size": batch_size,
            "started-at": started_at,
            "completed-at": utcnow(),
        })

    def _on_clean_testdata_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            logger.error("Failed to clean the test data: Only the leader unit can run this action")
            event.fail()
            return

        if not container_connectivity(self):
            logger.error("Failed to clean the test data: Container is not connected yet")
            event.fail()
            return

        started_at = utcnow()
        batch_size = event.params.get("batch-size")
        date_created = event.params.get("date-created")

        logger.info(
            "Started cleaning the test data with batch size %s and older than %s",
            batch_size,
            date_created,
        )

        try:
            self._cli.clean_test_data(batch_size=batch_size, date_created=date_created)
        except CommandLineError:
            event.fail()
            return

        logger.info(
            "Successfully cleaned the test data with batch size %s and older than %s",
            batch_size,
            date_created,
        )

        event.set_results({
            "action": "clean-testdata",
            "status": "completed",
            "batch-size": batch_size,
            "date-created": date_created,
            "started-at": started_at,
            "completed-at": utcnow(),
        })

    def _on_check_unverified_accounts_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            logger.error(
                "Failed to check unverified accounts: Only the leader unit can run this action"
            )
            event.fail()
            return

        if not container_connectivity(self):
            logger.error("Failed to check unverified accounts: Container is not connected yet")
            event.fail()
            return

        started_at = utcnow()
        message = "No unverified accounts older than the threshold were found."

        logger.info("Started checking for unverified accounts")

        try:
            self._cli.check_unverified_accounts()
        except UnverifiedAccountFoundError as err:
            message = str(err)
        except CommandLineError:
            event.fail()
            return

        logger.info("Successfully checked for unverified accounts")

        event.set_results({
            "action": "check-unverified-accounts",
            "status": "completed",
            "message": message,
            "started-at": started_at,
            "completed-at": utcnow(),
        })

    def _on_suspend_unverified_accounts_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            logger.error(
                "Failed to suspend unverified accounts: Only the leader unit can run this action"
            )
            event.fail()
            return

        if not container_connectivity(self):
            logger.error("Failed to suspend unverified accounts: Container is not connected yet")
            event.fail()
            return

        started_at = utcnow()

        logger.info("Started suspending unverified accounts")

        try:
            self._cli.suspend_unverified_accounts()
        except CommandLineError:
            event.fail()
            return

        logger.info("Successfully suspended unverified accounts")

        event.set_results({
            "action": "suspend-unverified-accounts",
            "status": "completed",
            "started-at": started_at,
            "completed-at": utcnow(),
        })

    def _on_delete_suspended_accounts_action(self, event: ActionEvent) -> None:
        if not self.unit.is_leader():
            logger.error(
                "Failed to delete suspended accounts: Only the leader unit can run this action"
            )
            event.fail()
            return

        if not container_connectivity(self):
            logger.error("Failed to delete suspended accounts: Container is not connected yet")
            event.fail()
            return

        started_at = utcnow()

        logger.info("Started deleting suspended accounts")

        try:
            self._cli.delete_suspended_accounts()
        except CommandLineError:
            event.fail()
            return

        logger.info("Successfully deleted suspended accounts")

        event.set_results({
            "action": "delete-suspended-accounts",
            "status": "completed",
            "started-at": started_at,
            "completed-at": utcnow(),
        })


if __name__ == "__main__":
    main(UbuntuSSOCharm)
