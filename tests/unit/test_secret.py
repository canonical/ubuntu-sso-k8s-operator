# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

from unittest.mock import MagicMock, create_autospec

import pytest
from ops import Model, SecretNotFoundError

from secret import Secrets


class TestSecrets:
    @pytest.fixture
    def labels(self) -> tuple[str]:
        return ("label",)

    @pytest.fixture
    def content_keys(self) -> tuple[str]:
        return ("content_key",)

    @pytest.fixture
    def mocked_model(self) -> MagicMock:
        return create_autospec(Model)

    @pytest.fixture
    def secrets(
        self,
        mocked_model: MagicMock,
        labels: tuple[str],
        content_keys: tuple[str],
    ) -> Secrets:
        return Secrets(mocked_model, labels=labels, content_keys=content_keys)

    def test_get(self, mocked_model: MagicMock, secrets: Secrets) -> None:
        mocked_secret = MagicMock()
        mocked_secret.get_content.return_value = {"content_key": "foo"}
        mocked_model.get_secret.return_value = mocked_secret

        content = secrets["label"]

        assert content == {"content_key": "foo"}
        mocked_model.get_secret.assert_called_once_with(label="label")
        mocked_secret.get_content.assert_called_once_with(refresh=True)

    def test_get_with_invalid_label(self, mocked_model: MagicMock, secrets: Secrets) -> None:
        content = secrets["invalid_label"]
        assert content is None
        mocked_model.get_secret.assert_not_called()

    def test_get_with_secret_not_found(self, mocked_model: MagicMock, secrets: Secrets) -> None:
        mocked_model.get_secret.side_effect = SecretNotFoundError()

        content = secrets["label"]
        assert content is None

    def test_set_when_secret_not_found(self, mocked_model: MagicMock, secrets: Secrets) -> None:
        mocked_model.get_secret.side_effect = SecretNotFoundError()
        content = {"content_key": "foo"}
        secrets["label"] = content

        mocked_model.app.add_secret.assert_called_once_with(content, label="label")

    def test_set_when_secret_exists(self, mocked_model: MagicMock, secrets: Secrets) -> None:
        mocked_secret = MagicMock()
        mocked_model.get_secret.return_value = mocked_secret

        content = {"content_key": "foo"}
        secrets["label"] = content

        mocked_model.app.add_secret.assert_not_called()
        mocked_secret.set_content.assert_called_once_with(content)

    def test_set_with_invalid_label(self, secrets: Secrets) -> None:
        with pytest.raises(ValueError):
            secrets["invalid-label"] = {"content_key": "foo"}

    def test_values(self, mocked_model: MagicMock, secrets: Secrets) -> None:
        mocked_secret = MagicMock()
        mocked_secret.get_content.return_value = {"content_key": "foo"}
        mocked_model.get_secret.return_value = mocked_secret

        actual = list(secrets.values())
        assert actual == [{"content_key": "foo"}]

    def test_values_without_secret_found(self, mocked_model: MagicMock, secrets: Secrets) -> None:
        mocked_model.get_secret.side_effect = SecretNotFoundError()

        actual = list(secrets.values())
        assert not actual

    def test_is_ready_when_all_secrets_are_present(
        self,
        mocked_model: MagicMock,
        secrets: Secrets,
    ) -> None:
        mocked_secret = MagicMock()
        mocked_secret.get_content.return_value = {"content_key": "foo"}
        mocked_model.get_secret.return_value = mocked_secret

        assert secrets.is_ready is True

    def test_is_ready_when_a_secret_content_is_empty(
        self,
        mocked_model: MagicMock,
        secrets: Secrets,
    ) -> None:
        mocked_secret = MagicMock()
        mocked_secret.get_content.return_value = {}
        mocked_model.get_secret.return_value = mocked_secret

        assert secrets.is_ready is False
