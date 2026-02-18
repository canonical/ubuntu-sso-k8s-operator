# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging

from ops import Container
from ops.pebble import Error, ExecError

from constants import WORKLOAD_SERVICE
from exceptions import MigrationError

logger = logging.getLogger(__name__)


class CommandLine:
    def __init__(self, container: Container):
        self.container = container

    def get_application_version(self) -> str | None:
        """Get the Ubuntu SSO application version."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "appversion",
        ]

        try:
            stdout = self._run_cmd(cmd, service_context=WORKLOAD_SERVICE)
        except Error as err:
            logger.error("Failed to fetch the application version: %s", err)
            return None

        return stdout.strip()

    def migrate(self, timeout: float = 120) -> None:
        """Apply the database migration."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "migrate",
            "--no-input",
        ]

        try:
            self._run_cmd(cmd, service_context=WORKLOAD_SERVICE, timeout=timeout)
        except Error as err:
            logger.error("Failed to migrate the database: %s", err)
            raise MigrationError from err

    def _run_cmd(
        self,
        cmd: list[str],
        timeout: float = 20,
        environment: dict | None = None,
        service_context: str | None = None,
    ) -> str:
        logger.debug("Running command: %s", cmd)
        process = self.container.exec(
            cmd,
            service_context=service_context,
            environment=environment,
            timeout=timeout,
        )

        try:
            stdout, _ = process.wait_output()
        except ExecError as err:
            logger.error("Exited with code: %d. Error: %s", err.exit_code, err.stderr)
            raise

        return stdout.decode() if isinstance(stdout, bytes) else stdout
