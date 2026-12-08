"""Client for the Yandex Disk REST API."""

import json
import re
import time
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from urllib.parse import urlsplit
from uuid import uuid4

import requests

from clients.http_utils import NoRedirectSession, read_limited_body
from exceptions import ApiError


@dataclass(frozen=True)
class _ApiResponse:
    """Store HTTP status and bounded response content."""

    status_code: int
    body: bytes = b""

    def json(self) -> object:
        """Deserialize the validated response body."""
        return json.loads(self.body)

class YandexDiskClient:
    """Manage application resources on Yandex Disk."""

    BASE_URL = "https://cloud-api.yandex.net/v1/disk"
    TIMEOUT = (3.05, 15)
    FOLDER_PATH = "disk:/IP-Detector"
    MAX_PAYLOAD_SIZE = 64 * 1024

    def __init__(self, token: str) -> None:
        """Initialize the client with an OAuth token."""
        self._token = token

    def _get_headers(self) -> dict[str, str]:
        """Return authorization headers for the REST API."""

        return {
            "Authorization": f"OAuth {self._token}",
            "Accept": "application/json",
            "Accept-Encoding": "identity",
        }

    def _request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, str],
    ) -> _ApiResponse:
        """Execute an authenticated and bounded HTTP request."""

        try:
            with NoRedirectSession() as session:
                session.trust_env = False

                with closing(
                    session.request(
                        method=method,
                        url=f"{self.BASE_URL}/{endpoint}",
                        headers=self._get_headers(),
                        params=params,
                        timeout=self.TIMEOUT,
                        allow_redirects=False,
                        stream=True,
                    )
                ) as response:

                    status_code = response.status_code
                    content = b""

                    if method == "GET" and status_code == 200:
                        content = read_limited_body(response)

                    return _ApiResponse(
                        status_code=status_code,
                        body=content,
                    )

        except requests.exceptions.RequestException:
            raise ApiError(
                "Unable to connect to Yandex Disk."
            ) from None

    def create_folder(self) -> None:
        """Create the application folder if it does not exist."""

        response = self._request(
            method="PUT",
            endpoint="resources",
            params={"path": self.FOLDER_PATH},
        )

        if response.status_code == 201:
            return

        if response.status_code == 409:
            self._verify_folder()
            return

        if response.status_code == 401:
            raise ApiError("Yandex Disk authorization failed.")

        if response.status_code == 403:
            raise ApiError("Insufficient Yandex Disk permissions.")

        raise ApiError(
            f"Folder creation failed: HTTP {response.status_code}."
        )

    def _verify_folder(self) -> None:
        """Verify that the existing resource is a directory."""

        response = self._request(
            method="GET",
            endpoint="resources",
            params={
                "path": self.FOLDER_PATH,
                "fields": "type",
            },
        )

        if response.status_code != 200:
            raise ApiError("Unable to verify the existing folder.")

        try:
            data = response.json()
        except (ValueError, RecursionError):
            raise ApiError(
                "Yandex Disk returned invalid JSON."
            ) from None

        if not isinstance(data, dict) or data.get("type") != "dir":
            raise ApiError("Existing resource is not a directory.")

    @staticmethod
    def _validate_upload_url(url: str) -> None:
        """Reject unexpected or insecure upload destinations."""

        if not isinstance(url, str) or not url:
            raise ApiError("Upload URL is missing or invalid.")

        if (
            not url.isascii()
            or "\\" in url
            or any(
                char.isspace() or not char.isprintable()
                for char in url
            )
        ):
            raise ApiError("Upload URL contains invalid characters.")

        try:
            parsed = urlsplit(url)
            port = parsed.port
        except ValueError:
            raise ApiError("Invalid upload URL.") from None

        if parsed.scheme != "https":
            raise ApiError("Upload URL must use HTTPS.")

        if parsed.username is not None or parsed.password is not None:
            raise ApiError("Credentials in upload URL are forbidden.")

        if port not in (None, 443):
            raise ApiError("Unexpected upload URL port.")

        if parsed.fragment or not parsed.path:
            raise ApiError("Unexpected upload URL structure.")

        hostname = parsed.hostname or ""

        allowed_pattern = (
            r"uploader[a-z0-9-]*\.(disk|dst)\.yandex\.net"
        )

        if not re.fullmatch(allowed_pattern, hostname):
            raise ApiError("Untrusted upload destination.")

    def _get_upload_url(self, remote_path: str) -> str:
        """Retrieve and validate a temporary upload URL."""

        response = self._request(
            method="GET",
            endpoint="resources/upload",
            params={
                "path": remote_path,
                "overwrite": "false",
            },
        )

        if response.status_code != 200:
            raise ApiError(
                f"Upload URL request failed: HTTP "
                f"{response.status_code}."
            )

        try:
            data = response.json()
        except (ValueError, RecursionError):
            raise ApiError(
                "Invalid upload URL response."
            ) from None

        if not isinstance(data, dict):
            raise ApiError("Unexpected upload response structure.")

        if data.get("method") != "PUT":
            raise ApiError("Unexpected upload HTTP method.")

        if data.get("templated") is not False:
            raise ApiError("Templated upload URLs are not supported.")

        url = data.get("href")
        self._validate_upload_url(url)

        return url

    def _verify_upload(
        self,
        remote_path: str,
        expected_size: int,
        expected_sha256: str,
    ) -> None:
        """Verify uploaded file metadata and SHA-256 integrity."""

        for attempt in range(5):
            response = self._request(
                method="GET",
                endpoint="resources",
                params={
                    "path": remote_path,
                    "fields": "type,size,sha256",
                },
            )

            if response.status_code == 200:
                try:
                    data = response.json()
                except (ValueError, RecursionError):
                    raise ApiError(
                        "Invalid file metadata."
                    ) from None

                if (
                    not isinstance(data, dict)
                    or data.get("type") != "file"
                    or type(data.get("size")) is not int
                    or data.get("size") != expected_size
                ):
                    raise ApiError(
                        "Uploaded file validation failed."
                    )

                remote_sha256 = data.get("sha256")

                if (
                    not isinstance(remote_sha256, str)
                    or remote_sha256.lower() != expected_sha256
                ):
                    raise ApiError(
                        "Uploaded file integrity verification failed."
                    )

                return

            if response.status_code != 404:
                raise ApiError(
                    f"Upload verification failed: HTTP "
                    f"{response.status_code}."
                )

            if attempt < 4:
                time.sleep(2)

        raise ApiError("Uploaded file could not be verified.")

    def upload_json(self, content: bytes) -> str:
        """Upload and verify JSON without creating a local file."""

        if not isinstance(content, bytes) or not content:
            raise ApiError("Upload content is missing or invalid.")

        if len(content) > self.MAX_PAYLOAD_SIZE:
            raise ApiError("Upload content exceeds the size limit.")

        expected_size = len(content)
        expected_sha256 = sha256(content).hexdigest()

        filename = f"ip_report_{uuid4().hex}.json"
        remote_path = f"{self.FOLDER_PATH}/{filename}"

        upload_url = self._get_upload_url(remote_path)

        try:
            with NoRedirectSession() as session:
                session.trust_env = False

                with closing(
                    session.put(
                        upload_url,
                        data=content,
                        headers={
                            "Content-Type": "application/json",
                            "Accept-Encoding": "identity",
                        },
                        timeout=self.TIMEOUT,
                        allow_redirects=False,
                        stream=True,
                    )
                ) as response:

                    status_code = response.status_code

        except requests.exceptions.RequestException:
            raise ApiError("File upload request failed.") from None

        if status_code not in (201, 202):
            raise ApiError(
                f"File upload failed: HTTP {status_code}."
            )

        self._verify_upload(
            remote_path=remote_path,
            expected_size=expected_size,
            expected_sha256=expected_sha256,
        )

        return filename