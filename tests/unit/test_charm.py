# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import json
import logging
from unittest.mock import MagicMock, PropertyMock, patch

import pytest
from ops import testing

from charm import UbuntuSSOCharm
from configs import CacheCACert, ConfigFile, DatabaseCACert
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
    def test_when_event_emitted(
        self,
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


class TestPublicIngressReadyEvent:
    def test_when_public_ingress_ready(
        self,
        mocked_charm_holistic_handler: MagicMock,
        public_ingress_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[public_ingress_integration])

        ctx.run(ctx.on.relation_changed(public_ingress_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestPublicIngressRevokedEvent:
    def test_when_public_ingress_revoked(
        self,
        mocked_charm_holistic_handler: MagicMock,
        public_ingress_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[public_ingress_integration])

        ctx.run(ctx.on.relation_broken(public_ingress_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestInternalIngressReadyEvent:
    def test_when_internal_ingress_ready(
        self,
        mocked_charm_holistic_handler: MagicMock,
        internal_ingress_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[internal_ingress_integration])

        ctx.run(ctx.on.relation_changed(internal_ingress_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestInternalIngressRevokedEvent:
    def test_when_internal_ingress_revoked(
        self,
        mocked_charm_holistic_handler: MagicMock,
        internal_ingress_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[internal_ingress_integration])

        ctx.run(ctx.on.relation_broken(internal_ingress_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestPublicRouteEvents:
    def test_when_public_route_joined(
        self,
        mocked_charm_holistic_handler: MagicMock,
        public_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[public_route_integration])

        ctx.run(ctx.on.relation_joined(public_route_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()

    def test_when_public_route_ready(
        self,
        mocked_charm_holistic_handler: MagicMock,
        public_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container}, relations=[public_route_integration], leader=True
        )

        ctx.run(ctx.on.relation_changed(public_route_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestInternalRouteEvents:
    def test_when_internal_route_joined(
        self,
        mocked_charm_holistic_handler: MagicMock,
        internal_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[internal_route_integration])

        ctx.run(ctx.on.relation_joined(internal_route_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()

    def test_when_internal_route_ready(
        self,
        mocked_charm_holistic_handler: MagicMock,
        internal_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container}, relations=[internal_route_integration], leader=True
        )

        ctx.run(ctx.on.relation_changed(internal_route_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()


class TestCacheRelationUpdatedEvent:
    def test_when_relation_changed(
        self,
        mocked_charm_holistic_handler: MagicMock,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[cache_integration],
            secrets={cache_secret},
        )

        ctx.run(ctx.on.relation_changed(cache_integration), state_in)

        mocked_charm_holistic_handler.assert_called_once()

    def test_when_relation_broken(
        self,
        mocked_charm_holistic_handler: MagicMock,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[cache_integration],
            secrets={cache_secret},
        )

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

    def test_when_cache_integration_is_missing_does_not_plan(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        public_ingress_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                public_ingress_integration,
                internal_ingress_integration,
            ],
            secrets={django_secret},
            leader=True,
        )

        with patch("charm.PebbleService.plan") as mocked_plan:
            state_out = ctx.run(ctx.on.config_changed(), state_in)

        assert len(state_out.deferred) == 0
        mocked_plan.assert_not_called()

    def test_when_event_defer_condition_not_met(
        self,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
                internal_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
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
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
                internal_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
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

    def test_when_charm_config_is_invalid(
        self,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
    ) -> None:
        # Arrange
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
                internal_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
            config={"log_level": "verbose"},
        )

        # Act
        with patch("charm.PebbleService.plan") as mocked_plan:
            state_out = ctx.run(ctx.on.config_changed(), state_in)

        # Assert
        # No plan means no configuration file is pushed and the workload service
        # is not restarted, and the event is dropped rather than deferred.
        mocked_plan.assert_not_called()
        assert len(state_out.deferred) == 0

    def test_when_all_conditions_met_without_public_ingress(
        self,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
            ],
            secrets={django_secret, cache_secret},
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
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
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
                public_ingress_integration,
                internal_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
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

    @patch("charm.CommandLine.migrate")
    def test_when_migration_not_needed(
        self,
        mocked_migrate: MagicMock,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration, cache_integration],
            secrets={django_secret, cache_secret},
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
            patch("charm.PebbleService.plan"),
        ):
            ctx.run(ctx.on.config_changed(), state_in)

        mocked_migrate.assert_not_called()

    @patch("charm.CommandLine.migrate")
    def test_when_migration_needed_but_not_leader(
        self,
        mocked_migrate: MagicMock,
        mocked_migration_needed: MagicMock,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration, cache_integration],
            secrets={django_secret, cache_secret},
            leader=False,
        )

        with (
            patch("charm.UbuntuSSOCharm.config_files", new_callable=PropertyMock, return_value=[]),
            patch(
                "charm.UbuntuSSOCharm._pebble_layer",
                new_callable=PropertyMock,
                return_value=MagicMock(),
            ),
            patch("charm.PebbleService.plan"),
        ):
            ctx.run(ctx.on.config_changed(), state_in)

        mocked_migrate.assert_not_called()

    @patch("charm.CommandLine.migrate", side_effect=MigrationError)
    def test_when_migration_failed(
        self,
        mocked_migrate: MagicMock,
        mocked_migration_needed: MagicMock,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration, cache_integration],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with (
            patch("charm.UbuntuSSOCharm.config_files", new_callable=PropertyMock, return_value=[]),
            patch(
                "charm.UbuntuSSOCharm._pebble_layer",
                new_callable=PropertyMock,
                return_value=MagicMock(),
            ),
            patch("charm.PebbleService.plan"),
        ):
            state_out = ctx.run(ctx.on.config_changed(), state_in)

        mocked_migrate.assert_called_once_with()
        peer = state_out.get_relation(peer_integration.id)
        assert peer is not None
        assert f"migration_version_{database_integration.id}" not in peer.local_app_data

    @patch("charm.CommandLine.migrate")
    def test_when_migration_succeeded(
        self,
        mocked_migrate: MagicMock,
        mocked_migration_needed: MagicMock,
        mocked_workload_service_version: MagicMock,
        peer_integration: testing.PeerRelation,
        django_secret: testing.Secret,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration, cache_integration],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with (
            patch("charm.UbuntuSSOCharm.config_files", new_callable=PropertyMock, return_value=[]),
            patch(
                "charm.UbuntuSSOCharm._pebble_layer",
                new_callable=PropertyMock,
                return_value=MagicMock(),
            ),
            patch("charm.PebbleService.plan"),
        ):
            state_out = ctx.run(ctx.on.config_changed(), state_in)

        mocked_migrate.assert_called_once_with()
        peer = state_out.get_relation(peer_integration.id)
        assert peer is not None
        assert peer.local_app_data[f"migration_version_{database_integration.id}"] == '"1.0.0"'


class TestMigrationNeeded:
    def test_when_peer_integration_missing(
        self,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[database_integration])

        with ctx(ctx.on.start(), state_in) as mgr:
            charm = mgr.charm
            assert not charm.migration_needed

    def test_when_container_not_connected(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=False)
        state_in = testing.State(
            containers={container}, relations=[peer_integration, database_integration]
        )

        with ctx(ctx.on.start(), state_in) as mgr:
            charm = mgr.charm
            assert not charm.migration_needed

    def test_when_database_resource_not_created(
        self,
        peer_integration: testing.PeerRelation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(containers={container}, relations=[peer_integration])

        with ctx(ctx.on.start(), state_in) as mgr:
            charm = mgr.charm
            assert not charm.migration_needed

    def test_when_migration_version_matches_workload_version(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        mocked_workload_service_version: MagicMock,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        peer_integration.local_app_data[f"migration_version_{database_integration.id}"] = '"1.0.0"'
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration],
        )

        with ctx(ctx.on.start(), state_in) as mgr:
            charm = mgr.charm
            assert not charm.migration_needed

    def test_when_migration_version_differs_from_workload_version(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        mocked_workload_service_version: MagicMock,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration],
        )

        with ctx(ctx.on.start(), state_in) as mgr:
            charm = mgr.charm
            assert charm.migration_needed


class TestConfigFiles:
    def test_config_files_contains_database_ca_cert(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
                internal_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with ctx(ctx.on.start(), state_in) as mgr:
            charm = mgr.charm
            config_files = list(charm.config_files)
            assert any(isinstance(f, DatabaseCACert) for f in config_files)
            assert any(isinstance(f, CacheCACert) for f in config_files)

    def test_config_files_renders_cache_location_from_relation_and_secret(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
                internal_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with ctx(ctx.on.start(), state_in) as mgr:
            charm = mgr.charm
            config_files = list(charm.config_files)
            config_file = next(f for f in config_files if isinstance(f, ConfigFile))
            assert (
                "CACHES['default']['LOCATION'] = "
                '["redis://sso_user:sso_password@valkey-0.valkey-endpoints.testing.svc.cluster.local:6379"]'
                in config_file.content
            )

    def test_config_files_renders_cache_with_tls(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        req_id = "req1"
        tls_cache_relation = testing.Relation(
            endpoint="cache",
            interface="valkey_client",
            remote_app_name="valkey",
            remote_app_data={
                "version": "v1",
                "requests": json.dumps([
                    {
                        "request-id": req_id,
                        "resource": "*",
                        "endpoints": "valkey-0.valkey-endpoints.testing.svc.cluster.local:6380",
                        "secret-user": cache_secret.id,
                        "tls": True,
                        "tls-ca": "test-tls-ca-content",
                    }
                ]),
                "data": json.dumps({
                    req_id: {
                        "resource": "*",
                        "request-id": req_id,
                    }
                }),
            },
        )
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                tls_cache_relation,
                public_ingress_integration,
                internal_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with ctx(ctx.on.start(), state_in) as mgr:
            charm = mgr.charm
            config_files = list(charm.config_files)
            config_file = next(f for f in config_files if isinstance(f, ConfigFile))
            assert (
                "CACHES['default']['LOCATION'] = "
                '["rediss://sso_user:sso_password@valkey-0.valkey-endpoints.testing.svc.cluster.local:6380"]'
                in config_file.content
            )
            assert "'ssl_ca_certs': '/etc/valkey/ca.pem'" in config_file.content

            cache_ca_cert = next(f for f in config_files if isinstance(f, CacheCACert))
            assert cache_ca_cert.content == "test-tls-ca-content"


class TestCollectStatusEvent:
    def test_when_db_sslmode_is_invalid(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
            config={"db_sslmode": "invalid_sslmode"},
            leader=True,
        )

        state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        assert isinstance(state_out.unit_status, testing.BlockedStatus)
        assert "Invalid configuration" in state_out.unit_status.message
        assert "db_sslmode='invalid_sslmode'" in state_out.unit_status.message

    def test_when_log_level_is_invalid(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        # Arrange
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
            config={"log_level": "verbose"},
            leader=True,
        )

        # Act
        state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        # Assert
        assert isinstance(state_out.unit_status, testing.BlockedStatus)
        assert "Invalid configuration" in state_out.unit_status.message
        assert "log_level='verbose'" in state_out.unit_status.message

    def test_when_multiple_configs_are_invalid(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        # Arrange
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
            config={"db_sslmode": "invalid_sslmode", "log_level": "verbose"},
            leader=True,
        )

        # Act
        state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        # Assert
        assert isinstance(state_out.unit_status, testing.BlockedStatus)
        assert "db_sslmode='invalid_sslmode'" in state_out.unit_status.message
        assert "log_level='verbose'" in state_out.unit_status.message

    def test_when_db_sslmode_is_valid(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
            ],
            secrets={django_secret, cache_secret},
            config={"db_sslmode": "verify-full"},
            leader=True,
        )

        with patch(
            "charm.UbuntuSSOCharm.migration_needed",
            new_callable=PropertyMock,
            return_value=False,
        ):
            state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        assert isinstance(state_out.unit_status, testing.ActiveStatus)

    def test_when_cache_integration_is_missing(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        public_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                public_ingress_integration,
            ],
            secrets={django_secret},
            leader=True,
        )

        state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        assert isinstance(state_out.unit_status, testing.BlockedStatus)
        assert "Missing integration cache" in state_out.unit_status.message

    def test_when_cache_resource_is_not_created(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        public_ingress_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        empty_cache_relation = testing.Relation(
            endpoint="cache",
            interface="valkey_client",
            remote_app_name="valkey",
            remote_app_data={"version": "v1"},
        )
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                empty_cache_relation,
                public_ingress_integration,
            ],
            secrets={django_secret},
            leader=True,
        )

        state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        assert isinstance(state_out.unit_status, testing.WaitingStatus)
        assert "Waiting for cache creation" in state_out.unit_status.message

    def test_when_public_ingress_and_public_route_are_both_missing(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration, cache_integration],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        assert isinstance(state_out.unit_status, testing.BlockedStatus)
        assert (
            "Missing integration public-ingress or public-route" in state_out.unit_status.message
        )

    def test_when_public_ingress_and_public_route_conflict(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        public_route_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
                public_route_integration,
            ],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        assert isinstance(state_out.unit_status, testing.BlockedStatus)
        assert (
            "Conflicting integrations: public-ingress and public-route are mutually exclusive"
            in state_out.unit_status.message
        )

    def test_when_internal_ingress_and_internal_route_conflict(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_route_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
        internal_route_integration: testing.Relation,
        django_secret: testing.Secret,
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
                internal_ingress_integration,
                internal_route_integration,
            ],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        assert isinstance(state_out.unit_status, testing.BlockedStatus)
        assert (
            "Conflicting integrations: internal-ingress and internal-route are mutually exclusive"
            in state_out.unit_status.message
        )

    def test_when_public_and_internal_routes_active(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_route_integration: testing.Relation,
        internal_route_integration: testing.Relation,
        django_secret: testing.Secret,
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
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with patch(
            "charm.UbuntuSSOCharm.migration_needed",
            new_callable=PropertyMock,
            return_value=False,
        ):
            state_out = ctx.run(ctx.on.collect_unit_status(), state_in)

        assert isinstance(state_out.unit_status, testing.ActiveStatus)


class TestIstioIngressRouteDelivery:
    def test_when_public_route_joined_then_tls_enabled(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        public_route = testing.Relation(
            endpoint="public-route",
            interface="istio_ingress_route",
            remote_app_name="istio-ingress-public",
        )
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, database_integration, cache_integration, public_route],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with (
            patch("charm.PebbleService.plan"),
            patch(
                "charm.UbuntuSSOCharm.migration_needed",
                new_callable=PropertyMock,
                return_value=False,
            ),
        ):
            state_after_join = ctx.run(ctx.on.relation_joined(public_route), state_in)

        joined_rel = state_after_join.get_relation(public_route.id)
        joined_config = json.loads(joined_rel.local_app_data["config"])
        assert joined_config["listeners"] == [{"port": 80, "protocol": "HTTP"}]

        updated_route = testing.Relation(
            endpoint="public-route",
            interface="istio_ingress_route",
            remote_app_name="istio-ingress-public",
            id=public_route.id,
            local_app_data=dict(joined_rel.local_app_data),
            remote_app_data={"external_host": "sso.example.com", "tls_enabled": "True"},
        )
        state_tls = testing.State(
            containers={container},
            relations=[peer_integration, database_integration, cache_integration, updated_route],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with (
            patch("charm.PebbleService.plan") as mocked_plan,
            patch(
                "charm.UbuntuSSOCharm.migration_needed",
                new_callable=PropertyMock,
                return_value=False,
            ),
        ):
            state_after_ready = ctx.run(ctx.on.relation_changed(updated_route), state_tls)

        ready_rel = state_after_ready.get_relation(public_route.id)
        ready_config = json.loads(ready_rel.local_app_data["config"])
        assert ready_config["listeners"] == [{"port": 443, "protocol": "HTTP"}]
        layer = mocked_plan.call_args.args[0]
        assert layer.services["sso"].environment["SSO_ROOT_URL"] == "https://sso.example.com"

    def test_when_public_route_and_internal_route_render_allowed_hosts(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_route_integration: testing.Relation,
        internal_route_integration: testing.Relation,
        django_secret: testing.Secret,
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
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with ctx(ctx.on.start(), state_in) as mgr:
            config_file = next(f for f in mgr.charm.config_files if isinstance(f, ConfigFile))
            assert '"sso.example.com"' in config_file.content
            assert '"admin.sso.internal"' in config_file.content

    def test_when_public_integrations_conflict_skips_reconcile(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_ingress_integration: testing.Relation,
        public_route_integration: testing.Relation,
        django_secret: testing.Secret,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[
                peer_integration,
                database_integration,
                cache_integration,
                public_ingress_integration,
                public_route_integration,
            ],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with patch("charm.PebbleService.plan") as mocked_plan:
            state_out = ctx.run(ctx.on.relation_changed(public_route_integration), state_in)

        mocked_plan.assert_not_called()
        assert "config" not in state_out.get_relation(public_route_integration.id).local_app_data

    def test_when_internal_integrations_conflict_skips_internal_route(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_route_integration: testing.Relation,
        internal_ingress_integration: testing.Relation,
        internal_route_integration: testing.Relation,
        django_secret: testing.Secret,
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
                internal_ingress_integration,
                internal_route_integration,
            ],
            secrets={django_secret, cache_secret},
            leader=True,
        )

        with (
            patch("charm.PebbleService.plan"),
            patch(
                "charm.UbuntuSSOCharm.migration_needed",
                new_callable=PropertyMock,
                return_value=False,
            ),
        ):
            state_out = ctx.run(ctx.on.relation_changed(internal_route_integration), state_in)

        assert "config" in state_out.get_relation(public_route_integration.id).local_app_data
        assert "config" not in state_out.get_relation(internal_route_integration.id).local_app_data

    def test_when_non_leader_unit_does_not_submit_routes(
        self,
        peer_integration: testing.PeerRelation,
        database_integration: testing.Relation,
        cache_integration: testing.Relation,
        cache_secret: testing.Secret,
        public_route_integration: testing.Relation,
        internal_route_integration: testing.Relation,
        django_secret: testing.Secret,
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
            secrets={django_secret, cache_secret},
            leader=False,
        )

        with patch("charm.PebbleService.plan"):
            state_out = ctx.run(ctx.on.relation_joined(public_route_integration), state_in)

        assert "config" not in state_out.get_relation(public_route_integration.id).local_app_data
        assert "config" not in state_out.get_relation(internal_route_integration.id).local_app_data

    def test_when_gates_unmet_skips_route_submission(
        self,
        peer_integration: testing.PeerRelation,
        public_route_integration: testing.Relation,
    ) -> None:
        ctx = testing.Context(UbuntuSSOCharm)
        container = testing.Container(WORKLOAD_CONTAINER, can_connect=True)
        state_in = testing.State(
            containers={container},
            relations=[peer_integration, public_route_integration],
            leader=True,
        )

        state_out = ctx.run(ctx.on.relation_joined(public_route_integration), state_in)

        assert "config" not in state_out.get_relation(public_route_integration.id).local_app_data
