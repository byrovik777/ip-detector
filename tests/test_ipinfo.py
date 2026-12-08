"""Unit and security regression tests for IPInfoClient."""

import json
from unittest.mock import MagicMock, Mock

import pytest
import requests

from clients.http_utils import MAX_RESPONSE_SIZE
from clients.ipinfo import IPInfoClient
from exceptions import ApiError

TEST_IP = "8.8.8.8"
TEST_CITY = "Example City"


@pytest.fixture
def client():
    """Create an IPinfo client."""

    return IPInfoClient()


@pytest.fixture
def mock_get(monkeypatch):
    """Replace HTTP GET requests with a controlled mock."""

    mocked_get = Mock()

    monkeypatch.setattr(
        requests.Session,
        "get",
        mocked_get,
    )

    return mocked_get


def make_response(status_code, body=b"", headers=None):
    """Create a mocked streaming HTTP response."""

    response = MagicMock(spec=requests.Response)

    response.status_code = status_code
    response.headers = headers or {}
    response.iter_content.return_value = iter([body])

    response.__enter__.return_value = response
    response.__exit__.return_value = False

    return response


def make_json_response(payload):
    """Create a successful JSON response."""

    return make_response(
        200,
        json.dumps(payload).encode("utf-8"),
    )


def test_get_geo_info_success(client, mock_get):
    """Retrieve validated city information."""

    response = make_json_response(
        {
            "ip": TEST_IP,
            "city": TEST_CITY,
            "region": "Synthetic Region",
            "country": "US",
            "org": "Synthetic Organization",
        }
    )

    mock_get.return_value = response

    result = client.get_geo_info(TEST_IP)

    assert result == {
        "city": TEST_CITY,
    }

    mock_get.assert_called_once_with(
        f"{client.BASE_URL}/{TEST_IP}/json",
        headers={
            "Accept": "application/json",
            "Accept-Encoding": "identity",
        },
        timeout=client.TIMEOUT,
        allow_redirects=False,
        stream=True,
    )

    response.iter_content.assert_called_once()
    response.__exit__.assert_called_once()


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
def test_invalid_input_ip(client, mock_get, ip):
    """Reject invalid IP addresses before making HTTP requests."""

    with pytest.raises(ApiError):
        client.get_geo_info(ip)

    mock_get.assert_not_called()


@pytest.mark.parametrize(
    "status_code",
    [301, 403, 500],
)
def test_http_error(client, mock_get, status_code):
    """Reject unsuccessful responses without reading their bodies."""

    response = make_response(status_code)

    mock_get.return_value = response

    with pytest.raises(
        ApiError,
        match=f"IPinfo returned HTTP {status_code}",
    ):
        client.get_geo_info(TEST_IP)

    response.iter_content.assert_not_called()
    response.__exit__.assert_called_once()


def test_rate_limit(client, mock_get):
    """Handle IPinfo API rate limiting."""

    response = make_response(429)

    mock_get.return_value = response

    with pytest.raises(
        ApiError,
        match="rate limit exceeded",
    ):
        client.get_geo_info(TEST_IP)

    response.iter_content.assert_not_called()
    response.__exit__.assert_called_once()


def test_invalid_json(client, mock_get):
    """Reject malformed JSON responses."""

    mock_get.return_value = make_response(
        200,
        b"invalid-json",
    )

    with pytest.raises(
        ApiError,
        match="invalid JSON",
    ):
        client.get_geo_info(TEST_IP)


@pytest.mark.parametrize(
    "payload",
    [
        [],
        None,
    ],
)
def test_invalid_response_structure(
    client,
    mock_get,
    payload,
):
    """Reject unexpected response structures."""

    mock_get.return_value = make_json_response(payload)

    with pytest.raises(
        ApiError,
        match="Unexpected IPinfo response structure",
    ):
        client.get_geo_info(TEST_IP)


@pytest.mark.parametrize(
    "response_ip",
    [
        None,
        "1.1.1.1",
    ],
)
def test_unexpected_response_ip(
    client,
    mock_get,
    response_ip,
):
    """Reject responses containing an unexpected IP address."""

    mock_get.return_value = make_json_response(
        {
            "ip": response_ip,
            "city": TEST_CITY,
        }
    )

    with pytest.raises(
        ApiError,
        match="unexpected IP address",
    ):
        client.get_geo_info(TEST_IP)


@pytest.mark.parametrize(
    "city",
    [
        None,
        12345,
        "",
        "   ",
        "x" * 201,
        "Example\nCity",
    ],
)
def test_invalid_city(client, mock_get, city):
    """Reject missing, oversized, or invalid city information."""

    mock_get.return_value = make_json_response(
        {
            "ip": TEST_IP,
            "city": city,
        }
    )

    with pytest.raises(ApiError):
        client.get_geo_info(TEST_IP)


@pytest.mark.parametrize(
    "error_type",
    [
        requests.exceptions.Timeout,
        requests.exceptions.ConnectionError,
        requests.exceptions.SSLError,
    ],
)
def test_network_error(
    client,
    mock_get,
    error_type,
):
    """Handle network errors without leaking internal details."""

    sensitive_detail = "synthetic-sensitive-value"

    mock_get.side_effect = error_type(
        sensitive_detail
    )

    with pytest.raises(ApiError) as error:
        client.get_geo_info(TEST_IP)

    assert str(error.value) == (
        "Unable to connect to IPinfo."
    )

    assert sensitive_detail not in str(error.value)


def test_oversized_response(client, mock_get):
    """Reject oversized responses and release resources."""

    response = make_response(
        200,
        b"x" * (MAX_RESPONSE_SIZE + 1),
    )

    mock_get.return_value = response

    with pytest.raises(
        ApiError,
        match="exceeds the size limit",
    ):
        client.get_geo_info(TEST_IP)

    response.__exit__.assert_called_once()


def test_compressed_response(client, mock_get):
    """Reject unexpected compressed HTTP responses."""

    response = make_response(
        200,
        b"synthetic-compressed-content",
        headers={
            "Content-Encoding": "gzip",
        },
    )

    mock_get.return_value = response

    with pytest.raises(
        ApiError,
        match="Unsupported HTTP response content encoding",
    ):
        client.get_geo_info(TEST_IP)

    response.iter_content.assert_not_called()
    response.__exit__.assert_called_once()


def test_streaming_error(client, mock_get):
    """Handle response streaming errors safely."""

    response = make_response(200)

    response.iter_content.side_effect = (
        requests.exceptions.ConnectionError(
            "synthetic-sensitive-value"
        )
    )

    mock_get.return_value = response

    with pytest.raises(ApiError) as error:
        client.get_geo_info(TEST_IP)

    assert str(error.value) == (
        "Unable to read HTTP response."
    )

    assert "synthetic-sensitive-value" not in str(error.value)

    response.__exit__.assert_called_once()
