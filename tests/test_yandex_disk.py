"""Unit and security regression tests for YandexDiskClient."""

import re
from unittest.mock import Mock, call

import pytest
import requests

from clients.yandex_disk import YandexDiskClient
from exceptions import ApiError


TEST_TOKEN = "unit-test-token"
TEST_CONTENT = b'{"ip":"203.0.113.10","city":"Example City"}'
UPLOAD_URL = "https://uploader42.disk.yandex.net/upload"


def make_response(status_code, data=None):
    """Create a controlled HTTP response."""

    response = Mock()
    response.status_code = status_code
    response.json.return_value = data

    return response


def make_upload_link():
    """Create a valid synthetic upload link response."""

    return make_response(
        200,
        {
            "href": UPLOAD_URL,
            "method": "PUT",
            "templated": False,
        },
    )


@pytest.fixture
def disk():
    """Create a client using a synthetic OAuth token."""

    return YandexDiskClient(TEST_TOKEN)


@pytest.fixture
def mock_api(disk, monkeypatch):
    """Replace authenticated API requests with a mock."""

    mocked_request = Mock()

    monkeypatch.setattr(
        disk,
        "_request",
        mocked_request,
    )

    return mocked_request


@pytest.fixture
def mock_put(monkeypatch):
    """Replace the upload request with a controlled mock."""

    mocked_put = Mock()

    def fake_put(session, url, **kwargs):
        assert session.trust_env is False
        assert session.verify is True

        return mocked_put(url, **kwargs)

    monkeypatch.setattr(
        requests.Session,
        "put",
        fake_put,
    )

    return mocked_put


# Upload URL validation


@pytest.mark.parametrize(
    "url",
    [
        "https://uploader42.disk.yandex.net/upload",
        "https://uploader1.dst.yandex.net/upload",
        "https://uploader42.disk.yandex.net:443/upload",
    ],
)
def test_allowed_upload_urls(disk, url):
    """Accept expected HTTPS upload destinations."""

    disk._validate_upload_url(url)


@pytest.mark.parametrize(
    "url",
    [
        None,
        "",
        "http://uploader42.disk.yandex.net/upload",
        "https://example.invalid/upload",
        "https://127.0.0.1/upload",
        "https://uploader42.disk.yandex.net.example.invalid/upload",
        "https://user@uploader42.disk.yandex.net/upload",
        "https://uploader42.disk.yandex.net:8443/upload",
        "https://uploader42.disk.yandex.net/upload#fragment",
        "https://uploader42.disk.yandex.net",
        "https://uploader42.disk.yandex.net/upload\n",
        "https://uploader42.disk.yandex.net\\upload",
        "https://uploader42.disk.yandex.net:bad/upload",
    ],
)
def test_rejected_upload_urls(disk, url):
    """Reject unexpected or malformed upload destinations."""

    with pytest.raises(ApiError):
        disk._validate_upload_url(url)


# Folder management


def test_create_folder_success(disk, mock_api):
    """Create the application folder."""

    mock_api.return_value = make_response(201)

    disk.create_folder()

    mock_api.assert_called_once_with(
        method="PUT",
        endpoint="resources",
        params={"path": disk.FOLDER_PATH},
    )


def test_existing_folder(disk, mock_api):
    """Verify an existing directory after HTTP 409."""

    mock_api.side_effect = [
        make_response(409),
        make_response(200, {"type": "dir"}),
    ]

    disk.create_folder()

    assert mock_api.call_args_list == [
        call(
            method="PUT",
            endpoint="resources",
            params={"path": disk.FOLDER_PATH},
        ),
        call(
            method="GET",
            endpoint="resources",
            params={
                "path": disk.FOLDER_PATH,
                "fields": "type",
            },
        ),
    ]


@pytest.mark.parametrize("status_code", [301, 401, 403, 500])
def test_folder_creation_error(disk, mock_api, status_code):
    """Reject unexpected folder creation responses."""

    mock_api.return_value = make_response(status_code)

    with pytest.raises(ApiError):
        disk.create_folder()

    assert mock_api.call_count == 1


@pytest.mark.parametrize("metadata", [{"type": "file"}, []])
def test_existing_resource_not_directory(
    disk,
    mock_api,
    metadata,
):
    """Reject resources that are not directories."""

    mock_api.side_effect = [
        make_response(409),
        make_response(200, metadata),
    ]

    with pytest.raises(ApiError, match="not a directory"):
        disk.create_folder()


