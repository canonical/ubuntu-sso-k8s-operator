# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from typing import Mapping, Protocol, TypeAlias, Union

from constants import UBUNTU_SSO_SERVER_HTTP_PORT

EnvVars: TypeAlias = Mapping[str, Union[str, bool]]

DEFAULT_CONTAINER_ENV = {
    "DJANGO_SETTINGS_MODULE": "django_project.settings_devel",
    "PYTHONPATH": "/app:/app/src",
    "SSO_LOGS_DIR": "/app/logs",
    "SSO_ROOT_URL": f"http://0.0.0.0:{UBUNTU_SSO_SERVER_HTTP_PORT}",
}


class EnvVarConvertible(Protocol):
    """An interface enforcing the contribution to workload service environment variables."""

    def to_env_vars(self) -> EnvVars:
        pass
