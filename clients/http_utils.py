"""Shared HTTP response security utilities."""

import requests

from exceptions import ApiError

MAX_RESPONSE_SIZE = 64 * 1024
CHUNK_SIZE = 8 * 1024


class NoRedirectSession(requests.Session):
    """HTTP session that disables redirect resolution."""

    def get_redirect_target(
        self,
        resp: requests.Response,
    ) -> None:
        """Prevent redirect resolution and response buffering."""

        return None


def read_limited_body(
    response: requests.Response,
) -> bytes:
    """Read an HTTP response without exceeding the size limit."""

    encoding = response.headers.get(
        "Content-Encoding",
        "identity",
    )

    if encoding.strip().lower() != "identity":
        raise ApiError(
            "Unsupported HTTP response content encoding."
        )

    content = bytearray()

    try:
        for chunk in response.iter_content(
            chunk_size=CHUNK_SIZE,
        ):
            if not chunk:
                continue

            if len(content) + len(chunk) > MAX_RESPONSE_SIZE:
                raise ApiError(
                    "HTTP response exceeds the size limit."
                )

            content.extend(chunk)

    except requests.exceptions.RequestException:
        raise ApiError(
            "Unable to read HTTP response."
        ) from None

    return bytes(content)
