"""
Pytest unit tests for SSRF protection in app.services.safe_fetch.
"""

import socket
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.safe_fetch import (  # noqa: E402
    FRIENDLY_FETCH_ERROR,
    UnsafeURLError,
    fetch_text,
    resolve_final_url,
    validate_safe_url,
)


def _fake_getaddrinfo(ip: str):
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return [(family, socket.SOCK_STREAM, 6, "", (ip, 80))]


@pytest.mark.parametrize(
    "url,resolved_ip",
    [
        ("http://localhost/test", "127.0.0.1"),
        ("http://localhost:8000/test", "127.0.0.1"),
        ("http://127.0.0.1/admin", "127.0.0.1"),
        ("http://2130706433/admin", "127.0.0.1"),
        ("http://10.0.0.1/internal", "10.0.0.1"),
        ("http://192.168.1.1/router", "192.168.1.1"),
        ("http://172.16.0.1/metrics", "172.16.0.1"),
        ("http://100.64.0.1/cgnat", "100.64.0.1"),
        ("http://169.254.169.254/latest/meta-data/", "169.254.169.254"),
        ("http://[::1]/", "::1"),
        ("http://[::ffff:127.0.0.1]/", "::ffff:127.0.0.1"),
    ],
)
def test_private_and_local_ips_rejected(url: str, resolved_ip: str) -> None:
    with patch("app.services.safe_fetch.socket.getaddrinfo", return_value=_fake_getaddrinfo(resolved_ip)):
        with pytest.raises(UnsafeURLError):
            validate_safe_url(url)

        res = fetch_text(url)
        assert res.page_retrieved is False
        assert res.error == FRIENDLY_FETCH_ERROR
        assert "paste the text or upload a screenshot" in res.error

        assert resolve_final_url(url) is None


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/resource.txt",
        "javascript:alert(1)",
        "https://example.com:8443/secret",
        "http://example.com:8080/secret",
    ],
)
def test_disallowed_schemes_and_ports_rejected(url: str) -> None:
    with pytest.raises(UnsafeURLError):
        validate_safe_url(url)

    res = fetch_text(url)
    assert res.page_retrieved is False
    assert res.error == FRIENDLY_FETCH_ERROR
    assert resolve_final_url(url) is None


def test_redirect_to_private_ip_is_rejected() -> None:
    redirect_resp = MagicMock()
    redirect_resp.is_redirect = True
    redirect_resp.status_code = 302
    redirect_resp.headers = {"location": "http://169.254.169.254/latest/meta-data/"}
    redirect_resp.__enter__ = MagicMock(return_value=redirect_resp)
    redirect_resp.__exit__ = MagicMock(return_value=False)

    def _dns_side_effect(host: str, port: int, type: int = 0):
        if host == "example.com":
            return _fake_getaddrinfo("93.184.216.34")
        if host == "169.254.169.254":
            return _fake_getaddrinfo("169.254.169.254")
        return _fake_getaddrinfo("127.0.0.1")

    with patch("app.services.safe_fetch.socket.getaddrinfo", side_effect=_dns_side_effect), patch(
        "app.services.safe_fetch.httpx.Client"
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value.__enter__.return_value
        mock_client.stream.return_value = redirect_resp

        res = fetch_text("https://example.com/start")
        assert res.page_retrieved is False
        assert res.error == FRIENDLY_FETCH_ERROR

        assert resolve_final_url("https://example.com/start") is None
