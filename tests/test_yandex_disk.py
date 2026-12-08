"""Unit and security regression tests for YandexDiskClient."""

import re
from hashlib import sha256
from unittest.mock import Mock, call

import pytest
import requests

from clients.http_utils import CHUNK_SIZE, MAX_RESPONSE_SIZE
from clients.yandex_disk import YandexDiskClient
from exceptions import ApiError

TEST_TOKEN = "unit-test-token"
TEST_CONTENT = b'{"ip":"203.0.113.10","city":"Example City"}'
TEST_SHA256 = sha256(TEST_CONTENT).hexdigest()
UPLOAD_URL = "https://uploader42.disk.yandex.net/upload"
TEST_REMOTE_PATH = "disk:/IP-Detector/test.json"

def make_response(
    status_code,
    data=None,
    body=b"",
    headers=None,
):
    """Create a mocked HTTP response."""

    response = Mock()
    response.status_code = status_code
    response.json.return_value = data
    response.headers = headers or {}
    response.iter_content.return_value = iter([body])

    return response

def make_upload_link():
    """Create a valid upload link response."""

    return make_response(
        200,
        {
            "href": UPLOAD_URL,
            "method": "PUT",
            "templated": False,
        },
    )

def make_metadata():
    """Return valid file metadata."""

    return {
        "type": "file",
        "size": len(TEST_CONTENT),
        "sha256": TEST_SHA256,
    }

def verify_test_upload(disk):
    """Verify metadata for the synthetic test content."""

    disk._verify_upload(
        remote_path=TEST_REMOTE_PATH,
        expected_size=len(TEST_CONTENT),
        expected_sha256=TEST_SHA256,
    )

@pytest.fixture
def disk():
    """Create a client using a synthetic token."""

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
def mock_transport(monkeypatch):
    """Replace the session HTTP transport."""

    mocked_request = Mock()

    def fake_request(session, **kwargs):
        assert session.trust_env is False
        assert session.verify is True

        return mocked_request(**kwargs)

    monkeypatch.setattr(
        requests.Session,
        "request",
        fake_request,
    )

    return mocked_request

@pytest.fixture
def mock_put(monkeypatch):
    """Replace file uploads with a controlled mock."""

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

@pytest.mark.parametrize(
    "url",
    [
        "https://uploader42.disk.yandex.net/upload",
        "https://uploader1.dst.yandex.net/upload",
        "https://uploader42.disk.yandex.net:443/upload",
    ],
)
def test_allowed_upload_urls(disk, url):
    """Accept trusted HTTPS upload destinations."""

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
    """Reject unexpected or invalid upload destinations."""

    with pytest.raises(ApiError):
        disk._validate_upload_url(url)

def test_create_folder_success(disk, mock_api):
    """Create the application directory."""

    mock_api.return_value = make_response(201)

    disk.create_folder()

    mock_api.assert_called_once_with(
        method="PUT",
        endpoint="resources",
        params={"path": disk.FOLDER_PATH},
    )

def test_existing_folder(disk, mock_api):
    """Verify an existing application directory."""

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

@pytest.mark.parametrize(
    "status_code",
    [301, 401, 403, 500],
)
def test_folder_creation_error(disk, mock_api, status_code):
    """Reject unsuccessful folder creation responses."""

    mock_api.return_value = make_response(status_code)

    with pytest.raises(ApiError):
        disk.create_folder()

    assert mock_api.call_count == 1

@pytest.mark.parametrize(
    "metadata",
    [{"type": "file"}, []],
)
def test_existing_resource_not_directory(disk, mock_api, metadata):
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

def test_authenticated_request(disk, mock_transport):
    """Verify authorization and secure request settings."""

    response = make_response(201)
    mock_transport.return_value = response

    disk.create_folder()

    mock_transport.assert_called_once_with(
        method="PUT",
        url="https://cloud-api.yandex.net/v1/disk/resources",
        headers={
            "Authorization": f"OAuth {TEST_TOKEN}",
            "Accept": "application/json",
            "Accept-Encoding": "identity",
        },
        params={"path": disk.FOLDER_PATH},
        timeout=disk.TIMEOUT,
        allow_redirects=False,
        stream=True,
    )

    response.iter_content.assert_not_called()
    response.close.assert_called_once()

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
    mock_transport,
    error_type,
):
    """Handle request failures without exposing credentials."""

    mock_transport.side_effect = error_type(TEST_TOKEN)

    with pytest.raises(ApiError) as error:
        disk.create_folder()

    assert str(error.value) == (
        "Unable to connect to Yandex Disk."
    )

    assert TEST_TOKEN not in str(error.value)

