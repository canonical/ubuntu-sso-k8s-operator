# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging
from unittest.mock import MagicMock, PropertyMock, patch

import pytest
from ops import testing

from charm import UbuntuSSOCharm
from constants import (
    UBUNTU_SSO_SERVER_HTTP_PORT,
    WORKLOAD_CONTAINER,
)
from exceptions import MigrationError, PebbleServiceError


class TestLeaderElectedEvent:
    def test_when_event_emitted(self, mocked_charm_holistic_handler: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container})

        ctx.run(ctx.on.leader_elected(), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestConfigChangedEvent:
    def test_when_event_emitted(self, mocked_charm_holistic_handler: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container})

        ctx.run(ctx.on.config_changed(), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestStartEvent:
    def test_when_event_emitted(self, mocked_charm_holistic_handler: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container})

        ctx.run(ctx.on.start(), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestUpdateStatusEvent:
    def test_when_event_emitted(self, mocked_charm_holistic_handler: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container})

        ctx.run(ctx.on.update_status(), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestPeerRelationChangedEvent:
    def test_when_event_emitted(
        self,
        mocked_charm_holistic_handler: MagicMock,
        peer_integration: testing.PeerRelation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[peer_integration])

        ctx.run(ctx.on.relation_changed(peer_integration, remote_unit=1), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestSecretChangedEvent:
    def test_when_event_emitted(
        self, mocked_charm_holistic_handler: MagicMock, django_secret: testing.Secret
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, secrets={django_secret})

        ctx.run(ctx.on.secret_changed(django_secret), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestDatabaseCreatedEvent:
    def test_when_container_not_connected(
        self,
        mocked_charm_holistic_handler: MagicMock,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(
            containers={container}, relations=[database_integration], leader=True
        )

        state_out = ctx.run(ctx.on.relation_changed(database_integration), state_in)

        assert len(state_out.deferred) == 1
        mocked_charm_holistic_handler.assert_not_called()

    @patch("charm.CommandLine.get_application_version", return_value="1.0.0")
    def test_when_container_connected(
        self,
        _: MagicMock,
        mocked_charm_holistic_handler: MagicMock,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container}, relations=[database_integration], leader=True
        )

        ctx.run(ctx.on.relation_changed(database_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()

    @patch("charm.CommandLine.migrate")
    def test_when_migration_not_needed(
        self,
        mocked_migrate: MagicMock,
        mocked_charm_holistic_handler: MagicMock,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container}, relations=[database_integration], leader=True
        )

        ctx.run(ctx.on.relation_changed(database_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()
        mocked_migrate.assert_not_called()

    @patch("charm.CommandLine.migrate")
    def test_when_migration_needed_but_not_leader(
        self,
        mocked_migrate: MagicMock,
        mocked_migration_needed: MagicMock,
        mocked_charm_holistic_handler: MagicMock,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container}, relations=[database_integration], leader=False
        )

        state_out = ctx.run(ctx.on.relation_changed(database_integration), state_in)

        assert len(state_out.deferred) == 1
        mocked_charm_holistic_handler.assert_called_once()
        mocked_migrate.assert_not_called()

    @patch("charm.CommandLine.migrate", side_effect=MigrationError)
    def test_when_migration_failed(
        self,
        mocked_migrate: MagicMock,
        mocked_migration_needed: MagicMock,
        mocked_charm_holistic_handler: MagicMock,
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

        state_out = ctx.run(ctx.on.relation_changed(database_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()
        mocked_migrate.assert_called_once_with()

        peer = state_out.get_relation(peer_integration.id)
        assert peer is not None
        assert f"migration_version_{database_integration.id}" not in peer.local_app_data

    @patch("charm.CommandLine.migrate")
    def test_when_migration_succeeded(
        self,
        mocked_migrate: MagicMock,
        mocked_migration_needed: MagicMock,
        mocked_charm_holistic_handler: MagicMock,
        mocked_workload_service_version: MagicMock,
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

        state_out = ctx.run(ctx.on.relation_changed(database_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()
        mocked_migrate.assert_called_once_with()

        peer = state_out.get_relation(peer_integration.id)
        assert peer is not None
        assert peer.local_app_data[f"migration_version_{database_integration.id}"] == '"1.0.0"'


class TestDatabaseChangedEvent:
    def test_when_event_emitted(self, mocked_charm_holistic_handler: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        database_integration = testing.Relation(
            endpoint="database",
            interface="postgresql_client",
            remote_app_name="postgresql-k8s",
            remote_app_data={"endpoints": "db.test:5432"},
        )
        state_in = testing.State(containers={container}, relations=[database_integration])

        ctx.run(ctx.on.relation_changed(database_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestDatabaseRelationBrokenEvent:
    def test_when_event_emitted(
        self,
        mocked_charm_holistic_handler: MagicMock,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[database_integration])

        ctx.run(ctx.on.relation_broken(database_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestPublicRouteChangedEvent:
    def test_when_public_route_not_ready(
        self,
        mocked_charm_holistic_handler: MagicMock,
        public_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[public_route_integration])

        with patch("charm.TraefikRouteRequirer.is_ready", return_value=False):
            ctx.run(ctx.on.relation_changed(public_route_integration), state_in)

        mocked_charm_holistic_handler.assert_not_called()

    def test_when_public_route_ready_and_leader(
        self,
        mocked_charm_holistic_handler: MagicMock,
        public_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[public_route_integration],
            leader=True,
        )

        with (
            patch("charm.TraefikRouteRequirer.is_ready", return_value=True),
            patch("charm.TraefikRouteRequirer.submit_to_traefik") as mocked_submit_to_traefik,
        ):
            ctx.run(ctx.on.relation_joined(public_route_integration), state_in)

        mocked_submit_to_traefik.assert_called_once()
        mocked_charm_holistic_handler.assert_called_once()

    def test_when_public_route_ready_but_not_leader(
        self,
        mocked_charm_holistic_handler: MagicMock,
        public_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[public_route_integration],
            leader=False,
        )

        with (
            patch("charm.TraefikRouteRequirer.is_ready", return_value=True),
            patch("charm.TraefikRouteRequirer.submit_to_traefik") as mocked_submit_to_traefik,
        ):
            ctx.run(ctx.on.relation_changed(public_route_integration), state_in)

        mocked_submit_to_traefik.assert_not_called()
        mocked_charm_holistic_handler.assert_called_once()


class TestPublicRouteBrokenEvent:
    def test_when_event_emitted(
        self,
        mocked_charm_holistic_handler: MagicMock,
        public_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[public_route_integration])

        ctx.run(ctx.on.relation_broken(public_route_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestInternalRouteChangedEvent:
    def test_when_internal_route_not_ready(
        self,
        mocked_charm_holistic_handler: MagicMock,
        internal_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[internal_route_integration])

        with patch("charm.TraefikRouteRequirer.is_ready", return_value=False):
            ctx.run(ctx.on.relation_changed(internal_route_integration), state_in)

        mocked_charm_holistic_handler.assert_not_called()

    def test_when_internal_route_ready_and_leader(
        self,
        mocked_charm_holistic_handler: MagicMock,
        internal_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[internal_route_integration],
            leader=True,
        )

        with (
            patch("charm.TraefikRouteRequirer.is_ready", return_value=True),
            patch("charm.TraefikRouteRequirer.submit_to_traefik") as mocked_submit_to_traefik,
        ):
            ctx.run(ctx.on.relation_joined(internal_route_integration), state_in)

        mocked_submit_to_traefik.assert_called_once()
        # The submitted config MUST route only /admin and /assets.
        submitted_config = mocked_submit_to_traefik.call_args.args[0]
        for router in submitted_config["http"]["routers"].values():
            assert router["rule"] == "PathPrefix(`/admin`) || PathPrefix(`/assets`)"
        mocked_charm_holistic_handler.assert_called_once()

    def test_when_internal_route_ready_but_not_leader(
        self,
        mocked_charm_holistic_handler: MagicMock,
        internal_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[internal_route_integration],
            leader=False,
        )

        with (
            patch("charm.TraefikRouteRequirer.is_ready", return_value=True),
            patch("charm.TraefikRouteRequirer.submit_to_traefik") as mocked_submit_to_traefik,
        ):
            ctx.run(ctx.on.relation_changed(internal_route_integration), state_in)

        mocked_submit_to_traefik.assert_not_called()
        mocked_charm_holistic_handler.assert_called_once()


class TestInternalRouteBrokenEvent:
    def test_when_event_emitted(
        self,
        mocked_charm_holistic_handler: MagicMock,
        internal_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[internal_route_integration])

        ctx.run(ctx.on.relation_broken(internal_route_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestRedisRelationUpdatedEvent:
    def test_when_relation_changed(
        self,
        mocked_charm_holistic_handler: MagicMock,
        cache_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[cache_integration])

        ctx.run(ctx.on.relation_changed(cache_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()

    def test_when_relation_broken(
        self,
        mocked_charm_holistic_handler: MagicMock,
        cache_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[cache_integration])

        ctx.run(ctx.on.relation_broken(cache_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestPebbleReadyEvent:
    def test_when_container_not_connected(self, mocked_charm_holistic_handler: MagicMock) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(containers={container})

        state_out = ctx.run(ctx.on.pebble_ready(container), state_in)

        assert len(state_out.deferred) == 1
        mocked_charm_holistic_handler.assert_not_called()

    def test_when_container_connected(
        self,
        mocked_workload_service_version: MagicMock,
        mocked_charm_holistic_handler: MagicMock,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container})

        state_out = ctx.run(ctx.on.pebble_ready(container), state_in)

        assert testing.TCPPort(UBUNTU_SSO_SERVER_HTTP_PORT) in state_out.opened_ports
        mocked_charm_holistic_handler.assert_called_once()


class TestHolisticHandler:
    def test_when_secret_not_ready(self) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container})

        with (
            patch("charm.DjangoSecretKey.is_ready", new_callable=PropertyMock, return_value=False),
            patch("charm.DjangoSecretKey.create") as mocked_create,
        ):
            ctx.run(ctx.on.config_changed(), state_in)

        mocked_create.assert_called_once_with()

    def test_when_noop_conditions_not_met(self) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container})

        with patch("charm.PebbleService.plan") as mocked_plan:
            state_out = ctx.run(ctx.on.config_changed(), state_in)

        assert len(state_out.deferred) == 0
        mocked_plan.assert_not_called()

    def test_when_event_defer_condition_not_met(
        self,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        public_route_integration: testing.Relation,
        internal_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                public_route_integration,
                internal_route_integration,
            ],
            secrets={django_secret},
        )

        with patch("charm.PebbleService.plan") as mocked_plan:
            state_out = ctx.run(ctx.on.config_changed(), state_in)

        assert len(state_out.deferred) == 1
        mocked_plan.assert_not_called()

    def test_when_all_conditions_met(
        self,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        public_route_integration: testing.Relation,
        internal_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                public_route_integration,
                internal_route_integration,
            ],
            secrets={django_secret},
        )

        with (
            patch(
                "charm.UbuntuSSOCharm.config_files", new_callable=PropertyMock, return_value=[]
            ) as mocked_config_files,
            patch(
                "charm.UbuntuSSOCharm._pebble_layer",
                new_callable=PropertyMock,
                return_value=MagicMock(),
            ) as mocked_pebble_layer,
            patch("charm.PebbleService.plan") as mocked_plan,
        ):
            state_out = ctx.run(ctx.on.config_changed(), state_in)

        assert len(state_out.deferred) == 0
        mocked_plan.assert_called_once_with(
            mocked_pebble_layer.return_value, *mocked_config_files.return_value
        )

    def test_when_planning_failed(
        self,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        public_route_integration: testing.Relation,
        internal_route_integration: testing.Relation,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_route_integration,
                internal_route_integration,
            ],
            secrets={django_secret},
            leader=True,
        )

        with (
            patch(
                "charm.UbuntuSSOCharm.migration_needed",
                new_callable=PropertyMock,
                return_value=False,
            ),
            patch("charm.UbuntuSSOCharm.config_files", new_callable=PropertyMock, return_value=[]),
            patch(
                "charm.UbuntuSSOCharm._pebble_layer",
                new_callable=PropertyMock,
                return_value=MagicMock(),
            ),
            patch("charm.PebbleService.plan", side_effect=PebbleServiceError) as mocked_plan,
            caplog.at_level(logging.ERROR),
        ):
            ctx.run(ctx.on.config_changed(), state_in)

        mocked_plan.assert_called_once()
        assert "Failed to start the service, please check the container logs" in caplog.text
