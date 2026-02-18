# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging
from collections import ChainMap

from ops import Container, ModelError, Unit
from ops.pebble import Layer, LayerDict

from cli import CommandLine
from configs import ContainerFile
from constants import (
    PEBBLE_CHECK_NAME,
    UBUNTU_SSO_SERVER_HTTP_PORT,
    WORKLOAD_CONTAINER,
    WORKLOAD_SERVICE,
)
from env_vars import DEFAULT_CONTAINER_ENV, EnvVarConvertible
from exceptions import PebbleServiceError

logger = logging.getLogger(__name__)

PEBBLE_LAYER_DICT = {
    "summary": "pebble layer",
    "description": "pebble layer for ubuntu sso",
    "services": {
        WORKLOAD_SERVICE: {
            "override": "replace",
            "summary": "ubuntu-sso service",
            "command": (
                "/app/env/bin/talisker.gunicorn django_project.wsgi:application "
                "--workers=2 "
                f"--bind=0.0.0.0:{UBUNTU_SSO_SERVER_HTTP_PORT} "
                "--access-logfile=- "
                "--error-logfile=-"
            ),
            "startup": "disabled",
        }
    },
    "checks": {
        PEBBLE_CHECK_NAME: {
            "override": "replace",
            "period": "1m",
            "level": "alive",
            "http": {
                "url": f"http://127.0.0.1:{UBUNTU_SSO_SERVER_HTTP_PORT}/_status/ping",
            },
        }
    },
}


class WorkloadService:
    """Workload service abstraction running in a Juju unit."""

    def __init__(self, unit: Unit) -> None:
        self._version = ""

        self._unit: Unit = unit
        self._container: Container = unit.get_container(WORKLOAD_CONTAINER)
        self._cli = CommandLine(self._container)

    @property
    def version(self) -> str:
        if self._version:
            return self._version

        self._version = self._cli.get_application_version() or ""
        return self._version

    @version.setter
    def version(self, version: str) -> None:
        if not version:
            return

        try:
            self._unit.set_workload_version(version)
        except Exception as e:
            logger.error("Failed to set workload version: %s", e)
            return

        self._version = version

    @property
    def is_running(self) -> bool:
        try:
            workload_service = self._container.get_service(WORKLOAD_SERVICE)
        except ModelError:
            return False

        return workload_service.is_running()

    @property
    def is_down(self) -> bool:
        try:
            self._container.get_service(WORKLOAD_SERVICE)
        except ModelError:
            return False

        if not (check := self._container.get_checks().get(PEBBLE_CHECK_NAME)):
            return False

        return check.failures > 0

    def open_ports(self) -> None:
        self._unit.open_port(protocol="tcp", port=UBUNTU_SSO_SERVER_HTTP_PORT)


class PebbleService:
    """Pebble service abstraction running in a Juju unit."""

    def __init__(self, unit: Unit) -> None:
        self._unit = unit
        self._container = unit.get_container(WORKLOAD_CONTAINER)
        self._layer_dict: LayerDict = PEBBLE_LAYER_DICT

    def plan(self, layer: Layer, *container_files: ContainerFile) -> None:
        self._container.add_layer(WORKLOAD_SERVICE, layer, combine=True)

        restart_needed = False
        for container_file in container_files:
            current = container_file.from_workload_container(self._container)

            if container_file != current:
                self._container.push(
                    container_file.file_path, container_file.content, make_dirs=True
                )
                restart_needed = True

        try:
            if restart_needed:
                self._container.restart(WORKLOAD_SERVICE)
            else:
                self._container.replan()
        except Exception as e:
            raise PebbleServiceError(f"Pebble failed to restart the workload service. Error: {e}")

    def render_pebble_layer(self, *env_var_sources: EnvVarConvertible) -> Layer:
        updated_env_vars = ChainMap(*(source.to_env_vars() for source in env_var_sources))  # type: ignore
        env_vars = {
            **DEFAULT_CONTAINER_ENV,
            **updated_env_vars,
        }
        self._layer_dict["services"][WORKLOAD_SERVICE]["environment"] = env_vars

        return Layer(self._layer_dict)
