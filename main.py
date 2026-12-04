"""Entry point for the IP Detector application."""

import sys

from clients.ipify import IpifyClient
from clients.ipinfo import IPInfoClient
from clients.yandex_disk import YandexDiskClient
from config import get_yandex_token
from exceptions import ApiError, ConfigurationError
from report import build_report


def main() -> int:
    """Run the complete IP Detector workflow."""

    try:
        print("Starting IP Detector application.")
        print(
            "This application retrieves your public IP and approximate "
            "city and uploads a report to your Yandex Disk."
        )

        token = get_yandex_token()

        ipify = IpifyClient()
        public_ip = ipify.get_public_ip()

        print("Public IPv4 address retrieved successfully.")

        ipinfo = IPInfoClient()
        geo_info = ipinfo.get_geo_info(public_ip)

        print("Geolocation information retrieved successfully.")

        content = build_report(
            public_ip=public_ip,
            city=geo_info["city"],
        )

        print("JSON report generated successfully.")

        disk = YandexDiskClient(token)
        disk.create_folder()

        print("Yandex Disk folder is ready.")

        filename = disk.upload_json(content)

        print("JSON report uploaded and verified successfully.")
        print(f"Remote file: IP-Detector/{filename}")
        print("Application completed successfully.")

        return 0

    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 1

    except ApiError as error:
        print(f"API error: {error}", file=sys.stderr)
        return 1

    except KeyboardInterrupt:
        print("Operation cancelled by user.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
