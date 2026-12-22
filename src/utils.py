# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import datetime
import logging
from functools import wraps
from typing import TYPE_CHECKING, Any, Callable, Optional, TypeVar

from dpcharmlibs.interfaces.errors import (
    DataInterfacesError,
    SecretError,
    SecretsUnavailableError,
)
from ops import CharmBase, ModelError
from pydantic import ValidationError

from constants import (
    CACHE_INTEGRATION_NAME,
    DATABASE_INTEGRATION_NAME,
    INTERNAL_INGRESS_INTEGRATION_NAME,
    INTERNAL_ROUTE_INTEGRATION_NAME,
    PEER_INTEGRATION_NAME,
    PUBLIC_INGRESS_INTEGRATION_NAME,
    PUBLIC_ROUTE_INTEGRATION_NAME,
    WORKLOAD_CONTAINER,
)

if TYPE_CHECKING:
    from charm import UbuntuSSOCharm

logger = logging.getLogger(__name__)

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
public_route_integration_exists = integration_existence(PUBLIC_ROUTE_INTEGRATION_NAME)
internal_ingress_integration_exists = integration_existence(INTERNAL_INGRESS_INTEGRATION_NAME)
internal_route_integration_exists = integration_existence(INTERNAL_ROUTE_INTEGRATION_NAME)


def public_endpoint_integration_exists(charm: CharmBase) -> bool:
    """Return whether either public-ingress or public-route is integrated."""
    return public_ingress_integration_exists(charm) or public_route_integration_exists(charm)


def no_conflicting_public_ingress(charm: CharmBase) -> bool:
    """Return True unless both public-ingress and public-route are integrated."""
    return not (
        public_ingress_integration_exists(charm) and public_route_integration_exists(charm)
    )


def no_conflicting_internal_ingress(charm: CharmBase) -> bool:
    """Return True unless both internal-ingress and internal-route are integrated."""
    return not (
        internal_ingress_integration_exists(charm) and internal_route_integration_exists(charm)
    )


def container_connectivity(charm: CharmBase) -> bool:
    return charm.unit.get_container(WORKLOAD_CONTAINER).can_connect()


def secrets_is_ready(charm: "UbuntuSSOCharm") -> bool:
    return charm.django_secret.is_ready


def database_resource_is_created(charm: "UbuntuSSOCharm") -> bool:
    return charm.database_requirer.is_resource_created()


def cache_resource_is_created(charm: "UbuntuSSOCharm") -> bool:
    if not (relations := charm.cache_requirer.relations):
        return False
    for rel in relations:
        try:
            model = charm.cache_requirer.interface.build_model(rel.id, component=rel.app)
            if not model.requests:
                return False
            if not all(
                charm.cache_requirer.is_resource_created(rel.id, req.request_id, model)
                for req in model.requests
                if req.request_id
            ):
                return False
        except (
            DataInterfacesError,
            ValidationError,
            SecretError,
            SecretsUnavailableError,
            ModelError,
        ) as err:
            logger.debug("Cache resource not ready for relation %s: %s", rel.id, err)
            return False
    return True


def migration_is_ready(charm: "UbuntuSSOCharm") -> bool:
    return not charm.migration_needed


def charm_config_is_valid(charm: "UbuntuSSOCharm") -> bool:
    return charm.charm_config.error is None


NOOP_CONDITIONS: tuple[Condition, ...] = (
    peer_integration_exists,
    database_integration_exists,
    database_resource_is_created,
    cache_integration_exists,
    cache_resource_is_created,
    secrets_is_ready,
    charm_config_is_valid,
    no_conflicting_public_ingress,
)

# Condition failure causes early return with corresponding event deferred
EVENT_DEFER_CONDITIONS: tuple[Condition, ...] = (container_connectivity,)


def utcnow() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
