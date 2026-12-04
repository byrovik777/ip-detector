"""JSON report generation for the IP Detector application."""

import json


def build_report(public_ip: str, city: str) -> bytes:
    """Serialize validated IP and city information as UTF-8 JSON."""

    report = {
        "ip": public_ip,
        "city": city,
    }

    return json.dumps(
        report,
        ensure_ascii=False,
        indent=4,
    ).encode("utf-8")
