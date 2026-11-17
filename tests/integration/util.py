# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging
import secrets
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Callable

import jubilant
import yaml
from tenacity import (
    RetryError,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

METADATA = yaml.safe_load(Path("./charmcraft.yaml").read_text())
OCI_IMAGE = METADATA["resources"]["oci-image"]["upstream-source"]
CACHE_APP = "cache"
CACHE_CHARM = "valkey"
DB_APP = "postgresql"
DB_CHARM = "postgresql-k8s"
UBUNTU_SSO_APP = "ubuntu-sso"
INGRESS_CONFIGURATOR_CHARM = "ingress-configurator"
PUBLIC_INGRESS_CONFIGURATOR_APP = "ingress-configurator-public"
INTERNAL_INGRESS_CONFIGURATOR_APP = "ingress-configurator-internal"
CA_APP = "ca"
CA_CHARM = "self-signed-certificates"
REQUIRED_ENV_VARS = ("GH_USERNAME", "GH_PASSWORD")

logger = logging.getLogger(__name__)

StatusPredicate = Callable[[jubilant.Status], bool]


def get_unit_data(juju: jubilant.Juju, unit_name: str) -> dict:
    stdout = juju.cli("show-unit", unit_name)
    cmd_output = yaml.safe_load(stdout)
    return cmd_output[unit_name]


def get_integration_data(
    juju: jubilant.Juju, app_name: str, integration_name: str, unit_num: int = 0
) -> dict | None:
    data = get_unit_data(juju, f"{app_name}/{unit_num}")
    return next(
        (
            integration
            for integration in data["relation-info"]
            if integration["endpoint"] == integration_name
        ),
        None,
    )


def get_unit_address(juju: jubilant.Juju, app_name: str, unit_num: int = 0) -> str:
    data = get_unit_data(juju, f"{app_name}/{unit_num}")
    return data["address"]


def get_app_integration_data(
    juju: jubilant.Juju,
    app_name: str,
    integration_name: str,
    unit_num: int = 0,
) -> dict | None:
    data = get_integration_data(juju, app_name, integration_name, unit_num)
    if not data:
        return None
    version = juju.cli("version", include_model=False).strip()
    if version.startswith("4."):
        related_units = data.get("related-units", {})
        remote_unit = next(
            (u for u in related_units if not u.startswith(f"{app_name}/")),
            None,
        )
        if remote_unit:
            remote_data = get_unit_data(juju, remote_unit)
            rel = next(
                (
                    r
                    for r in remote_data.get("relation-info", [])
                    if r["relation-id"] == data["relation-id"]
                ),
                None,
            )
            return rel["application-data"] if rel else None
    return data["application-data"]


def get_unit_integration_data(
    juju: jubilant.Juju,
    app_name: str,
    remote_app_name: str,
    integration_name: str,
) -> dict | None:
    data = get_integration_data(juju, app_name, integration_name)
    return data["related-units"][f"{remote_app_name}/0"]["data"] if data else None


def read_container_file(
    juju: jubilant.Juju,
    unit: str,
    path: str,
    container: str = UBUNTU_SSO_APP,
) -> str:
    """Read file content from a workload container."""
    temp_file = f"/tmp/pebble_pull_{secrets.token_hex(4)}"
    cmd = (
        f"PEBBLE_SOCKET=/charm/containers/{container}/pebble.socket "
        f"/charm/bin/pebble pull {path} {temp_file} && "
        f"cat {temp_file} && rm -f {temp_file}"
    )
    task = juju.exec(cmd, unit=unit)
    return task.stdout


@contextmanager
def remove_integration(
    juju: jubilant.Juju, remote_app_name: str, integration_name: str
) -> Generator[None, None, None]:
    juju.remove_relation(f"{UBUNTU_SSO_APP}:{integration_name}", remote_app_name)

    try:
        yield
    finally:
        try:
            for attempt in Retrying(
                retry=retry_if_exception_type(jubilant.CLIError),
                wait=wait_exponential(multiplier=2, min=1, max=30),
                stop=stop_after_attempt(10),
                reraise=True,
            ):
                with attempt:
                    juju.integrate(f"{UBUNTU_SSO_APP}:{integration_name}", remote_app_name)
        except RetryError:
            logger.error(
                "Failed to restore the integration: %s:%s - %s",
                UBUNTU_SSO_APP,
                integration_name,
                remote_app_name,
            )
            raise RuntimeError("Failed to restore integration")

        juju.wait(
            ready=lambda status: jubilant.all_active(status, UBUNTU_SSO_APP),
            timeout=5 * 60,
        )


def all_active(*apps: str) -> StatusPredicate:
    return lambda status: jubilant.all_active(status, *apps)


def all_blocked(*apps: str) -> StatusPredicate:
    return lambda status: jubilant.all_blocked(status, *apps)


def any_error(*apps: str) -> StatusPredicate:
    return lambda status: jubilant.any_error(status, *apps)


def is_active(app: str) -> StatusPredicate:
    return lambda status: status.apps[app].is_active


def is_blocked(app: str) -> StatusPredicate:
    return lambda status: status.apps[app].is_blocked


def unit_number(app: str, expected_num: int) -> StatusPredicate:
    return lambda status: len(status.apps[app].units) == expected_num


def and_(*predicates: StatusPredicate) -> StatusPredicate:
    return lambda status: all(predicate(status) for predicate in predicates)


def or_(*predicates: StatusPredicate) -> StatusPredicate:
    return lambda status: any(predicate(status) for predicate in predicates)
