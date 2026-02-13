# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from collections.abc import Sequence
from typing import ValuesView

from ops import Model, SecretNotFoundError


class Secrets:
    """An abstraction of the charm secret management."""

    def __init__(
        self, model: Model, *, labels: Sequence[str], content_keys: Sequence[str]
    ) -> None:
        self._model = model
        self._labels = labels
        self._content_keys = content_keys

    def __getitem__(self, label: str) -> dict[str, str] | None:
        if label not in self._labels:
            return None

        try:
            secret = self._model.get_secret(label=label)
        except SecretNotFoundError:
            return None

        return secret.get_content(refresh=True)

    def __setitem__(self, label: str, content: dict[str, str]) -> None:
        if label not in self._labels:
            raise ValueError(f"Invalid label: '{label}'. Valid labels are: {self._labels}.")

        try:
            secret = self._model.get_secret(label=label)
        except SecretNotFoundError:
            self._model.app.add_secret(content, label=label)
        else:
            secret.set_content(content)

    def values(self) -> ValuesView:
        secret_contents = {}
        for key, label in zip(self._content_keys, self._labels):
            try:
                secret = self._model.get_secret(label=label)
            except SecretNotFoundError:
                return ValuesView({})
            else:
                secret_contents[key] = secret.get_content(refresh=True)

        return secret_contents.values()

    @property
    def is_ready(self) -> bool:
        values = self.values()
        return all(values) if values else False
