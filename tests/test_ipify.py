"""Unit and security regression tests for IpifyClient."""

import json
from unittest.mock import MagicMock, Mock

import pytest
import requests

from clients.http_utils import MAX_RESPONSE_SIZE
from clients.ipify import IpifyClient
from exceptions import ApiError


@pytest.fixture
def client():
    """Create an ipify client."""

    return IpifyClient()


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


def test_get_public_ip_success(client, mock_get):
    """Retrieve and validate a public IPv4 address."""

    response = make_response(
        200,
        b'{"ip":"8.8.8.8"}',
    )

    mock_get.return_value = response

    assert client.get_public_ip() == "8.8.8.8"

    mock_get.assert_called_once_with(
        client.BASE_URL,
        params={"format": "json"},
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
    "status_code",
    [301, 403, 429, 500],
)
def test_http_error(client, mock_get, status_code):
    """Reject unsuccessful responses without reading their bodies."""

    response = make_response(status_code)

    mock_get.return_value = response

    with pytest.raises(
        ApiError,
        match=f"ipify returned HTTP {status_code}",
    ):
        client.get_public_ip()

    response.iter_content.assert_not_called()
    response.__exit__.assert_called_once()


def test_invalid_json(client, mock_get):
    """Reject malformed JSON responses."""

    mock_get.return_value = make_response(
        200,
        b"invalid-json",
    )

    with pytest.raises(ApiError, match="invalid JSON"):
        client.get_public_ip()


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"ip": None},
        {"ip": 12345},
    ],
)
def test_invalid_response_structure(
    client,
    mock_get,
    payload,
):
    """Reject unexpected JSON structures."""

    mock_get.return_value = make_response(
        200,
        json.dumps(payload).encode("utf-8"),
    )

    with pytest.raises(ApiError):
        client.get_public_ip()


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
def test_invalid_ip_address(client, mock_get, ip):
    """Reject invalid and non-public IPv4 addresses."""

    mock_get.return_value = make_response(
        200,
        json.dumps({"ip": ip}).encode("utf-8"),
    )

    with pytest.raises(ApiError):
        client.get_public_ip()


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
    """Handle request errors without leaking internal details."""

    sensitive_detail = "synthetic-sensitive-value"

    mock_get.side_effect = error_type(
        sensitive_detail
    )

    with pytest.raises(ApiError) as error:
        client.get_public_ip()

    assert str(error.value) == (
        "Unable to connect to ipify."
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
        client.get_public_ip()

    response.__exit__.assert_called_once()


def test_compressed_response(client, mock_get):
    """Reject unexpected compressed responses."""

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
        client.get_public_ip()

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
        client.get_public_ip()

    assert str(error.value) == (
        "Unable to read HTTP response."
    )

    assert "synthetic-sensitive-value" not in str(error.value)

    response.__exit__.assert_called_once()
