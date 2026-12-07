"""Unit and security regression tests for IpifyClient."""

from unittest.mock import Mock

import pytest
import requests

from clients.ipify import IpifyClient
from exceptions import ApiError


@pytest.fixture
def mock_get(monkeypatch):
    """Replace requests.get with a controlled mock."""

    mocked_request = Mock()
    monkeypatch.setattr(requests, "get", mocked_request)

    return mocked_request


def test_get_public_ip_success(mock_get):
    """Return a valid public IPv4 address."""

    response = Mock()
    response.status_code = 200
    response.json.return_value = {"ip": "8.8.8.8"}

    mock_get.return_value = response

    result = IpifyClient().get_public_ip()

    assert result == "8.8.8.8"

    mock_get.assert_called_once_with(
        IpifyClient.BASE_URL,
        params={"format": "json"},
        timeout=IpifyClient.TIMEOUT,
        allow_redirects=False,
    )


@pytest.mark.parametrize("status_code", [301, 403, 429, 500])
def test_http_error(mock_get, status_code):
    """Reject unexpected HTTP status codes."""

    mock_get.return_value.status_code = status_code

    with pytest.raises(ApiError, match=f"HTTP {status_code}"):
        IpifyClient().get_public_ip()


def test_invalid_json(mock_get):
    """Reject malformed JSON responses."""

    mock_get.return_value.status_code = 200
    mock_get.return_value.json.side_effect = ValueError("Invalid JSON")

    with pytest.raises(ApiError, match="invalid JSON"):
        IpifyClient().get_public_ip()


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"ip": None},
        {"ip": 12345},
    ],
)
def test_invalid_response_structure(mock_get, payload):
    """Reject missing fields and unexpected data types."""

    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = payload

    with pytest.raises(ApiError):
        IpifyClient().get_public_ip()


@pytest.mark.parametrize(
    "ip",
    [
        "192.168.1.1",
        "10.0.0.1",
        "127.0.0.1",
        "169.254.1.1",
        "224.0.0.1",
        "203.0.113.10",
        "999.999.999.999",
        "2001:db8::1",
    ],
)
def test_invalid_ip_address(mock_get, ip):
    """Reject invalid, non-public, and unsupported IP addresses."""

    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = {"ip": ip}

    with pytest.raises(ApiError):
        IpifyClient().get_public_ip()


@pytest.mark.parametrize(
    "error_type",
    [
        requests.exceptions.Timeout,
        requests.exceptions.ConnectionError,
        requests.exceptions.SSLError,
    ],
)
def test_network_error(mock_get, error_type):
    """Handle network errors without leaking raw details."""

    mock_get.side_effect = error_type("Synthetic sensitive details")

    with pytest.raises(ApiError) as error:
        IpifyClient().get_public_ip()

    assert str(error.value) == "Unable to connect to ipify."
    assert "Synthetic sensitive details" not in str(error.value)
