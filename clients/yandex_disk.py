"""Client for the Yandex Disk REST API."""

import requests

from exceptions import ApiError


class YandexDiskClient:
    """Manage application resources on Yandex Disk."""

    BASE_URL = "https://cloud-api.yandex.net/v1/disk"
    TIMEOUT = (3.05, 15)
    FOLDER_PATH = "disk:/IP-Detector"

    def __init__(self, token: str) -> None:
        """Initialize the client with an OAuth token."""
        self._token = token

    def _get_headers(self) -> dict[str, str]:
        """Return authorization headers for the REST API."""

        return {
            "Authorization": f"OAuth {self._token}",
            "Accept": "application/json",
        }

    def _request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, str],
    ) -> requests.Response:
        """Execute an authenticated REST API request."""

        try:
            with requests.Session() as session:
                session.trust_env = False

                return session.request(
                    method=method,
                    url=f"{self.BASE_URL}/{endpoint}",
                    headers=self._get_headers(),
                    params=params,
                    timeout=self.TIMEOUT,
                    allow_redirects=False,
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
        except ValueError:
            raise ApiError(
                "Yandex Disk returned invalid JSON."
            ) from None

        if not isinstance(data, dict) or data.get("type") != "dir":
            raise ApiError("Existing resource is not a directory.")
