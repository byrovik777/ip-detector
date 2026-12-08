"""Security regression tests for HTTP response utilities."""

from unittest.mock import Mock

import pytest
import requests

from clients.http_utils import (
    CHUNK_SIZE,
    MAX_RESPONSE_SIZE,
    read_limited_body,
)
from exceptions import ApiError


def make_response(chunks, headers=None):
    """Create a mocked streaming HTTP response."""

    response = Mock(spec=requests.Response)
    response.headers = headers or {}
    response.iter_content.return_value = iter(chunks)

    return response


def test_read_response_success():
    """Read a valid HTTP response."""

    response = make_response(
        [b'{"ip":', b'"203.0.113.10"}']
    )

    result = read_limited_body(response)

    assert result == b'{"ip":"203.0.113.10"}'
    assert isinstance(result, bytes)

    response.iter_content.assert_called_once_with(
        chunk_size=CHUNK_SIZE,
    )


def test_empty_response():
    """Return empty bytes for an empty response."""

    response = make_response([])

    assert read_limited_body(response) == b""


def test_empty_chunks():
    """Ignore empty chunks during streaming."""

    response = make_response(
        [b"abc", b"", b"def"]
    )

    assert read_limited_body(response) == b"abcdef"


def test_exact_response_size_limit():
    """Accept a response exactly at the maximum size."""

    chunks = [
        b"x" * CHUNK_SIZE
        for _ in range(MAX_RESPONSE_SIZE // CHUNK_SIZE)
    ]

    response = make_response(chunks)

    result = read_limited_body(response)

    assert len(result) == MAX_RESPONSE_SIZE


def test_response_size_limit_exceeded():
    """Reject a response larger than the configured limit."""

    chunks = [
        b"x" * CHUNK_SIZE
        for _ in range(MAX_RESPONSE_SIZE // CHUNK_SIZE)
    ]

    chunks.append(b"x")

    response = make_response(chunks)

    with pytest.raises(
        ApiError,
        match="exceeds the size limit",
    ):
        read_limited_body(response)


def test_oversized_single_chunk():
    """Reject an oversized chunk before storing it."""

    response = make_response(
        [b"x" * (MAX_RESPONSE_SIZE + 1)]
    )

    with pytest.raises(
        ApiError,
        match="exceeds the size limit",
    ):
        read_limited_body(response)


def test_incorrect_content_length():
    """Enforce the actual size rather than Content-Length."""

    response = make_response(
        [b"x" * (MAX_RESPONSE_SIZE + 1)],
        headers={"Content-Length": "10"},
    )

    with pytest.raises(
        ApiError,
        match="exceeds the size limit",
    ):
        read_limited_body(response)


def test_stream_stops_after_size_violation():
    """Stop consuming response data after exceeding the limit."""

    remaining_chunk_read = Mock()

    def generate_chunks():
        yield b"x" * MAX_RESPONSE_SIZE
        yield b"x"
        remaining_chunk_read()
        yield b"additional data"

    response = make_response(generate_chunks())

    with pytest.raises(ApiError):
        read_limited_body(response)

    remaining_chunk_read.assert_not_called()


@pytest.mark.parametrize(
    "encoding",
    ["gzip", "deflate", "br", "zstd"],
)
def test_reject_compressed_response(encoding):
    """Reject unexpected compressed HTTP responses."""

    response = make_response(
        [b"synthetic content"],
        headers={"Content-Encoding": encoding},
    )

    with pytest.raises(
        ApiError,
        match="Unsupported HTTP response content encoding",
    ):
        read_limited_body(response)

    response.iter_content.assert_not_called()


def test_identity_encoding():
    """Accept an explicitly uncompressed response."""

    response = make_response(
        [b"example"],
        headers={"Content-Encoding": "identity"},
    )

    assert read_limited_body(response) == b"example"


@pytest.mark.parametrize(
    "error_type",
    [
        requests.exceptions.Timeout,
        requests.exceptions.ConnectionError,
        requests.exceptions.ChunkedEncodingError,
        requests.exceptions.ContentDecodingError,
    ],
)
def test_streaming_network_error(error_type):
    """Handle streaming errors without leaking raw details."""

    sensitive_detail = "synthetic-sensitive-value"

    response = make_response([])

    response.iter_content.side_effect = error_type(
        sensitive_detail
    )

    with pytest.raises(ApiError) as error:
        read_limited_body(response)

    assert str(error.value) == "Unable to read HTTP response."
    assert sensitive_detail not in str(error.value)


def test_network_error_during_streaming():
    """Handle a network failure after reading partial data."""

    def generate_chunks():
        yield b"partial data"
        raise requests.exceptions.ConnectionError(
            "synthetic-sensitive-value"
        )

    response = make_response(generate_chunks())

    with pytest.raises(ApiError) as error:
        read_limited_body(response)

    assert str(error.value) == "Unable to read HTTP response."
