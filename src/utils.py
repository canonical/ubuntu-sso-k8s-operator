# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import datetime
from functools import wraps
from typing import TYPE_CHECKING, Any, Callable, Optional, TypeVar

from ops import CharmBase

from constants import (
    CACHE_INTEGRATION_NAME,
    DATABASE_INTEGRATION_NAME,
    INTERNAL_INGRESS_INTEGRATION_NAME,
    PEER_INTEGRATION_NAME,
    PUBLIC_INGRESS_INTEGRATION_NAME,
    VALID_DB_SSLMODES,
    WORKLOAD_CONTAINER,
)

if TYPE_CHECKING:
    from charm import UbuntuSSOCharm

CharmEventHandler = TypeVar("CharmEventHandler", bound=Callable[..., Any])
CharmType = TypeVar("CharmType", bound=CharmBase)
Condition = Callable[[CharmType], bool]


def leader_unit(func: CharmEventHandler) -> CharmEventHandler:
    """A decorator, applied to any event hook handler, to validate juju unit leadership."""

    @wraps(func)
    def wrapper(charm: CharmBase, *args: Any, **kwargs: Any) -> Optional[Any]:
        if not charm.unit.is_leader():
            return None

        return func(charm, *args, **kwargs)

    return wrapper  # type: ignore[return-value]


def integration_existence(integration_name: str) -> Condition:
    """A factory of integration existence condition."""

    def wrapped(charm: CharmBase) -> bool:
        return bool(charm.model.relations[integration_name])

    return wrapped


peer_integration_exists = integration_existence(PEER_INTEGRATION_NAME)
database_integration_exists = integration_existence(DATABASE_INTEGRATION_NAME)
cache_integration_exists = integration_existence(CACHE_INTEGRATION_NAME)
public_ingress_integration_exists = integration_existence(PUBLIC_INGRESS_INTEGRATION_NAME)
internal_ingress_integration_exists = integration_existence(INTERNAL_INGRESS_INTEGRATION_NAME)


def container_connectivity(charm: CharmBase) -> bool:
    return charm.unit.get_container(WORKLOAD_CONTAINER).can_connect()


def secrets_is_ready(charm: "UbuntuSSOCharm") -> bool:
    return charm.django_secret.is_ready


def database_resource_is_created(charm: "UbuntuSSOCharm") -> bool:
    return charm.database_requirer.is_resource_created()


def migration_is_ready(charm: "UbuntuSSOCharm") -> bool:
    return not charm.migration_needed


def db_sslmode_is_valid(charm: "UbuntuSSOCharm") -> bool:
    db_sslmode = charm.config.get("db_sslmode")
    return not db_sslmode or db_sslmode in VALID_DB_SSLMODES


NOOP_CONDITIONS: tuple[Condition, ...] = (
    peer_integration_exists,
    database_integration_exists,
    database_resource_is_created,
    secrets_is_ready,
    public_ingress_integration_exists,
    db_sslmode_is_valid,
)

# Condition failure causes early return with corresponding event deferred
EVENT_DEFER_CONDITIONS: tuple[Condition, ...] = (container_connectivity,)


def utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
