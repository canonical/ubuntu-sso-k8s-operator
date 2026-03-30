# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from unittest.mock import MagicMock, patch

import pytest
from ops.pebble import Error, ExecError

from cli import CommandLine
from constants import WORKLOAD_SERVICE
from exceptions import CommandLineError, MigrationError, UnverifiedAccountFoundError


class TestCommandLine:
    @pytest.fixture
    def command_line(self, mocked_container: MagicMock) -> CommandLine:
        return CommandLine(mocked_container)

    def test_get_application_version(self, command_line: CommandLine) -> None:
        expected = "v1.0.0"
        cmd_output = "v1.0.0"
        with patch.object(
            command_line,
            "_run_cmd",
            return_value=(cmd_output, ""),
        ) as run_cmd:
            actual = command_line.get_application_version()
            assert actual == expected
            run_cmd.assert_called_with(
                ["/app/env/bin/python3", "/app/django_project/manage.py", "appversion"],
                service_context=WORKLOAD_SERVICE,
            )

    def test_get_application_version_failed(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            assert command_line.get_application_version() is None

    def test_migrate(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd") as run_cmd:
            command_line.migrate()

        expected_cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "migrate",
            "--no-input",
        ]
        run_cmd.assert_called_once_with(
            expected_cmd, service_context=WORKLOAD_SERVICE, timeout=120
        )

    def test_migrate_failed(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            with pytest.raises(MigrationError):
                command_line.migrate()

    def test_clean_auth_tokens_dry_run(self, command_line: CommandLine) -> None:
        with patch.object(
            command_line,
            "_run_cmd",
            return_value=("dry_run", ""),
        ) as run_cmd:
            res = command_line.clean_auth_tokens(older_than=1, dry_run=True)

        expected_cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "clean_old_authtokens",
            "--older-than",
            "1",
            "--dry-run",
        ]
        run_cmd.assert_called_once_with(
            expected_cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60
        )
        assert res == "dry_run"

    def test_clean_auth_tokens(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", return_value=("ignored", "")) as run_cmd:
            ret = command_line.clean_auth_tokens(older_than=1)

        expected_cmd = [
            "/app/env/bin/python3",
            "/app/django_project/manage.py",
            "clean_old_authtokens",
            "--older-than",
            "1",
        ]
        run_cmd.assert_called_once_with(
            expected_cmd, service_context=WORKLOAD_SERVICE, timeout=10 * 60
        )
        assert ret is None

    def test_clean_auth_tokens_failed(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            with pytest.raises(CommandLineError):
                command_line.clean_auth_tokens(older_than=1)

    def test_clean_sessions(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd") as run_cmd:
            command_line.clean_sessions(batch_size=100)

        run_cmd.assert_called_once_with(
            [
                "/app/env/bin/python3",
                "/app/django_project/manage.py",
                "cleanup",
                "--sessions",
                "--limit",
                "100",
            ],
            service_context=WORKLOAD_SERVICE,
            timeout=10 * 60,
        )

    def test_clean_sessions_failed(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            with pytest.raises(CommandLineError):
                command_line.clean_sessions(batch_size=100)

    def test_clean_nonces(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd") as run_cmd:
            command_line.clean_nonces(batch_size=100)

        run_cmd.assert_called_once_with(
            [
                "/app/env/bin/python3",
                "/app/django_project/manage.py",
                "cleanup",
                "--nonces",
                "--limit",
                "100",
            ],
            service_context=WORKLOAD_SERVICE,
            timeout=10 * 60,
        )

    def test_clean_nonces_failed(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            with pytest.raises(CommandLineError):
                command_line.clean_nonces(batch_size=100)

    def test_clean_test_data(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd") as run_cmd:
            command_line.clean_test_data(batch_size=50)

        run_cmd.assert_called_once_with(
            [
                "/app/env/bin/python3",
                "/app/django_project/manage.py",
                "cleanup",
                "--testdata",
                "--limit",
                "50",
            ],
            service_context=WORKLOAD_SERVICE,
            timeout=10 * 60,
        )

    def test_clean_test_data_with_date_created(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd") as run_cmd:
            command_line.clean_test_data(batch_size=50, date_created="2026-01-01")

        run_cmd.assert_called_once_with(
            [
                "/app/env/bin/python3",
                "/app/django_project/manage.py",
                "cleanup",
                "--testdata",
                "--limit",
                "50",
                "--date-created",
                "2026-01-01",
            ],
            service_context=WORKLOAD_SERVICE,
            timeout=10 * 60,
        )

    def test_clean_test_data_failed(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            with pytest.raises(CommandLineError):
                command_line.clean_test_data(batch_size=50)

    def test_check_unverified_accounts(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", return_value=("", "")) as run_cmd:
            command_line.check_unverified_accounts()

        run_cmd.assert_called_once_with(
            [
                "/app/env/bin/python3",
                "/app/django_project/manage.py",
                "check_unverified_accounts_consistency",
            ],
            service_context=WORKLOAD_SERVICE,
            timeout=10 * 60,
        )

    def test_check_unverified_accounts_found(self, command_line: CommandLine) -> None:
        with patch.object(
            command_line,
            "_run_cmd",
            side_effect=ExecError(["cmd"], 1, "", "accounts found"),
        ):
            with pytest.raises(UnverifiedAccountFoundError, match="accounts found"):
                command_line.check_unverified_accounts()

    def test_check_unverified_accounts_exec_error(self, command_line: CommandLine) -> None:
        with patch.object(
            command_line,
            "_run_cmd",
            side_effect=ExecError(["cmd"], 1, "", "unexpected"),
        ):
            with pytest.raises(CommandLineError):
                command_line.check_unverified_accounts()

    def test_check_unverified_accounts_error(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            with pytest.raises(CommandLineError):
                command_line.check_unverified_accounts()

    def test_suspend_unverified_accounts(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd") as run_cmd:
            command_line.suspend_unverified_accounts()

        run_cmd.assert_called_once_with(
            [
                "/app/env/bin/python3",
                "/app/django_project/manage.py",
                "suspend_unverified_accounts",
            ],
            service_context=WORKLOAD_SERVICE,
            timeout=10 * 60,
        )

    def test_suspend_unverified_accounts_failed(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            with pytest.raises(CommandLineError):
                command_line.suspend_unverified_accounts()

    def test_delete_suspended_accounts(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd") as run_cmd:
            command_line.delete_suspended_accounts()

        run_cmd.assert_called_once_with(
            [
                "/app/env/bin/python3",
                "/app/django_project/manage.py",
                "delete_suspended_accounts",
            ],
            service_context=WORKLOAD_SERVICE,
            timeout=10 * 60,
        )

    def test_delete_suspended_accounts_failed(self, command_line: CommandLine) -> None:
        with patch.object(command_line, "_run_cmd", side_effect=Error):
            with pytest.raises(CommandLineError):
                command_line.delete_suspended_accounts()

    def test_run_cmd(self, mocked_container: MagicMock, command_line: CommandLine) -> None:
        cmd, expected = ["cmd"], ("stdout", "")

        mocked_process = MagicMock(wait_output=MagicMock(return_value=expected))
        mocked_container.exec.return_value = mocked_process

        actual = command_line._run_cmd(cmd)

        assert actual == expected
        mocked_container.exec.assert_called_once_with(
            cmd,
            service_context=None,
            timeout=20,
            environment=None,
        )

    def test_run_cmd_with_bytes_output(
        self, mocked_container: MagicMock, command_line: CommandLine
    ) -> None:
        cmd = ["cmd"]
        mocked_process = MagicMock(wait_output=MagicMock(return_value=(b"stdout", b"stderr")))
        mocked_container.exec.return_value = mocked_process

        actual = command_line._run_cmd(
            cmd,
            timeout=30,
            environment={"KEY": "VALUE"},
            service_context=WORKLOAD_SERVICE,
        )

        assert actual == ("stdout", "stderr")
        mocked_container.exec.assert_called_once_with(
            cmd,
            service_context=WORKLOAD_SERVICE,
            timeout=30,
            environment={"KEY": "VALUE"},
        )

    def test_run_cmd_failed(self, mocked_container: MagicMock, command_line: CommandLine) -> None:
        cmd = ["cmd"]

        mocked_process = MagicMock(wait_output=MagicMock(side_effect=ExecError(cmd, 1, "", "")))
        mocked_container.exec.return_value = mocked_process

        with pytest.raises(ExecError):
            command_line._run_cmd(cmd)
