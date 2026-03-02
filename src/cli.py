# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging

from ops import Container
from ops.pebble import Error, ExecError

from constants import WORKLOAD_SERVICE
from exceptions import CommandLineError, MigrationError, UnverifiedAccountFoundError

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
            stdout, _ = self._run_cmd(cmd, service_context=WORKLOAD_SERVICE)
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

    def clean_auth_tokens(self, older_than: int, dry_run: bool = False) -> str | None:
        """Clean authentication tokens older than the threshold (days)."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "clean_old_authtokens",
            "--older-than",
            str(older_than),
        ]

        if dry_run:
            cmd.append("--dry-run")

        try:
            stdout, _ = self._run_cmd(cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60)
        except Error as err:
            logger.error("Failed to clean the OIDC auth tokens: %s", err)
            raise CommandLineError from err

        return stdout if dry_run else None

    def clean_sessions(self, batch_size: int) -> None:
        """Clean Django sessions in batches."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "cleanup",
            "--sessions",
            "--limit",
            str(batch_size),
        ]

        try:
            self._run_cmd(cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60)
        except Error as err:
            logger.error("Failed to clean the Django sessions: %s", err)
            raise CommandLineError from err

    def clean_nonces(self, batch_size: int) -> None:
        """Clean OIDC nonces in batches."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "cleanup",
            "--nonces",
            "--limit",
            str(batch_size),
        ]

        try:
            self._run_cmd(cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60)
        except Error as err:
            logger.error("Failed to clean the OIDC nonces: %s", err)
            raise CommandLineError from err

    def clean_test_data(self, batch_size: int, date_created: str | None = None) -> None:
        """Clean test data created before the specified date."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "cleanup",
            "--testdata",
            "--limit",
            str(batch_size),
        ]

        if date_created:
            cmd.extend(["--date-created", date_created])

        try:
            self._run_cmd(cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60)
        except Error as err:
            logger.error("Failed to clean the test data: %s", err)
            raise CommandLineError from err

    def check_unverified_accounts(self) -> None:
        """Check for unverified accounts."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "check_unverified_accounts_consistency",
        ]

        try:
            _, stderr = self._run_cmd(cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60)
        except ExecError as err:
            if err.stderr and "found" in err.stderr:
                raise UnverifiedAccountFoundError(err.stderr) from err
            logger.error("Failed to check for unverified accounts: %s", err)
            raise CommandLineError from err
        except Error as err:
            logger.error("Failed to check for unverified accounts: %s", err)
            raise CommandLineError from err

    def suspend_unverified_accounts(self) -> None:
        """Suspend unverified accounts."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "suspend_unverified_accounts",
        ]

        try:
            self._run_cmd(cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60)
        except Error as err:
            logger.error("Failed to suspend unverified accounts: %s", err)
            raise CommandLineError from err

    def delete_suspended_accounts(self) -> None:
        """Delete suspended accounts."""
        cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "delete_suspended_accounts",
        ]

        try:
            self._run_cmd(cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60)
        except Error as err:
            logger.error("Failed to delete suspended accounts: %s", err)
            raise CommandLineError from err

    def _run_cmd(
        self,
        cmd: list[str],
        timeout: float = 20,
        environment: dict | None = None,
        service_context: str | None = None,
    ) -> tuple[str, str | None]:
        logger.debug("Running command: %s", cmd)
        process = self.container.exec(
            cmd,
            service_context=service_context,
            environment=environment,
            timeout=timeout,
        )

        try:
            stdout, stderr = process.wait_output()
        except ExecError as err:
            logger.error("Exited with code: %d. Error: %s", err.exit_code, err.stderr)
            raise

        return (
            stdout.decode() if isinstance(stdout, bytes) else stdout,
            stderr.decode() if isinstance(stderr, bytes) else stderr,
        )
