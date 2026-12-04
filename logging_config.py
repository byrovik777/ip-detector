"""Secure logging configuration for the IP Detector application."""

import logging
import sys
import time


def configure_logging() -> logging.Logger:
    """Configure application-only console logging in UTC."""

    logger = logging.getLogger("ip_detector")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if logger.handlers:
        return logger

    handler = logging.StreamHandler(sys.stderr)

    formatter = logging.Formatter(
        fmt="%(asctime)sZ | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    formatter.converter = time.gmtime

    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger
