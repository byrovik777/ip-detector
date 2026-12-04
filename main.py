"""Entry point for the IP Detector application."""

from clients.ipify import IpifyClient
from clients.ipinfo import IPInfoClient
from clients.yandex_disk import YandexDiskClient
from config import get_yandex_token
from exceptions import ApiError, ConfigurationError
from logging_config import configure_logging
from report import build_report


def main() -> int:
    """Run the complete IP Detector workflow."""

    logger = configure_logging()

    try:
        logger.info("Application started.")

        logger.info(
            "This application retrieves your public IP and approximate "
            "city and uploads a report to your Yandex Disk."
        )

        token = get_yandex_token()

        ipify = IpifyClient()
        public_ip = ipify.get_public_ip()

        logger.info("Public IPv4 address retrieved successfully.")

        ipinfo = IPInfoClient()
        geo_info = ipinfo.get_geo_info(public_ip)

        logger.info("Geolocation information retrieved successfully.")

        content = build_report(
            public_ip=public_ip,
            city=geo_info["city"],
        )

        logger.info("JSON report generated successfully.")

        disk = YandexDiskClient(token)
        disk.create_folder()

        logger.info("Yandex Disk folder is ready.")

        filename = disk.upload_json(content)

        logger.info("JSON report uploaded and verified successfully.")
        logger.info("Application completed successfully.")

        print(f"Remote file: IP-Detector/{filename}")

        return 0

    except ConfigurationError as error:
        logger.error("Configuration error: %s", error)
        return 1

    except ApiError as error:
        logger.error("API error: %s", error)
        return 1

    except KeyboardInterrupt:
        logger.warning("Operation cancelled by user.")
        return 130

    except Exception:
        logger.critical("Unexpected application error.")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
