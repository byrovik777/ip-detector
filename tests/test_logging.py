"""Unit tests for secure application logging."""

import io
import logging
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import logging_config
from logging_config import configure_logging


@pytest.fixture
def log_stream(monkeypatch):
    """Provide a stable in-memory logging stream."""

    with io.StringIO() as stream:
        isolated_sys = SimpleNamespace(stderr=stream)

        monkeypatch.setattr(
            logging_config,
            "sys",
            isolated_sys,
        )

        yield stream


@pytest.fixture
def app_logger(monkeypatch, log_stream):
    """Create an isolated logging environment."""

    root = logging.RootLogger(logging.WARNING)
    manager = logging.Manager(root)

    isolated_logging = SimpleNamespace(
        getLogger=manager.getLogger,
        INFO=logging.INFO,
        StreamHandler=logging.StreamHandler,
        Formatter=logging.Formatter,
    )

    monkeypatch.setattr(
        logging_config,
        "logging",
        isolated_logging,
    )

    logger = configure_logging()

    try:
        yield logger
    finally:
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()


def test_logger_configuration(app_logger):
    """Verify the application logger configuration."""

    assert app_logger.name == "ip_detector"
    assert app_logger.level == logging.INFO
    assert app_logger.propagate is False


def test_console_handler_only(app_logger, log_stream):
    """Ensure logs use the expected non-file stream."""

    assert len(app_logger.handlers) == 1

    handler = app_logger.handlers[0]

    assert type(handler) is logging.StreamHandler
    assert not isinstance(handler, logging.FileHandler)
    assert handler.stream is log_stream


def test_utc_timestamp_format(app_logger):
    """Verify UTC timestamps and their expected format."""

    formatter = app_logger.handlers[0].formatter

    assert formatter.converter is time.gmtime

    record = logging.LogRecord(
        name="ip_detector",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Timestamp test",
        args=(),
        exc_info=None,
    )

    record.created = 0

    result = formatter.format(record)

    assert result == (
        "1970-01-01T00:00:00Z | INFO | Timestamp test"
    )


def test_logging_levels(app_logger, log_stream):
    """Suppress DEBUG and preserve higher severity levels."""

    app_logger.debug("Debug message")
    app_logger.info("Info message")
    app_logger.warning("Warning message")
    app_logger.error("Error message")
    app_logger.critical("Critical message")

    output = log_stream.getvalue()

    assert "Debug message" not in output
    assert "INFO | Info message" in output
    assert "WARNING | Warning message" in output
    assert "ERROR | Error message" in output
    assert "CRITICAL | Critical message" in output


def test_logging_uses_stderr():
    """Verify actual stderr output in a separate process."""

    project_root = Path(__file__).resolve().parents[1]

    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            (
                "from logging_config import configure_logging; "
                "configure_logging().info('Application event')"
            ),
        ],
        cwd=project_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
        check=False,
    )

    assert result.returncode == 0
    assert result.stdout == ""
    assert "INFO | Application event" in result.stderr
    assert "Logging error" not in result.stderr
    assert "Traceback" not in result.stderr


def test_no_duplicate_handlers(app_logger, log_stream):
    """Prevent duplicate handlers and log messages."""

    first_logger = configure_logging()
    second_logger = configure_logging()

    assert first_logger is second_logger
    assert first_logger is app_logger
    assert len(app_logger.handlers) == 1

    app_logger.info("Duplicate test message")

    output = log_stream.getvalue()

    assert output.count("Duplicate test message") == 1


def test_parameterized_logging(app_logger, log_stream):
    """Verify deferred message formatting."""

    app_logger.error(
        "API returned HTTP %s",
        403,
    )

    output = log_stream.getvalue()

    assert "ERROR | API returned HTTP 403" in output


def test_logger_does_not_propagate(app_logger, log_stream):
    """Prevent application events from reaching the parent."""

    parent = app_logger.parent
    assert parent is not None

    with io.StringIO() as parent_stream:
        handler = logging.StreamHandler(parent_stream)
        parent.addHandler(handler)

        try:
            parent.warning("Parent control event")
            app_logger.warning("Isolated application event")

            parent_output = parent_stream.getvalue()
            app_output = log_stream.getvalue()

            assert "Parent control event" in parent_output
            assert "Isolated application event" not in parent_output
            assert "WARNING | Isolated application event" in app_output
        finally:
            parent.removeHandler(handler)
            handler.close()
