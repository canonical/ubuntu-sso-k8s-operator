# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from typing import Generator
from unittest.mock import MagicMock, patch

import pytest
from ops import testing
from ops.model import ActiveStatus

from charm import UbuntuSSOCharm
from constants import WORKLOAD_CONTAINER
from exceptions import (
    CommandLineError,
    MigrationError,
    PebbleServiceError,
    UnverifiedAccountFoundError,
)


@pytest.fixture(autouse=True)
def mocked_resource_patch_status() -> Generator[None, None, None]:
    with patch(
        "charm.KubernetesComputeResourcesPatch.get_status",
        return_value=ActiveStatus(),
    ):
        yield


class TestRunMigrationAction:
    @patch("charm.CommandLine.migrate")
    def test_when_not_leader_unit(
        self,
        mocked_cli: MagicMock,
        peer_integration: testing.PeerRelation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration],
            leader=False,
        )

        with pytest.raises(
            testing.ActionFailed, match="Only the leader unit can run the database migration"
        ):
            ctx.run(ctx.on.action(name="run-migration"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.migrate")
    def test_when_container_not_connected(
        self,
        mocked_cli: MagicMock,
        peer_integration: testing.PeerRelation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration],
            leader=True,
        )

        with pytest.raises(testing.ActionFailed, match="Container is not connected yet"):
            ctx.run(ctx.on.action(name="run-migration"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.migrate")
    def test_when_peer_integration_not_ready(
        self,
        mocked_cli: MagicMock,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[],
            leader=True,
        )

        with pytest.raises(testing.ActionFailed, match="Peer integration is not ready"):
            ctx.run(ctx.on.action(name="run-migration"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.migrate")
    def test_when_database_resource_not_ready(
        self,
        mocked_cli: MagicMock,
        peer_integration: testing.PeerRelation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration],
            leader=True,
        )

        with pytest.raises(testing.ActionFailed, match="Database resource is not created yet"):
            ctx.run(ctx.on.action(name="run-migration"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.PebbleService.plan")
    @patch("charm.CommandLine.migrate")
    def test_when_charm_config_is_invalid(
        self,
        mocked_cli: MagicMock,
        mocked_plan: MagicMock,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
    ) -> None:
        # Arrange
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration],
            config={"log_level": "verbose"},
            leader=True,
        )

        # Act
        with pytest.raises(testing.ActionFailed, match="Invalid configuration") as excinfo:
            ctx.run(ctx.on.action(name="run-migration"), state_in)

        # Assert
        assert "log_level='verbose'" in excinfo.value.message
        mocked_plan.assert_not_called()
        mocked_cli.assert_not_called()

    @patch("charm.PebbleService.plan", side_effect=PebbleServiceError("pebble error"))
    @patch("charm.CommandLine.migrate")
    def test_when_planning_failed(
        self,
        mocked_cli: MagicMock,
        mocked_plan: MagicMock,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration],
            leader=True,
        )

        with pytest.raises(
            testing.ActionFailed, match="Failed to sync configuration files: pebble error"
        ):
            ctx.run(ctx.on.action(name="run-migration"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.PebbleService.plan")
    @patch("charm.CommandLine.migrate", side_effect=MigrationError("boom"))
    def test_when_migration_failed(
        self,
        mocked_cli: MagicMock,
        mocked_plan: MagicMock,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration],
            leader=True,
        )

        with pytest.raises(testing.ActionFailed, match="Database migration failed: boom"):
            ctx.run(ctx.on.action(name="run-migration", params={"timeout": 100}), state_in)

        mocked_plan.assert_called_once()
        mocked_cli.assert_called_once_with(timeout=100.0)

    @patch("charm.PebbleService.plan")
    @patch("charm.CommandLine.migrate")
    def test_when_migration_succeeded(
        self,
        mocked_cli: MagicMock,
        mocked_plan: MagicMock,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        mocked_workload_service_version: MagicMock,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration],
            leader=True,
        )

        state_out = ctx.run(ctx.on.action(name="run-migration", params={"timeout": 180}), state_in)

        mocked_plan.assert_called_once()
        mocked_cli.assert_called_once_with(timeout=180.0)
        assert "Started migrating the database" in ctx.action_logs
        assert "Successfully migrated the database" in ctx.action_logs
        assert "Successfully updated migration version" in ctx.action_logs

        peer = state_out.get_relation(peer_integration.id)
        assert peer is not None
        assert peer.local_app_data[f"migration_version_{database_integration.id}"] == '"1.0.0"'


class TestGetSecretKeyAction:
    def test_when_django_secret_is_not_ready(self) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container})

        with pytest.raises(
            testing.ActionFailed,
            match=(
                "The Django secret key is not ready yet. Please check if the Juju secret has "
                "been created successfully."
            ),
        ):
            ctx.run(ctx.on.action(name="get-secret-key"), state_in)

    def test_when_django_secret_is_ready(self) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        django_secret = testing.Secret(
            {"secret": "test-secret-key"},
            owner="app",
            label="django_secret_key",
        )
        state_in = testing.State(containers={container}, secrets={django_secret})

        ctx.run(ctx.on.action(name="get-secret-key"), state_in)

        assert "Successfully fetched the Django secret key" in ctx.action_logs
        assert ctx.action_results == {"secret-key": {"secret": "test-secret-key"}}


class TestCleanAuthTokensAction:
    @patch("charm.CommandLine.clean_auth_tokens")
    def test_when_not_leader_unit(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=False)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-auth-tokens"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.clean_auth_tokens")
    def test_when_container_not_connected(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-auth-tokens"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.clean_auth_tokens", side_effect=CommandLineError)
    def test_when_cleaning_failed(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(
                ctx.on.action(name="clean-auth-tokens", params={"older-than": 5, "dry-run": True}),
                state_in,
            )

        mocked_cli.assert_called_once_with(older_than=5, dry_run=True)

    @patch("charm.CommandLine.clean_auth_tokens", return_value="dry-run-output")
    def test_when_cleaning_succeeded(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        ctx.run(
            ctx.on.action(name="clean-auth-tokens", params={"older-than": 10, "dry-run": True}),
            state_in,
        )

        mocked_cli.assert_called_once_with(older_than=10, dry_run=True)
        assert ctx.action_results["action"] == "clean-auth-tokens"
        assert ctx.action_results["status"] == "completed"
        assert ctx.action_results["dry-run"] is True
        assert ctx.action_results["message"] == "dry-run-output"
        assert "started-at" in ctx.action_results
        assert "completed-at" in ctx.action_results


class TestCleanSessionsAction:
    @patch("charm.CommandLine.clean_sessions")
    def test_when_not_leader_unit(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=False)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-sessions"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.clean_sessions")
    def test_when_container_not_connected(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-sessions"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.clean_sessions", side_effect=CommandLineError)
    def test_when_cleaning_failed(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-sessions", params={"batch-size": 50}), state_in)

        mocked_cli.assert_called_once_with(batch_size=50)

    @patch("charm.CommandLine.clean_sessions")
    def test_when_cleaning_succeeded(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        ctx.run(ctx.on.action(name="clean-sessions", params={"batch-size": 50}), state_in)

        mocked_cli.assert_called_once_with(batch_size=50)
        assert ctx.action_results["action"] == "clean-sessions"
        assert ctx.action_results["status"] == "completed"
        assert ctx.action_results["batch-size"] == 50


class TestCleanNoncesAction:
    @patch("charm.CommandLine.clean_nonces")
    def test_when_not_leader_unit(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=False)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-nonces"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.clean_nonces")
    def test_when_container_not_connected(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-nonces"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.clean_nonces", side_effect=CommandLineError)
    def test_when_cleaning_failed(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-nonces", params={"batch-size": 50}), state_in)

        mocked_cli.assert_called_once_with(batch_size=50)

    @patch("charm.CommandLine.clean_nonces")
    def test_when_cleaning_succeeded(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        ctx.run(ctx.on.action(name="clean-nonces", params={"batch-size": 50}), state_in)

        mocked_cli.assert_called_once_with(batch_size=50)
        assert ctx.action_results["action"] == "clean-nonces"
        assert ctx.action_results["status"] == "completed"
        assert ctx.action_results["batch-size"] == 50


class TestCleanTestdataAction:
    @patch("charm.CommandLine.clean_test_data")
    def test_when_not_leader_unit(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=False)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-testdata"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.clean_test_data")
    def test_when_container_not_connected(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="clean-testdata"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.clean_test_data", side_effect=CommandLineError)
    def test_when_cleaning_failed(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(
                ctx.on.action(
                    name="clean-testdata",
                    params={"batch-size": 100, "date-created": "2026-01-01"},
                ),
                state_in,
            )

        mocked_cli.assert_called_once_with(batch_size=100, date_created="2026-01-01")

    @patch("charm.CommandLine.clean_test_data")
    def test_when_cleaning_succeeded(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        ctx.run(
            ctx.on.action(
                name="clean-testdata",
                params={"batch-size": 100, "date-created": "2026-03-01"},
            ),
            state_in,
        )

        mocked_cli.assert_called_once_with(batch_size=100, date_created="2026-03-01")
        assert ctx.action_results["action"] == "clean-testdata"
        assert ctx.action_results["status"] == "completed"
        assert ctx.action_results["batch-size"] == 100
        assert ctx.action_results["date-created"] == "2026-03-01"


class TestCheckUnverifiedAccountsAction:
    @patch("charm.CommandLine.check_unverified_accounts")
    def test_when_not_leader_unit(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=False)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="check-unverified-accounts"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.check_unverified_accounts")
    def test_when_container_not_connected(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="check-unverified-accounts"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.check_unverified_accounts", side_effect=CommandLineError)
    def test_when_check_failed(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="check-unverified-accounts"), state_in)

        mocked_cli.assert_called_once_with()

    @patch(
        "charm.CommandLine.check_unverified_accounts",
        side_effect=UnverifiedAccountFoundError("found 2 accounts"),
    )
    def test_when_unverified_accounts_found(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        ctx.run(ctx.on.action(name="check-unverified-accounts"), state_in)

        mocked_cli.assert_called_once_with()
        assert ctx.action_results["action"] == "check-unverified-accounts"
        assert ctx.action_results["status"] == "completed"
        assert ctx.action_results["message"] == "found 2 accounts"

    @patch("charm.CommandLine.check_unverified_accounts")
    def test_when_check_succeeded(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        ctx.run(ctx.on.action(name="check-unverified-accounts"), state_in)

        mocked_cli.assert_called_once_with()
        assert ctx.action_results["action"] == "check-unverified-accounts"
        assert ctx.action_results["status"] == "completed"
        assert (
            ctx.action_results["message"]
            == "No unverified accounts older than the threshold were found."
        )


class TestSuspendUnverifiedAccountsAction:
    @patch("charm.CommandLine.suspend_unverified_accounts")
    def test_when_not_leader_unit(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=False)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="suspend-unverified-accounts"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.suspend_unverified_accounts")
    def test_when_container_not_connected(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="suspend-unverified-accounts"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.suspend_unverified_accounts", side_effect=CommandLineError)
    def test_when_suspend_failed(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="suspend-unverified-accounts"), state_in)

        mocked_cli.assert_called_once_with()

    @patch("charm.CommandLine.suspend_unverified_accounts")
    def test_when_suspend_succeeded(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        ctx.run(ctx.on.action(name="suspend-unverified-accounts"), state_in)

        mocked_cli.assert_called_once_with()
        assert ctx.action_results["action"] == "suspend-unverified-accounts"
        assert ctx.action_results["status"] == "completed"


class TestDeleteSuspendedAccountsAction:
    @patch("charm.CommandLine.delete_suspended_accounts")
    def test_when_not_leader_unit(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=False)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="delete-suspended-accounts"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.delete_suspended_accounts")
    def test_when_container_not_connected(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="delete-suspended-accounts"), state_in)

        mocked_cli.assert_not_called()

    @patch("charm.CommandLine.delete_suspended_accounts", side_effect=CommandLineError)
    def test_when_delete_failed(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        with pytest.raises(testing.ActionFailed):
            ctx.run(ctx.on.action(name="delete-suspended-accounts"), state_in)

        mocked_cli.assert_called_once_with()

    @patch("charm.CommandLine.delete_suspended_accounts")
    def test_when_delete_succeeded(self, mocked_cli: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, leader=True)

        ctx.run(ctx.on.action(name="delete-suspended-accounts"), state_in)

        mocked_cli.assert_called_once_with()
        assert ctx.action_results["action"] == "delete-suspended-accounts"
        assert ctx.action_results["status"] == "completed"
