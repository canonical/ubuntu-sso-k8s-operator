# Copyright 2024 Canonical Ltd.
# See LICENSE file for licensing details.

from typing import Mapping, Protocol, TypeAlias, Union

EnvVars: TypeAlias = Mapping[str, Union[str, bool]]

DEFAULT_CONTAINER_ENV = {
    "DJANGO_SETTINGS_MODULE": "django_project.settings_devel",
    "PYTHONPATH": "/app:/app/src",
    "SSO_LOGS_DIR": "/app/logs",
    "SSO_ROOT_URL": "http://0.0.0.0:8000"
}


class EnvVarConvertible(Protocol):
    """An interface enforcing the contribution to workload service environment variables."""

    def to_env_vars(self) -> EnvVars:
        pass
