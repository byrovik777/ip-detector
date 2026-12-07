"""Shared fixtures for the automated test suite."""

import pytest
import requests


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    """Prevent real HTTP requests during unit tests."""

    def deny_request(*args, **kwargs):
        pytest.fail(
            "Real HTTP requests are forbidden during unit tests."
        )

    monkeypatch.setattr(
        requests.sessions.Session,
        "request",
        deny_request,
    )
