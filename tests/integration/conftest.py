# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

import functools
import logging
import os
import secrets
import subprocess
from contextlib import suppress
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
    juju_model_factory,
)

logger = logging.getLogger(__name__)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--model",
        action="store",
        default=None,
        help="The model to run the tests on.",
    )
    parser.addoption(
        "--charm-file",
        action="store",
        default=None,
        help="Path to the built charm file.",
    )
    parser.addoption(
        "--kube-config",
        action="store",
        default="~/.kube/config",
        help="Path to the Kubernetes config file.",
    )
    parser.addoption(
        "--no-deploy",
        "--no-setup",
        action="store_true",
        default=False,
        help='Skip tests marked with "setup".',
    )
    parser.addoption(
        "--keep-models",
        "--no-teardown",
        action="store_true",
        default=False,
        help='Skip tests marked with "teardown".',
    )


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "setup: tests that setup some parts of the environment.")
    config.addinivalue_line(
        "markers", "teardown: tests that tear down some parts of the environment."
    )
    config.addinivalue_line("markers", "upgrade:  charm upgrade related test cases.")


def pytest_sessionstart(session: pytest.Session) -> None:
    missing = [name for name in REQUIRED_ENV_VARS if not os.getenv(name)]
    if "GH_PASSWORD" in missing and os.getenv("PAT_TOKEN"):
        missing.remove("GH_PASSWORD")
    if missing:
        raise pytest.UsageError(
            "Missing required environment variables for integration tests: "
            + ", ".join(missing)
            + ". Please set them before running tests."
        )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    skip_setup = pytest.mark.skip(reason="--no-setup provided.")
    skip_teardown = pytest.mark.skip(reason="--no-teardown provided.")

    for item in items:
        if config.getoption("--no-setup") and "setup" in item.keywords:
            item.add_marker(skip_setup)
        if config.getoption("--no-teardown") and "teardown" in item.keywords:
            item.add_marker(skip_teardown)


@pytest.fixture(scope="session", autouse=True)
def image_yaml(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path, Any, None]:
    """Generate an image.yaml file in order to authenticate with the private registry."""
    temp_dir = tmp_path_factory.mktemp("image")
    image_file = temp_dir / "image.yaml"
    password = os.environ.get("GH_PASSWORD") or os.environ.get("PAT_TOKEN")
    if not password:
        raise pytest.UsageError("Neither GH_PASSWORD nor PAT_TOKEN environment variable is set.")
    image_file.write_text(
        "\n".join([
            f"registrypath: {OCI_IMAGE}",
            f"username: {os.environ['GH_USERNAME']}",
            f"password: {password}",
            "",
        ]),
        encoding="utf-8",
    )
    os.chmod(image_file, 0o600)

    yield image_file

    if image_file.exists():
        image_file.unlink()


@pytest.fixture(scope="session")
def juju(request: pytest.FixtureRequest) -> Generator[jubilant.Juju, None, None]:
    if not (model_name := request.config.getoption("--model")):
        model_name = f"test-ubuntu-sso-{secrets.token_hex(4)}"

    juju_ = juju_model_factory(model_name)
    juju_.wait_timeout = 10 * 60

    yield juju_

    if request.session.testsfailed:
        log = juju_.debug_log(limit=1000)
        print(log, end="")

    no_teardown = bool(request.config.getoption("--no-teardown"))
    keep_model = no_teardown or request.session.testsfailed > 0
    if not keep_model:
        with suppress(jubilant.CLIError):
            juju_.destroy_model(model_name, destroy_storage=True, force=True, timeout=10 * 60)


@pytest.fixture(scope="session")
def ubuntu_sso_charm(request: pytest.FixtureRequest) -> Path:
    if charm := request.config.getoption("--charm-file") or os.getenv("CHARM_PATH"):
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
