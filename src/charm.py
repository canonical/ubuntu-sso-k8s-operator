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

from utils import container_connectivity


class UbuntuSSOCharm(CharmBase):
    def __init__(self, *args: Any) -> None:
        super().__init__(*args)

        # Lifecycle event handlers
        self.framework.observe(self.on.ubuntu_sso_pebble_ready, self._on_ubuntu_sso_pebble_ready)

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

logger = logging.getLogger(__name__)

if __name__ == "__main__":
    main(UbuntuSSOCharm)