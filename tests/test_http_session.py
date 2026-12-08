"""Regression tests for HTTP redirect handling."""

from unittest.mock import Mock

import pytest
import requests

from clients.http_utils import NoRedirectSession


@pytest.mark.parametrize(
    "allow_redirects",
    [False, True],
)
def test_redirect_body_is_not_consumed(
    monkeypatch,
    allow_redirects,
):
    """Prevent redirect following and response body buffering."""

    response = requests.Response()

    response.status_code = 302
    response.url = "https://example.invalid/"
    response.headers["Location"] = (
        "https://redirect.example.invalid/"
    )

    response.raw = Mock()
    response.raw._original_response = None

    adapter = Mock(spec=requests.adapters.HTTPAdapter)
    adapter.send.return_value = response

    # Allow only the mocked transport for this regression test.
    monkeypatch.setattr(
        requests.Session,
        "request",
        requests.sessions.Session.request,
    )

    with NoRedirectSession() as session:
        session.mount("https://", adapter)

        prepared_request = requests.Request(
            method="GET",
            url="https://example.invalid/",
        ).prepare()

        with session.send(
            prepared_request,
            stream=True,
            allow_redirects=allow_redirects,
            timeout=(3.05, 10),
            proxies={},
        ) as result:

            assert result.status_code == 302
            assert result.next is None
            assert result.history == []

            adapter.send.assert_called_once()

            response.raw.read.assert_not_called()
            response.raw.stream.assert_not_called()

    response.raw.close.assert_called_once()
