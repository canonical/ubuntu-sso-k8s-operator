#!/usr/bin/env python3
# Copyright 2025 Canonical Ltd.
# See LICENSE file for licensing details.

"""A Juju charm for Ubuntu SSO."""

import logging
from typing import Any
from ops import (
    ActionEvent,
    ConfigChangedEvent,
    HookEvent,
    LeaderElectedEvent,
    PebbleReadyEvent,
    RelationBrokenEvent,
    StartEvent,
    UpdateStatusEvent,
)
from ops.charm import CharmBase, RelationChangedEvent, RelationJoinedEvent
from ops.main import main

from ops.model import ActiveStatus, BlockedStatus, WaitingStatus
from ops.pebble import Error, Layer
from services import PebbleService, WorkloadService
from utils import container_connectivity
from exceptions import PebbleServiceError

from constants import (
    DATABASE_NAME,
    WORKLOAD_CONTAINER,
)


class UbuntuSSOCharm(CharmBase):
    def __init__(self, *args: Any) -> None:
        super().__init__(*args)

        self._container = self.unit.get_container(WORKLOAD_CONTAINER)
        self._workload_service = WorkloadService(self.unit)
        self._pebble_service = PebbleService(self.unit)

        # Lifecycle event handlers
        self.framework.observe(self.on.ubuntu_sso_pebble_ready, self._on_ubuntu_sso_pebble_ready)
        self.framework.observe(self.on.leader_elected, self._on_leader_elected)
        self.framework.observe(self.on.config_changed, self._on_config_changed)
        self.framework.observe(self.on.update_status, self._on_update_status)
        self.framework.observe(self.on.start, self._on_start)
        self.framework.observe(self.on.peer_relation_changed, self._on_peer_relation_changed)

    @property
    def _pebble_layer(self) -> Layer:

        return self._pebble_service.render_pebble_layer(
            self.charm_config,

        )

    def _on_ubuntu_sso_pebble_ready(self, event: PebbleReadyEvent) -> None:
        if not container_connectivity(self):
            self.unit.status = WaitingStatus("Container is not connected yet")
            event.defer()
            return

        self._workload_service.open_ports()

        service_version = self._workload_service.version
        self._workload_service.version = service_version

        self._holistic_handler(event)

    def _on_leader_elected(self, event: LeaderElectedEvent) -> None:
        self._holistic_handler(event)

    def _on_config_changed(self, event: ConfigChangedEvent) -> None:
        self._holistic_handler(event)

    def _on_update_status(self, event: UpdateStatusEvent) -> None:
        self._holistic_handler(event)

    def _on_start(self, event: StartEvent) -> None:
        self._holistic_handler(event)

    def _on_peer_relation_changed(self, event: RelationChangedEvent) -> None:
        self._holistic_handler(event)

    def _holistic_handler(self, event: HookEvent) -> None:
        if not container_connectivity(self):
            self.unit.status = WaitingStatus("Container is not connected yet")
            event.defer()
            return

        # if not self.model.relations[DATABASE_INTEGRATION_NAME]:
        #     self.unit.status = BlockedStatus(f"Missing integration {DATABASE_INTEGRATION_NAME}")
        #     return

        # if not self.database_requirer.is_resource_created():
        #     self.unit.status = WaitingStatus("Waiting for database creation")
        #     return

        # if self.migration_needed:
        #     self.unit.status = BlockedStatus(
        #         "Waiting for migration to run, try running the `schema-upgrade` action"
        #     )
        #     return

        # try:
        #     self._certs_integration.update_certificates()
        # except Error:
        #     self.unit.status = BlockedStatus(
        #         "Failed to update the TLS certificates, please check the logs"
        #     )
        #     return

        try:
            self._pebble_service.plan(self._pebble_layer)
        except PebbleServiceError:
            logger.error("Failed to start the service, please check the container logs")
            self.unit.status = BlockedStatus(
                f"Failed to restart the service, please check the {WORKLOAD_CONTAINER} logs"
            )
            return

        self.unit.status = ActiveStatus()


logger = logging.getLogger(__name__)

if __name__ == "__main__":
    main(UbuntuSSOCharm)
