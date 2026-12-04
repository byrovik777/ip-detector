"""Entry point for the IP Detector application."""

import sys

from clients.ipify import IpifyClient
from clients.ipinfo import IPInfoClient
from exceptions import ApiError

def main() -> int:
    """Run the IP Detector application."""

    try:
        ipify = IpifyClient()
        public_ip = ipify.get_public_ip()

        print("Public IPv4 address retrieved successfully.")

        ipinfo = IPInfoClient()
        geo_info = ipinfo.get_geo_info(public_ip)

        if geo_info:
            print("Geolocation information retrieved successfully.")

        return 0

    except ApiError as error:
        print(f"Application error: {error}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())