"""Unit tests for in-memory JSON report generation."""

import json

from report import build_report


def test_report_returns_bytes():
    """Ensure the report is returned as bytes."""

    result = build_report("203.0.113.10", "Example City")

    assert isinstance(result, bytes)


def test_report_contains_expected_fields():
    """Ensure only the expected data is included."""

    result = build_report("203.0.113.10", "Example City")
    data = json.loads(result)

    assert data == {
        "ip": "203.0.113.10",
        "city": "Example City",
    }


def test_report_unicode_support():
    """Ensure Unicode data survives serialization."""

    result = build_report("203.0.113.10", "Москва")
    data = json.loads(result)

    assert data["city"] == "Москва"
    assert "Москва".encode("utf-8") in result