def test_invalid_folder_metadata(disk, mock_api):
    """Reject malformed folder metadata."""

    response = make_response(200)
    response.json.side_effect = ValueError("Invalid JSON")

    mock_api.side_effect = [
        make_response(409),
        response,
    ]

    with pytest.raises(ApiError, match="invalid JSON"):
        disk.create_folder()


# Authenticated HTTP requests


def test_authenticated_request(disk, monkeypatch):
    """Verify authorization and secure request configuration."""

    mocked_request = Mock(
        return_value=make_response(201)
    )

    def fake_request(session, **kwargs):
        assert session.trust_env is False
        assert session.verify is True

        return mocked_request(**kwargs)

    monkeypatch.setattr(
        requests.Session,
        "request",
        fake_request,
    )

    disk.create_folder()

    mocked_request.assert_called_once_with(
        method="PUT",
        url="https://cloud-api.yandex.net/v1/disk/resources",
        headers={
            "Authorization": f"OAuth {TEST_TOKEN}",
            "Accept": "application/json",
        },
        params={"path": disk.FOLDER_PATH},
        timeout=disk.TIMEOUT,
        allow_redirects=False,
    )


@pytest.mark.parametrize(
    "error_type",
    [
        requests.exceptions.Timeout,
        requests.exceptions.ConnectionError,
        requests.exceptions.SSLError,
    ],
)
def test_authenticated_network_error(
    disk,
    monkeypatch,
    error_type,
):
    """Handle network errors without exposing credentials."""

    def fake_request(*args, **kwargs):
        raise error_type(TEST_TOKEN)

    monkeypatch.setattr(
        requests.Session,
        "request",
        fake_request,
    )

    with pytest.raises(ApiError) as error:
        disk.create_folder()

    assert str(error.value) == "Unable to connect to Yandex Disk."
    assert TEST_TOKEN not in str(error.value)


# Secure file upload


def test_upload_json_success(disk, mock_api, mock_put):
    """Upload data without forwarding the OAuth token."""

    mock_api.side_effect = [
        make_upload_link(),
        make_response(
            200,
            {
                "type": "file",
                "size": len(TEST_CONTENT),
            },
        ),
    ]

    mock_put.return_value = make_response(201)

    filename = disk.upload_json(TEST_CONTENT)

    assert re.fullmatch(
        r"ip_report_[0-9a-f]{32}\.json",
        filename,
    )

    remote_path = f"{disk.FOLDER_PATH}/{filename}"

    mock_put.assert_called_once_with(
        UPLOAD_URL,
        data=TEST_CONTENT,
        headers={"Content-Type": "application/json"},
        timeout=disk.TIMEOUT,
        allow_redirects=False,
    )

    assert mock_api.call_args_list == [
        call(
            method="GET",
            endpoint="resources/upload",
            params={
                "path": remote_path,
                "overwrite": "false",
            },
        ),
        call(
            method="GET",
            endpoint="resources",
            params={
                "path": remote_path,
                "fields": "type,size",
            },
        ),
    ]


@pytest.mark.parametrize(
    "content",
    [
        b"",
        "{}",
        b"x" * (64 * 1024 + 1),
    ],
)
def test_invalid_upload_content(
    disk,
    mock_api,
    mock_put,
    content,
):
    """Reject invalid content before making HTTP requests."""

    with pytest.raises(ApiError):
        disk.upload_json(content)

    mock_api.assert_not_called()
    mock_put.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {
            "href": UPLOAD_URL,
            "method": "POST",
            "templated": False,
        },
        {
            "href": UPLOAD_URL,
            "method": "PUT",
            "templated": True,
        },
        {
            "href": UPLOAD_URL,
            "method": "PUT",
        },
        {
            "href": "https://example.invalid/upload",
            "method": "PUT",
            "templated": False,
        },
    ],
)
def test_invalid_upload_link(
    disk,
    mock_api,
    mock_put,
    payload,
):
    """Prevent uploads to unexpected destinations."""

    mock_api.return_value = make_response(200, payload)

    with pytest.raises(ApiError):
        disk.upload_json(TEST_CONTENT)

    mock_put.assert_not_called()


@pytest.mark.parametrize("status_code", [302, 403, 500])
def test_upload_http_error(
    disk,
    mock_api,
    mock_put,
    status_code,
):
    """Reject unsuccessful upload responses."""

    mock_api.return_value = make_upload_link()
    mock_put.return_value = make_response(status_code)

    with pytest.raises(ApiError, match="File upload failed"):
        disk.upload_json(TEST_CONTENT)

    assert mock_api.call_count == 1
    assert mock_put.call_count == 1


