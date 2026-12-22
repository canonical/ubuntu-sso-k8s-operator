# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import json
import logging
from pathlib import Path

import jubilant
import pytest
from tenacity import (
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from constants import CACHE_CA_CERT_PATH, CONFIG_FILE_PATH, DATABASE_CA_CERT_PATH
from tests.integration.util import (
    CA_APP,
    CA_CHARM,
    CACHE_APP,
    CACHE_CHARM,
    DB_APP,
    DB_CHARM,
    INGRESS_CONFIGURATOR_CHARM,
    INTERNAL_INGRESS_CONFIGURATOR_APP,
    PUBLIC_INGRESS_CONFIGURATOR_APP,
    UBUNTU_SSO_APP,
    all_active,
    and_,
    any_error,
    get_app_integration_data,
    is_active,
    is_blocked,
    read_container_file,
    remove_integration,
    unit_number,
)

logger = logging.getLogger(__name__)


@pytest.mark.juju_setup
def test_build_and_deploy(juju: jubilant.Juju, ubuntu_sso_charm: Path, image_yaml: Path) -> None:
    juju.deploy(
        charm=DB_CHARM,
        app=DB_APP,
        channel="14/stable",
        trust=True,
    )

    juju.deploy(
        charm=CA_CHARM,
        app=CA_APP,
        channel="1/stable",
        trust=True,
    )

    juju.deploy(
        charm=CACHE_CHARM,
        app=CACHE_APP,
        channel="9/stable",
        base="ubuntu@26.04",
        trust=True,
    )

    juju.deploy(
        charm=INGRESS_CONFIGURATOR_CHARM,
        app=PUBLIC_INGRESS_CONFIGURATOR_APP,
        channel="latest/stable",
        trust=True,
    )

    juju.deploy(
        charm=INGRESS_CONFIGURATOR_CHARM,
        app=INTERNAL_INGRESS_CONFIGURATOR_APP,
        channel="latest/stable",
        trust=True,
    )

    juju.deploy(
        charm=ubuntu_sso_charm,
        app=UBUNTU_SSO_APP,
        resources={"oci-image": str(image_yaml)},
        trust=True,
    )

    juju.integrate(f"{DB_APP}:certificates", f"{CA_APP}:certificates")
    juju.integrate(f"{CACHE_APP}:client-certificates", f"{CA_APP}:certificates")
    juju.wait(
        ready=all_active(DB_APP, CACHE_APP, CA_APP),
        error=any_error(DB_APP, CACHE_APP, CA_APP),
        timeout=5 * 60,
    )

    juju.integrate(UBUNTU_SSO_APP, f"{DB_APP}:database")
    juju.integrate(UBUNTU_SSO_APP, f"{CACHE_APP}:valkey-client")
    juju.integrate(
        f"{UBUNTU_SSO_APP}:public-ingress", f"{PUBLIC_INGRESS_CONFIGURATOR_APP}:ingress"
    )
    juju.integrate(
        f"{UBUNTU_SSO_APP}:internal-ingress", f"{INTERNAL_INGRESS_CONFIGURATOR_APP}:ingress"
    )

    juju.wait(
        ready=all_active(
            DB_APP,
            CA_APP,
            CACHE_APP,
            UBUNTU_SSO_APP,
        ),
        error=any_error(
            DB_APP,
            CA_APP,
            CACHE_APP,
            UBUNTU_SSO_APP,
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

    ca_content = read_container_file(juju, f"{UBUNTU_SSO_APP}/0", str(DATABASE_CA_CERT_PATH))
    assert ca_content.strip()

    settings_content = read_container_file(juju, f"{UBUNTU_SSO_APP}/0", str(CONFIG_FILE_PATH))
    assert "['sslmode'] = 'verify-ca'" in settings_content
    assert str(DATABASE_CA_CERT_PATH) in settings_content


def test_cache_integration(juju: jubilant.Juju, cache_integration_data: dict | None) -> None:
    assert cache_integration_data, "Cache integration data is empty."
    assert cache_integration_data.get("version") == "v1"
    requests_data = json.loads(cache_integration_data.get("requests", "[]"))
    assert requests_data, "Cache integration requests list is empty."
    endpoints = requests_data[0].get("endpoints")
    assert endpoints, "Endpoints not found in cache integration requests."

    ca_content = read_container_file(juju, f"{UBUNTU_SSO_APP}/0", str(CACHE_CA_CERT_PATH))
    assert ca_content.strip()

    settings_content = read_container_file(juju, f"{UBUNTU_SSO_APP}/0", str(CONFIG_FILE_PATH))
    assert "rediss://" in settings_content
    assert endpoints in settings_content
    assert "'ssl_cert_reqs': 'required'" in settings_content
    assert str(CACHE_CA_CERT_PATH) in settings_content


def test_invalid_charm_config(juju: jubilant.Juju) -> None:
    try:
        juju.config(UBUNTU_SSO_APP, {"log_level": "verbose"})

        # An invalid configuration is rejected by the charm itself, so the unit is
        # expected to block immediately without waiting for the workload.
        juju.wait(
            ready=is_blocked(UBUNTU_SSO_APP),
            timeout=5 * 60,
        )

        status = juju.status()
        message = status.apps[UBUNTU_SSO_APP].units[f"{UBUNTU_SSO_APP}/0"].workload_status.message
        assert "Invalid configuration" in message
        assert "log_level='verbose'" in message
    finally:
        juju.config(UBUNTU_SSO_APP, reset="log_level")
        juju.wait(
            ready=is_active(UBUNTU_SSO_APP),
            timeout=5 * 60,
        )


def test_scale_up(juju: jubilant.Juju) -> None:
    juju.cli("scale-application", UBUNTU_SSO_APP, "2")

    juju.wait(
        ready=and_(
            is_active(UBUNTU_SSO_APP),
            unit_number(app=UBUNTU_SSO_APP, expected_num=2),
        ),
        timeout=5 * 60,
    )

    ca_content = read_container_file(juju, f"{UBUNTU_SSO_APP}/1", str(DATABASE_CA_CERT_PATH))
    assert ca_content.strip()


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


def test_remove_public_route_integration(juju: jubilant.Juju) -> None:
    with remove_integration(juju, PUBLIC_INGRESS_CONFIGURATOR_APP, "public-ingress"):
        juju.wait(
            ready=is_blocked(UBUNTU_SSO_APP),
            timeout=5 * 60,
        )


def test_remove_internal_route_integration(juju: jubilant.Juju) -> None:
    with remove_integration(juju, INTERNAL_INGRESS_CONFIGURATOR_APP, "internal-ingress"):
        juju.wait(
            ready=is_active(UBUNTU_SSO_APP),
            timeout=5 * 60,
        )


def test_disable_database_tls(juju: jubilant.Juju) -> None:
    juju.remove_relation(f"{DB_APP}:certificates", f"{CA_APP}:certificates")

    for attempt in Retrying(
        retry=retry_if_exception_type(AssertionError),
        wait=wait_exponential(multiplier=2, min=1, max=10),
        stop=stop_after_attempt(15),
        reraise=True,
    ):
        with attempt:
            settings_content = read_container_file(
                juju, f"{UBUNTU_SSO_APP}/0", str(CONFIG_FILE_PATH)
            )
            assert "['sslmode'] = 'disable'" in settings_content


def test_scale_down(juju: jubilant.Juju) -> None:
    juju.cli("scale-application", UBUNTU_SSO_APP, "1")

    juju.wait(
        ready=and_(
            is_active(UBUNTU_SSO_APP),
            unit_number(app=UBUNTU_SSO_APP, expected_num=1),
        ),
        timeout=5 * 60,
    )


@pytest.mark.juju_teardown
def test_remove_application(juju: jubilant.Juju) -> None:
    juju.remove_application(UBUNTU_SSO_APP)