@pytest.mark.parametrize("status_code", [201, 202])
def test_upload_json_success(
    disk,
    mock_api,
    mock_put,
    status_code,
):
    """Upload JSON and verify its size and SHA-256."""

    mock_api.side_effect = [
        make_upload_link(),
        make_response(200, make_metadata()),
    ]

    response = make_response(status_code)
    mock_put.return_value = response

    filename = disk.upload_json(TEST_CONTENT)

    assert re.fullmatch(
        r"ip_report_[0-9a-f]{32}\.json",
        filename,
    )

    remote_path = f"{disk.FOLDER_PATH}/{filename}"

    mock_put.assert_called_once_with(
        UPLOAD_URL,
        data=TEST_CONTENT,
        headers={
            "Content-Type": "application/json",
            "Accept-Encoding": "identity",
        },
        timeout=disk.TIMEOUT,
        allow_redirects=False,
        stream=True,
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
                "fields": "type,size,sha256",
            },
        ),
    ]

    response.iter_content.assert_not_called()
    response.close.assert_called_once()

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
    """Reject invalid or oversized outgoing content."""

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
    """Reject invalid upload link metadata."""

    mock_api.return_value = make_response(200, payload)

    with pytest.raises(ApiError):
        disk.upload_json(TEST_CONTENT)

    mock_put.assert_not_called()

@pytest.mark.parametrize(
    "status_code",
    [302, 403, 500],
)
def test_upload_http_error(
    disk,
    mock_api,
    mock_put,
    status_code,
):
    """Reject unsuccessful file upload responses."""

    mock_api.return_value = make_upload_link()

    response = make_response(status_code)
    mock_put.return_value = response

    with pytest.raises(ApiError, match="File upload failed"):
        disk.upload_json(TEST_CONTENT)

    assert mock_api.call_count == 1
    assert mock_put.call_count == 1

    response.iter_content.assert_not_called()
    response.close.assert_called_once()

@pytest.mark.parametrize(
    "metadata",
    [
        {"type": "dir", "size": 10},
        {"type": "file", "size": 999},
    ],
)
def test_invalid_file_metadata(disk, mock_api, metadata):
    """Reject unexpected resource types and sizes."""

    mock_api.return_value = make_response(200, metadata)

    with pytest.raises(ApiError, match="validation failed"):
        verify_test_upload(disk)

def test_upload_verification_retry(
    disk,
    mock_api,
    monkeypatch,
):
    """Retry temporarily unavailable file metadata."""

    mocked_sleep = Mock()

    monkeypatch.setattr(
        "clients.yandex_disk.time.sleep",
        mocked_sleep,
    )

    mock_api.side_effect = [
        make_response(404),
        make_response(200, make_metadata()),
    ]

    verify_test_upload(disk)

    assert mock_api.call_count == 2
    mocked_sleep.assert_called_once_with(2)

def test_upload_verification_exhausted(
    disk,
    mock_api,
    monkeypatch,
):
    """Stop after the maximum number of verification attempts."""

    mocked_sleep = Mock()

    monkeypatch.setattr(
        "clients.yandex_disk.time.sleep",
        mocked_sleep,
    )

    mock_api.return_value = make_response(404)

    with pytest.raises(ApiError, match="could not be verified"):
        verify_test_upload(disk)

    assert mock_api.call_count == 5
    assert mocked_sleep.call_count == 4

def test_existing_folder_verification_http_error(
    disk,
    mock_api,
):
    """Reject unsuccessful folder verification."""

    mock_api.side_effect = [
        make_response(409),
        make_response(403),
    ]

    with pytest.raises(ApiError):
        disk.create_folder()

    assert mock_api.call_count == 2

def test_upload_link_http_error(disk, mock_api, mock_put):
    """Stop when an upload link cannot be obtained."""

    mock_api.return_value = make_response(503)

    with pytest.raises(ApiError):
        disk.upload_json(TEST_CONTENT)

    assert mock_api.call_count == 1
    mock_put.assert_not_called()

def test_upload_link_invalid_json(
    disk,
    mock_api,
    mock_put,
):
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
        verify_test_upload(disk)

    assert mock_api.call_count == 1

def test_verification_http_error(
    disk,
    mock_api,
    monkeypatch,
):
    """Stop verification on unexpected HTTP errors."""

    mocked_sleep = Mock()

    monkeypatch.setattr(
        "clients.yandex_disk.time.sleep",
        mocked_sleep,
    )

    mock_api.return_value = make_response(500)

    with pytest.raises(ApiError):
        verify_test_upload(disk)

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
    """Handle upload errors without exposing sensitive data."""

    mock_api.return_value = make_upload_link()

    mock_put.side_effect = error_type(
        f"Sensitive details: {TEST_TOKEN}"
    )

    with pytest.raises(ApiError) as error:
        disk.upload_json(TEST_CONTENT)

    assert str(error.value) == "File upload request failed."
    assert TEST_TOKEN not in str(error.value)
    assert "Sensitive details:" not in str(error.value)

    assert mock_api.call_count == 1
    assert mock_put.call_count == 1

