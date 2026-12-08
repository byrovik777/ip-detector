"""Secure configuration management for the application."""

import os
import warnings
from getpass import GetPassWarning, getpass

from exceptions import ConfigurationError

# Environment variable name only; contains no secret value.
TOKEN_ENV_VAR = "YANDEX_DISK_TOKEN"  # nosec B105


def get_yandex_token() -> str:
    """Retrieve the OAuth token without storing it on disk."""

    token = os.environ.get(TOKEN_ENV_VAR)

    if token is None:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", GetPassWarning)
                token = getpass("Enter Yandex Disk OAuth token: ")
        except (EOFError, GetPassWarning):
            raise ConfigurationError(
                "Secure token input was unavailable or cancelled."
            ) from None

    if not token:
        raise ConfigurationError("Yandex Disk OAuth token is missing.")

    if not token.isascii() or any(
        char.isspace() or not char.isprintable() for char in token
    ):
        raise ConfigurationError("Invalid OAuth token format.")

    return token
