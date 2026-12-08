"""Application workflow and security regression tests."""

import io
import json
import logging
import runpy
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import ANY, Mock, call

import pytest

import logging_config
import main as main_module
from exceptions import ApiError, ConfigurationError

TEST_TOKEN = "synthetic-oauth-token"
TEST_IP = "8.8.8.8"
TEST_CITY = "Synthetic Example City"
TEST_FILENAME = "ip_report_test.json"

EXPECTED_CALLS = [
    call.get_token(),
    call.ipify_client(),
    call.ipify_client().get_public_ip(),
    call.ipinfo_client(),
    call.ipinfo_client().get_geo_info(TEST_IP),
    call.disk_client(TEST_TOKEN),
    call.disk_client().create_folder(),
    call.disk_client().upload_json(ANY),
]

@pytest.fixture
def workflow(monkeypatch):
    """Replace external dependencies with controlled mocks."""

    mocked = Mock()

    mocked.get_token.return_value = TEST_TOKEN

    mocked.ipify_client.return_value.get_public_ip.return_value = (
        TEST_IP
    )

    mocked.ipinfo_client.return_value.get_geo_info.return_value = {
        "city": TEST_CITY,
    }

    mocked.disk_client.return_value.upload_json.return_value = (
        TEST_FILENAME
    )

    monkeypatch.setattr(
        main_module,
        "get_yandex_token",
        mocked.get_token,
    )

    monkeypatch.setattr(
        main_module,
        "IpifyClient",
        mocked.ipify_client,
    )

    monkeypatch.setattr(
        main_module,
        "IPInfoClient",
        mocked.ipinfo_client,
    )

    monkeypatch.setattr(
        main_module,
        "YandexDiskClient",
        mocked.disk_client,
    )

    return mocked

@pytest.fixture
def run_main(monkeypatch, tmp_path):
    """Run the application with isolated logging and output."""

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

    monkeypatch.chdir(tmp_path)

    def run():
        with io.StringIO() as stdout, io.StringIO() as stderr:
            try:
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    exit_code = main_module.main()

                output = stdout.getvalue()
                logs = stderr.getvalue()

                assert "Logging error" not in logs
                assert list(tmp_path.iterdir()) == []

                return exit_code, output, logs

            finally:
                logger = manager.getLogger("ip_detector")

                for handler in logger.handlers[:]:
                    logger.removeHandler(handler)
                    handler.close()

    return run

def assert_no_sensitive_output(stdout, stderr):
    """Ensure sensitive test values are not exposed."""

    combined_output = stdout + stderr

    assert TEST_TOKEN not in combined_output
    assert TEST_IP not in combined_output
    assert TEST_CITY not in combined_output
    assert "Traceback" not in combined_output

def test_main_success(workflow, run_main):
    """Verify the complete successful application workflow."""

    exit_code, stdout, stderr = run_main()

    assert exit_code == 0

    assert stdout.strip() == (
        f"Remote file: IP-Detector/{TEST_FILENAME}"
    )

    assert "Application completed successfully." in stderr

    assert workflow.mock_calls == EXPECTED_CALLS

    upload = workflow.disk_client.return_value.upload_json
    content = upload.call_args.args[0]

    assert isinstance(content, bytes)

    assert json.loads(content) == {
        "ip": TEST_IP,
        "city": TEST_CITY,
    }

    assert_no_sensitive_output(stdout, stderr)

def test_configuration_error(workflow, run_main):
    """Stop execution when configuration is invalid."""

    workflow.get_token.side_effect = ConfigurationError(
        "OAuth token is missing."
    )

    exit_code, stdout, stderr = run_main()

    assert exit_code == 1
    assert stdout == ""
    assert "ERROR | Configuration error:" in stderr

    assert workflow.mock_calls == EXPECTED_CALLS[:1]

    assert_no_sensitive_output(stdout, stderr)

@pytest.mark.parametrize(
    "stage, expected_calls",
    [
        ("ipify", 3),
        ("ipinfo", 5),
        ("folder", 7),
        ("upload", 8),
    ],
)
def test_api_error(
    workflow,
    run_main,
    stage,
    expected_calls,
):
    """Stop processing after an API failure."""

    operations = {
        "ipify": (
            workflow.ipify_client.return_value.get_public_ip
        ),
        "ipinfo": (
            workflow.ipinfo_client.return_value.get_geo_info
        ),
        "folder": (
            workflow.disk_client.return_value.create_folder
        ),
        "upload": (
            workflow.disk_client.return_value.upload_json
        ),
    }

    operations[stage].side_effect = ApiError(
        "Synthetic API failure."
    )

    exit_code, stdout, stderr = run_main()

    assert exit_code == 1
    assert stdout == ""
    assert "ERROR | API error:" in stderr
    assert "Application completed successfully." not in stderr

    assert workflow.mock_calls == EXPECTED_CALLS[:expected_calls]

    assert_no_sensitive_output(stdout, stderr)

def test_keyboard_interrupt(workflow, run_main):
    """Return the expected exit code after user cancellation."""

    workflow.get_token.side_effect = KeyboardInterrupt

    exit_code, stdout, stderr = run_main()

    assert exit_code == 130
    assert stdout == ""
    assert "WARNING | Operation cancelled by user." in stderr

    assert workflow.mock_calls == EXPECTED_CALLS[:1]

    assert_no_sensitive_output(stdout, stderr)

def test_unexpected_error(workflow, run_main):
    """Prevent disclosure of unexpected exception details."""

    workflow.disk_client.return_value.upload_json.side_effect = (
        RuntimeError(
            f"Internal error: {TEST_TOKEN}, {TEST_IP}, {TEST_CITY}"
        )
    )

    exit_code, stdout, stderr = run_main()

    assert exit_code == 2
    assert stdout == ""
    assert "CRITICAL | Unexpected application error." in stderr
    assert "Internal error:" not in stderr
    assert "Application completed successfully." not in stderr

    assert workflow.mock_calls == EXPECTED_CALLS

    assert_no_sensitive_output(stdout, stderr)


def test_cli_entry_point(monkeypatch):
    """Verify that the application propagates its exit code."""

    import config
    from clients import ipify

    mocked_logger = Mock()

    mocked_get_token = Mock(
        side_effect=ConfigurationError(
            "OAuth token is missing."
        )
    )

    mocked_ipify = Mock()

    monkeypatch.setattr(
        config,
        "get_yandex_token",
        mocked_get_token,
    )

    monkeypatch.setattr(
        ipify,
        "IpifyClient",
        mocked_ipify,
    )

    monkeypatch.setattr(
        logging_config,
        "configure_logging",
        Mock(return_value=mocked_logger),
    )

    with pytest.raises(SystemExit) as error:
        runpy.run_module(
            "main",
            run_name="__main__",
        )

    assert error.value.code == 1

    mocked_get_token.assert_called_once()
    mocked_ipify.assert_not_called()
    mocked_logger.error.assert_called_once()
