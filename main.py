"""Entry point for the IP Detector application."""

from clients.ipify import IpifyClient
from exceptions import ApiError


def main() -> int:
    """Run the IP Detector application."""

    try:
        ipify = IpifyClient()
        public_ip = ipify.get_public_ip()

        if public_ip:
            print("Public IPv4 address retrieved successfully.")

        return 0

    except ApiError as error:
        print(f"Application error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
