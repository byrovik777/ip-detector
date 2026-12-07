"""Unit and security regression tests for secret management."""

import warnings
from getpass import GetPassWarning
from unittest.mock import Mock

import pytest

import config
from exceptions import ConfigurationError


@pytest.fixture
def mock_prompt(monkeypatch):
    """Isolate token input from the real environment."""

    monkeypatch.delenv(
        config.TOKEN_ENV_VAR,
        raising=False,
    )

    mocked_prompt = Mock(return_value="test-token-12345")

    monkeypatch.setattr(
        config,
        "getpass",
        mocked_prompt,
    )

    return mocked_prompt


def test_token_from_environment(monkeypatch, mock_prompt):
    """Prefer the environment variable over interactive input."""

    monkeypatch.setenv(
        config.TOKEN_ENV_VAR,
        "test-token-env",
    )

    result = config.get_yandex_token()

    assert result == "test-token-env"
    mock_prompt.assert_not_called()


def test_token_from_secure_prompt(mock_prompt):
    """Retrieve a token through the secure input mechanism."""

    result = config.get_yandex_token()

    assert result == "test-token-12345"

    mock_prompt.assert_called_once_with(
        "Enter Yandex Disk OAuth token: "
    )


def test_empty_environment_token(monkeypatch, mock_prompt):
    """Reject an explicitly configured empty token."""

    monkeypatch.setenv(config.TOKEN_ENV_VAR, "")

    with pytest.raises(ConfigurationError, match="missing"):
        config.get_yandex_token()

    mock_prompt.assert_not_called()


def test_empty_interactive_token(mock_prompt):
    """Reject empty interactive input."""

    mock_prompt.return_value = ""

    with pytest.raises(ConfigurationError, match="missing"):
        config.get_yandex_token()


@pytest.mark.parametrize(
    "invalid_token",
    [
        "test token",
        "test\ttoken",
        "test\ntoken",
        "test-токен",
        "test\x7ftoken",
    ],
)
def test_invalid_token_format(
    monkeypatch,
    mock_prompt,
    invalid_token,
):
    """Reject whitespace, control characters, and non-ASCII."""

    monkeypatch.setenv(
        config.TOKEN_ENV_VAR,
        invalid_token,
    )

    with pytest.raises(ConfigurationError) as error:
        config.get_yandex_token()

    assert str(error.value) == "Invalid OAuth token format."
    assert invalid_token not in str(error.value)

    mock_prompt.assert_not_called()


def test_secure_input_unavailable(mock_prompt):
    """Fail securely when hidden input cannot be guaranteed."""

    def insecure_input(*args, **kwargs):
        warnings.warn(
            "Hidden input is unavailable.",
            GetPassWarning,
        )

        return "test-token-12345"

    mock_prompt.side_effect = insecure_input

    with pytest.raises(
        ConfigurationError,
        match="Secure token input was unavailable",
    ):
        config.get_yandex_token()


def test_input_eof(mock_prompt):
    """Handle unavailable interactive input."""

    mock_prompt.side_effect = EOFError

    with pytest.raises(
        ConfigurationError,
        match="Secure token input was unavailable",
    ):
        config.get_yandex_token()


def test_keyboard_interrupt(mock_prompt):
    """Allow the main function to handle user cancellation."""

    mock_prompt.side_effect = KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        config.get_yandex_token()
