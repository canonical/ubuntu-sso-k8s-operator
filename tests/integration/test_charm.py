# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import logging
from pathlib import Path

import jubilant
import pytest

from tests.integration.util import (
    CACHE_APP,
    CACHE_CHARM,
    DB_APP,
    DB_CHARM,
    INTERNAL_TRAEFIK_APP,
    PUBLIC_TRAEFIK_APP,
    TRAEFIK_CHARM,
    UBUNTU_SSO_APP,
    all_active,
    and_,
    any_error,
    get_app_integration_data,
    is_active,
    is_blocked,
    remove_integration,
    unit_number,
)

logger = logging.getLogger(__name__)


@pytest.mark.setup
def test_build_and_deploy(juju: jubilant.Juju, ubuntu_sso_charm: Path, image_yaml: Path) -> None:
    juju.deploy(
        charm=DB_CHARM,
        app=DB_APP,
        channel="14/stable",
        trust=True,
    )

    juju.deploy(
        charm=CACHE_CHARM,
        app=CACHE_APP,
        channel="latest/edge",
        trust=True,
    )

    juju.deploy(
        charm=TRAEFIK_CHARM,
        app=PUBLIC_TRAEFIK_APP,
        channel="latest/stable",
        config={"external_hostname": "sso.canonical.com"},
        trust=True,
    )

    juju.deploy(
        charm=TRAEFIK_CHARM,
        app=INTERNAL_TRAEFIK_APP,
        channel="latest/stable",
        config={"external_hostname": "admin.sso.internal"},
        trust=True,
    )

    juju.deploy(
        charm=ubuntu_sso_charm,
        app=UBUNTU_SSO_APP,
        resources={"oci-image": str(image_yaml)},
        trust=True,
    )

    juju.integrate(UBUNTU_SSO_APP, f"{DB_APP}:database")
    juju.integrate(UBUNTU_SSO_APP, f"{CACHE_APP}:redis")
    juju.integrate(f"{UBUNTU_SSO_APP}:public-ingress", f"{PUBLIC_TRAEFIK_APP}:ingress")
    juju.integrate(f"{UBUNTU_SSO_APP}:internal-ingress", f"{INTERNAL_TRAEFIK_APP}:ingress")

    juju.wait(
        ready=all_active(
            DB_APP,
            CACHE_APP,
            UBUNTU_SSO_APP,
            PUBLIC_TRAEFIK_APP,
            INTERNAL_TRAEFIK_APP,
        ),
        error=any_error(
            DB_APP,
            CACHE_APP,
            UBUNTU_SSO_APP,
            PUBLIC_TRAEFIK_APP,
            INTERNAL_TRAEFIK_APP,
        ),
        timeout=10 * 60,
    )


def test_database_integration(juju: jubilant.Juju) -> None:
    database_integration_data = get_app_integration_data(
        juju, app_name=UBUNTU_SSO_APP, integration_name="database"
    )
    assert database_integration_data, "Database integration data is empty."
    assert database_integration_data["endpoints"]
    assert database_integration_data["read-only-endpoints"]


def test_cache_integration(cache_integration_data: dict | None) -> None:
    assert cache_integration_data, "Cache integration data is empty."
    assert cache_integration_data["leader-host"]


def test_public_ingress_integration(public_ingress_integration_data: dict | None) -> None:
    assert public_ingress_integration_data, "Public ingress integration data is empty."
    assert "ingress" in public_ingress_integration_data
    assert "sso.canonical.com" in public_ingress_integration_data["ingress"]


def test_internal_ingress_integration(internal_ingress_integration_data: dict | None) -> None:
    assert internal_ingress_integration_data, "Internal ingress integration data is empty."
    assert "ingress" in internal_ingress_integration_data
    assert "admin.sso.internal" in internal_ingress_integration_data["ingress"]


def test_scale_up(juju: jubilant.Juju) -> None:
    juju.cli("scale-application", UBUNTU_SSO_APP, "2")

    juju.wait(
        ready=and_(
            is_active(UBUNTU_SSO_APP),
            unit_number(app=UBUNTU_SSO_APP, expected_num=2),
        ),
        timeout=5 * 60,
    )


def test_remove_database_integration(juju: jubilant.Juju) -> None:
    with remove_integration(juju, DB_APP, "database"):
        juju.wait(
            ready=is_blocked(UBUNTU_SSO_APP),
            timeout=5 * 60,
        )


def test_remove_cache_integration(juju: jubilant.Juju) -> None:
    with remove_integration(juju, CACHE_APP, "cache"):
        juju.wait(
            ready=is_blocked(UBUNTU_SSO_APP),
            timeout=5 * 60,
        )


def test_remove_public_ingress_integration(juju: jubilant.Juju) -> None:
    with remove_integration(juju, PUBLIC_TRAEFIK_APP, "public-ingress"):
        juju.wait(
            ready=is_blocked(UBUNTU_SSO_APP),
            timeout=5 * 60,
        )


def test_remove_internal_ingress_integration(juju: jubilant.Juju) -> None:
    with remove_integration(juju, INTERNAL_TRAEFIK_APP, "internal-ingress"):
        juju.wait(
            ready=is_active(UBUNTU_SSO_APP),
            timeout=5 * 60,
        )


def test_scale_down(juju: jubilant.Juju) -> None:
    juju.cli("scale-application", UBUNTU_SSO_APP, "1")

    juju.wait(
        ready=and_(
            is_active(UBUNTU_SSO_APP),
            unit_number(app=UBUNTU_SSO_APP, expected_num=1),
        ),
        timeout=5 * 60,
    )
