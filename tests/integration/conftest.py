# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""Pytest fixtures for integration tests."""

import functools
import logging
import os
import subprocess
from pathlib import Path
from typing import Any, Callable, Generator

import jubilant
import pytest
import requests

from tests.integration.util import (
    OCI_IMAGE,
    REQUIRED_ENV_VARS,
    UBUNTU_SSO_APP,
    get_app_integration_data,
)

logger = logging.getLogger(__name__)


def pytest_sessionstart(session: pytest.Session) -> None:
    missing = [name for name in REQUIRED_ENV_VARS if not os.getenv(name)]
    if missing:
        raise pytest.UsageError(
            "Missing required environment variables for integration tests: "
            + ", ".join(missing)
            + ". Please set them before running tests."
        )


@pytest.fixture(scope="session", autouse=True)
def image_yaml(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path, Any, None]:
    """Generate an image.yaml file in order to authenticate with the private registry."""
    temp_dir = tmp_path_factory.mktemp("image")
    image_file = temp_dir / "image.yaml"
    image_file.write_text(
        "\n".join([
            f"registrypath: {OCI_IMAGE}",
            f"username: {os.environ['GH_USERNAME']}",
            f"password: {os.environ['GH_PASSWORD']}",
            "",
        ]),
        encoding="utf-8",
    )
    os.chmod(image_file, 0o600)

    yield image_file

    if image_file.exists():
        image_file.unlink()


@pytest.fixture(scope="session")
def ubuntu_sso_charm() -> Path:
    if charm := os.getenv("CHARM_PATH"):
        return Path(charm)

    if local_charm := next(Path(".").glob("ubuntu-sso*.charm"), None):
        return local_charm.resolve()

    logger.info("Building Ubuntu SSO charm locally")
    try:
        subprocess.run(["charmcraft", "pack"], check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Ubuntu SSO charm build failed: {e}") from e

    if local_charm := next(Path(".").glob("ubuntu-sso*.charm"), None):
        return Path(local_charm.resolve())
    else:
        raise FileNotFoundError("Ubuntu SSO charm artifact not found")


@pytest.fixture
def app_integration_data(juju: jubilant.Juju) -> Callable:
    return functools.partial(get_app_integration_data, juju)


@pytest.fixture
def public_ingress_integration_data(app_integration_data: Callable) -> dict | None:
    return app_integration_data(UBUNTU_SSO_APP, "public-ingress")


@pytest.fixture
def internal_ingress_integration_data(app_integration_data: Callable) -> dict | None:
    return app_integration_data(UBUNTU_SSO_APP, "internal-ingress")


@pytest.fixture
def cache_integration_data(app_integration_data: Callable) -> dict | None:
    return app_integration_data(UBUNTU_SSO_APP, "cache")


@pytest.fixture
def http_client() -> Generator[requests.Session, None, None]:
    with requests.Session() as client:
        client.verify = False
        yield client
