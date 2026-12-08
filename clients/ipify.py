"""Client for the ipify public IP address API."""

import ipaddress
import json

import requests

from clients.http_utils import NoRedirectSession, read_limited_body
from exceptions import ApiError


class IpifyClient:
    """Retrieve and validate the current public IPv4 address."""

    BASE_URL = "https://api.ipify.org/"
    TIMEOUT = (3.05, 10)

    def get_public_ip(self) -> str:
        """Return a validated public IPv4 address."""

        try:
            with NoRedirectSession() as session:
                with session.get(
                    self.BASE_URL,
                    params={"format": "json"},
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                    },
                    timeout=self.TIMEOUT,
                    allow_redirects=False,
                    stream=True,
                ) as response:

                    if response.status_code != 200:
                        raise ApiError(
                            f"ipify returned HTTP "
                            f"{response.status_code}."
                        )

                    content = read_limited_body(response)

        except requests.exceptions.RequestException:
            raise ApiError(
                "Unable to connect to ipify."
            ) from None

        try:
            data = json.loads(content)
        except (ValueError, RecursionError):
            raise ApiError(
                "ipify returned invalid JSON."
            ) from None

        if not isinstance(data, dict):
            raise ApiError(
                "Unexpected ipify response structure."
            )

        ip = data.get("ip")

        if not isinstance(ip, str):
            raise ApiError(
                "IP address is missing or invalid."
            )

        try:
            address = ipaddress.IPv4Address(ip)
        except ValueError:
            raise ApiError(
                "Invalid IPv4 address."
            ) from None

        if not address.is_global or address.is_multicast:
            raise ApiError(
                "Received a non-public IPv4 address."
            )

        return str(address)