@pytest.mark.parametrize(
    "hash_metadata",
    [
        {},
        {"sha256": None},
        {"sha256": 12345},
        {"sha256": "0" * 64},
    ],
)
def test_upload_integrity_failure(
    disk,
    mock_api,
    mock_put,
    hash_metadata,
):
    """Reject invalid or mismatched SHA-256 digests."""

    metadata = {
        "type": "file",
        "size": len(TEST_CONTENT),
    }

    metadata.update(hash_metadata)

    mock_api.side_effect = [
        make_upload_link(),
        make_response(200, metadata),
    ]

    mock_put.return_value = make_response(201)

    with pytest.raises(
        ApiError,
        match="integrity verification failed",
    ):
        disk.upload_json(TEST_CONTENT)

    assert mock_api.call_count == 2
    assert mock_put.call_count == 1

@pytest.mark.parametrize(
    "invalid_size",
    [True, 1.0, "1", None],
)
def test_invalid_metadata_size_type(
    disk,
    mock_api,
    invalid_size,
):
    """Reject non-integer sizes."""

    expected_hash = sha256(b"x").hexdigest()

    metadata = {
        "type": "file",
        "size": invalid_size,
        "sha256": expected_hash,
    }

    mock_api.return_value = make_response(200, metadata)

    with pytest.raises(ApiError, match="validation failed"):
        disk._verify_upload(
            remote_path=TEST_REMOTE_PATH,
            expected_size=1,
            expected_sha256=expected_hash,
        )

    assert mock_api.call_count == 1

def test_uppercase_sha256(disk, mock_api):
    """Accept uppercase hexadecimal SHA-256 representations."""

    metadata = make_metadata()
    metadata["sha256"] = TEST_SHA256.upper()

    mock_api.return_value = make_response(200, metadata)

    verify_test_upload(disk)

    assert mock_api.call_count == 1

# HTTP response size and resource management tests.

def test_get_reads_limited_body(disk, mock_transport):
    """Read bounded JSON and close the HTTP response."""

    response = make_response(
        200,
        body=b'{"type":"dir"}',
    )

    mock_transport.return_value = response

    disk._verify_folder()

    mock_transport.assert_called_once_with(
        method="GET",
        url="https://cloud-api.yandex.net/v1/disk/resources",
        headers={
            "Authorization": f"OAuth {TEST_TOKEN}",
            "Accept": "application/json",
            "Accept-Encoding": "identity",
        },
        params={
            "path": disk.FOLDER_PATH,
            "fields": "type",
        },
        timeout=disk.TIMEOUT,
        allow_redirects=False,
        stream=True,
    )

    response.iter_content.assert_called_once_with(
        chunk_size=CHUNK_SIZE,
    )

    response.json.assert_not_called()
    response.close.assert_called_once()

@pytest.mark.parametrize(
    "status_code",
    [302, 404, 500],
)
def test_get_error_does_not_read_body(
    disk,
    mock_transport,
    status_code,
):
    """Skip response bodies for unsuccessful GET requests."""

    response = make_response(status_code)

    mock_transport.return_value = response

    with pytest.raises(
        ApiError,
        match="Unable to verify the existing folder",
    ):
        disk._verify_folder()

    response.iter_content.assert_not_called()
    response.close.assert_called_once()

def test_oversized_api_response(disk, mock_transport):
    """Reject oversized API responses and close resources."""

    response = make_response(
        200,
        body=b"x" * (MAX_RESPONSE_SIZE + 1),
    )

    mock_transport.return_value = response

    with pytest.raises(ApiError, match="exceeds the size limit"):
        disk._verify_folder()

    response.close.assert_called_once()

def test_compressed_api_response(disk, mock_transport):
    """Reject unexpectedly compressed API responses."""

    response = make_response(
        200,
        body=b"synthetic-compressed-data",
        headers={"Content-Encoding": "gzip"},
    )

    mock_transport.return_value = response

    with pytest.raises(
        ApiError,
        match="Unsupported HTTP response content encoding",
    ):
        disk._verify_folder()

    response.iter_content.assert_not_called()
    response.close.assert_called_once()

def test_api_streaming_network_error(disk, mock_transport):
    """Handle streaming failures without exposing credentials."""

    response = make_response(200)

    response.iter_content.side_effect = (
        requests.exceptions.ConnectionError(TEST_TOKEN)
    )

    mock_transport.return_value = response

    with pytest.raises(ApiError) as error:
        disk._verify_folder()

    assert str(error.value) == "Unable to read HTTP response."
    assert TEST_TOKEN not in str(error.value)

    response.close.assert_called_once()

def test_malformed_streamed_json(disk, mock_transport):
    """Reject malformed JSON after bounded response reading."""

    response = make_response(
        200,
        body=b"invalid-json",
    )

    mock_transport.return_value = response

    with pytest.raises(ApiError, match="invalid JSON"):
        disk._verify_folder()

    response.close.assert_called_once()