# Post-upload verification


@pytest.mark.parametrize(
    "metadata",
    [
        {"type": "dir", "size": 10},
        {"type": "file", "size": 999},
    ],
)
def test_invalid_file_metadata(disk, mock_api, metadata):
    """Reject unexpected resource types and file sizes."""

    mock_api.return_value = make_response(200, metadata)

    with pytest.raises(ApiError, match="validation failed"):
        disk._verify_upload(
            "disk:/IP-Detector/test.json",
            expected_size=10,
        )


def test_upload_verification_retry(
    disk,
    mock_api,
    monkeypatch,
):
    """Retry verification when a file is not yet available."""

    mocked_sleep = Mock()

    monkeypatch.setattr(
        "clients.yandex_disk.time.sleep",
        mocked_sleep,
    )

    mock_api.side_effect = [
        make_response(404),
        make_response(
            200,
            {"type": "file", "size": 10},
        ),
    ]

    disk._verify_upload(
        "disk:/IP-Detector/test.json",
        expected_size=10,
    )

    assert mock_api.call_count == 2
    mocked_sleep.assert_called_once_with(2)


def test_upload_verification_exhausted(
    disk,
    mock_api,
    monkeypatch,
):
    """Stop verification after the configured retry limit."""

    mocked_sleep = Mock()

    monkeypatch.setattr(
        "clients.yandex_disk.time.sleep",
        mocked_sleep,
    )

    mock_api.return_value = make_response(404)

    with pytest.raises(ApiError, match="could not be verified"):
        disk._verify_upload(
            "disk:/IP-Detector/test.json",
            expected_size=10,
        )

    assert mock_api.call_count == 5
    assert mocked_sleep.call_count == 4


# Additional error handling and coverage tests


def test_existing_folder_verification_http_error(disk, mock_api):
    """Reject unsuccessful existing folder verification."""

    mock_api.side_effect = [
        make_response(409),
        make_response(403),
    ]

    with pytest.raises(ApiError):
        disk.create_folder()

    assert mock_api.call_count == 2


def test_upload_link_http_error(disk, mock_api, mock_put):
    """Stop processing when an upload link cannot be obtained."""

    mock_api.return_value = make_response(503)

    with pytest.raises(ApiError):
        disk.upload_json(TEST_CONTENT)

    assert mock_api.call_count == 1
    mock_put.assert_not_called()


def test_upload_link_invalid_json(disk, mock_api, mock_put):
    """Reject malformed upload link responses."""

    response = make_response(200)
    response.json.side_effect = ValueError("Invalid JSON")

    mock_api.return_value = response

    with pytest.raises(ApiError):
        disk.upload_json(TEST_CONTENT)

    assert mock_api.call_count == 1
    mock_put.assert_not_called()


def test_verification_invalid_json(disk, mock_api):
    """Reject malformed uploaded file metadata."""

    response = make_response(200)
    response.json.side_effect = ValueError("Invalid JSON")

    mock_api.return_value = response

    with pytest.raises(ApiError):
        disk._verify_upload(
            "disk:/IP-Detector/test.json",
            expected_size=10,
        )

    assert mock_api.call_count == 1


def test_verification_http_error(disk, mock_api, monkeypatch):
    """Stop verification on unexpected HTTP errors."""

    mocked_sleep = Mock()

    monkeypatch.setattr(
        "clients.yandex_disk.time.sleep",
        mocked_sleep,
    )

    mock_api.return_value = make_response(500)

    with pytest.raises(ApiError):
        disk._verify_upload(
            "disk:/IP-Detector/test.json",
            expected_size=10,
        )

    assert mock_api.call_count == 1
    mocked_sleep.assert_not_called()


@pytest.mark.parametrize(
    "error_type",
    [
        requests.exceptions.Timeout,
        requests.exceptions.ConnectionError,
        requests.exceptions.SSLError,
    ],
)
def test_upload_network_failure(
    disk,
    mock_api,
    mock_put,
    error_type,
):
    """Handle upload failures without exposing sensitive data."""

    mock_api.return_value = make_upload_link()

    mock_put.side_effect = error_type(
        f"Sensitive details: {TEST_TOKEN}"
    )

    with pytest.raises(ApiError) as error:
        disk.upload_json(TEST_CONTENT)

    assert TEST_TOKEN not in str(error.value)
    assert "Sensitive details:" not in str(error.value)

    assert mock_api.call_count == 1
    assert mock_put.call_count == 1
