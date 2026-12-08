"""Client for the IPinfo geolocation API."""

import ipaddress
import json

import requests

from clients.http_utils import NoRedirectSession, read_limited_body
from exceptions import ApiError


class IPInfoClient:
    """Retrieve city information for the current public IPv4 address."""

    BASE_URL = "https://ipinfo.io"
    TIMEOUT = (3.05, 10)

    def get_geo_info(self, ip: str) -> dict[str, str]:
        """Return validated geographic information."""

        if not isinstance(ip, str):
            raise ApiError("IP address must be a string.")

        try:
            address = ipaddress.IPv4Address(ip)
        except ValueError:
            raise ApiError(
                "Invalid IPv4 address."
            ) from None

        if not address.is_global or address.is_multicast:
            raise ApiError(
                "A public IPv4 address is required."
            )

        url = f"{self.BASE_URL}/{address}/json"

        try:
            with NoRedirectSession() as session:
                with session.get(
                    url,
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                    },
                    timeout=self.TIMEOUT,
                    allow_redirects=False,
                    stream=True,
                ) as response:

                    if response.status_code == 429:
                        raise ApiError(
                            "IPinfo API rate limit exceeded."
                        )

                    if response.status_code != 200:
                        raise ApiError(
                            f"IPinfo returned HTTP "
                            f"{response.status_code}."
                        )

                    content = read_limited_body(response)

        except requests.exceptions.RequestException:
            raise ApiError(
                "Unable to connect to IPinfo."
            ) from None

        try:
            data = json.loads(content)
        except (ValueError, RecursionError):
            raise ApiError(
                "IPinfo returned invalid JSON."
            ) from None

        if not isinstance(data, dict):
            raise ApiError(
                "Unexpected IPinfo response structure."
            )

        if data.get("ip") != str(address):
            raise ApiError(
                "IPinfo returned an unexpected IP address."
            )

        city = data.get("city")

        if not isinstance(city, str) or not city.strip():
            raise ApiError(
                "City information is missing or invalid."
            )

        if len(city) > 200 or not city.isprintable():
            raise ApiError(
                "City information contains invalid data."
            )

        return {"city": city.strip()}
