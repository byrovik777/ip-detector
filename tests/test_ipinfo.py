"""Unit and security regression tests for IPInfoClient."""

from unittest.mock import Mock

import pytest
import requests

from clients.ipinfo import IPInfoClient
from exceptions import ApiError


@pytest.fixture
def mock_get(monkeypatch):
    """Replace requests.get with a controlled mock."""

    mocked_request = Mock()
    monkeypatch.setattr(requests, "get", mocked_request)

    return mocked_request


def test_get_geo_info_success(mock_get):
    """Return only the required geographic information."""

    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = {
        "ip": "8.8.8.8",
        "city": "Example City",
        "country": "US",
        "hostname": "example.com",
        "loc": "0.0,0.0",
    }

    result = IPInfoClient().get_geo_info("8.8.8.8")

    assert result == {"city": "Example City"}

    mock_get.assert_called_once_with(
        "https://ipinfo.io/8.8.8.8/json",
        headers={"Accept": "application/json"},
        timeout=IPInfoClient.TIMEOUT,
        allow_redirects=False,
    )


@pytest.mark.parametrize(
    "ip",
    [
        None,
        12345,
        "invalid-ip",
        "192.168.1.1",
        "127.0.0.1",
        "224.0.0.1",
        "203.0.113.10",
        "2001:db8::1",
    ],
)
def test_invalid_input_ip(mock_get, ip):
    """Reject invalid IP addresses before making HTTP requests."""

    with pytest.raises(ApiError):
        IPInfoClient().get_geo_info(ip)

    mock_get.assert_not_called()


@pytest.mark.parametrize("status_code", [301, 403, 500])
def test_http_error(mock_get, status_code):
    """Reject unexpected HTTP response codes."""

    mock_get.return_value.status_code = status_code

    with pytest.raises(ApiError, match=f"HTTP {status_code}"):
        IPInfoClient().get_geo_info("8.8.8.8")


def test_rate_limit(mock_get):
    """Handle API rate limiting."""

    mock_get.return_value.status_code = 429

    with pytest.raises(ApiError, match="rate limit exceeded"):
        IPInfoClient().get_geo_info("8.8.8.8")


def test_invalid_json(mock_get):
    """Reject malformed JSON responses."""

    mock_get.return_value.status_code = 200
    mock_get.return_value.json.side_effect = ValueError(
        "Invalid JSON"
    )

    with pytest.raises(ApiError, match="invalid JSON"):
        IPInfoClient().get_geo_info("8.8.8.8")


@pytest.mark.parametrize("payload", [[], None])
def test_invalid_response_structure(mock_get, payload):
    """Reject responses that are not dictionaries."""

    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = payload

    with pytest.raises(ApiError, match="response structure"):
        IPInfoClient().get_geo_info("8.8.8.8")


@pytest.mark.parametrize("response_ip", [None, "1.1.1.1"])
def test_unexpected_response_ip(mock_get, response_ip):
    """Reject responses containing an unexpected IP address."""

    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = {
        "ip": response_ip,
        "city": "Example City",
    }

    with pytest.raises(ApiError, match="unexpected IP address"):
        IPInfoClient().get_geo_info("8.8.8.8")


@pytest.mark.parametrize(
    "city",
    [
        None,
        12345,
        "",
        "   ",
        "A" * 201,
        "Example\nCity",
    ],
)
def test_invalid_city(mock_get, city):
    """Reject missing, oversized, or malformed city values."""

    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = {
        "ip": "8.8.8.8",
        "city": city,
    }

    with pytest.raises(ApiError, match="City information"):
        IPInfoClient().get_geo_info("8.8.8.8")


@pytest.mark.parametrize(
    "error_type",
    [
        requests.exceptions.Timeout,
        requests.exceptions.ConnectionError,
        requests.exceptions.SSLError,
    ],
)
def test_network_error(mock_get, error_type):
    """Handle network failures without exposing raw details."""

    mock_get.side_effect = error_type(
        "Synthetic sensitive details"
    )

    with pytest.raises(ApiError) as error:
        IPInfoClient().get_geo_info("8.8.8.8")

    assert str(error.value) == "Unable to connect to IPinfo."
    assert "Synthetic sensitive details" not in str(error.value)
