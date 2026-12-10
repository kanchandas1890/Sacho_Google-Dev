"""
SSRF-hardened URL resolver and article text fetcher for Sacho?.

Security controls:
- Allows only http:// and https:// schemes and only ports 80 and 443.
- Resolves DNS and blocks all non-public IP addresses (loopback, private,
  link-local, multicast, reserved, unspecified, CGNAT 100.64.0.0/10,
  cloud metadata 169.254.169.254, IPv4-mapped IPv6, and numeric IP forms).
- Follows redirects manually (max 3 hops) and re-validates every hop.
- Enforces 10s timeout, 2 MB response cap, and text/html or text/plain Content-Type.
- Extracts main article text using trafilatura.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import ipaddress
import re
import socket
from typing import Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura

DEFAULT_TIMEOUT_SECONDS = 10.0
MAX_REDIRECTS = 3
MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_PORTS = {80, 443}
ALLOWED_CONTENT_TYPES = ("text/html", "text/plain")
USER_AGENT = "SachoFactCheckBot/1.0 (+https://sacho.org.np)"

_CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")
_METADATA_IP = ipaddress.ip_address("169.254.169.254")

FRIENDLY_FETCH_ERROR = (
    "Could not retrieve this URL safely. Please paste the text or upload a screenshot instead."
)


class UnsafeURLError(ValueError):
    """Raised when a URL fails scheme, port, or public-IP SSRF validation."""


@dataclass
class FetchResult:
    url: str
    final_url: str
    domain: str
    text: str
    page_retrieved: bool
    retrieved_at: Optional[str]
    error: Optional[str] = None
    published_at: Optional[str] = None


_META_DATE_RE = re.compile(
    r'<meta[^>]+(?:property|name|itemprop)\s*=\s*["\']'
    r'(?:article:published_time|og:published_time|pubdate|publishdate|datePublished|dc\.date(?:\.issued)?|date)'
    r'["\'][^>]*content\s*=\s*["\']([^"\']+)["\']',
    re.IGNORECASE,
)
_META_DATE_REV_RE = re.compile(
    r'<meta[^>]+content\s*=\s*["\']([^"\']+)["\'][^>]*'
    r'(?:property|name|itemprop)\s*=\s*["\']'
    r'(?:article:published_time|og:published_time|pubdate|publishdate|datePublished|dc\.date(?:\.issued)?|date)'
    r'["\']',
    re.IGNORECASE,
)
_JSONLD_DATE_RE = re.compile(r'"datePublished"\s*:\s*"([^"]+)"', re.IGNORECASE)
_URL_DATE_RE = re.compile(r"/(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])(?:[-/](0[1-9]|[12]\d|3[01]))?(?:/|$|\?)")
_ISO_DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
_ISO_YM_PREFIX_RE = re.compile(r"^(\d{4}-\d{2})")


def _normalize_extracted_date(raw_date: Optional[str]) -> Optional[str]:
    if not raw_date:
        return None
    cleaned = raw_date.strip()
    if not cleaned:
        return None
    match = _ISO_DATE_PREFIX_RE.match(cleaned)
    if match:
        return match.group(1)
    match_ym = _ISO_YM_PREFIX_RE.match(cleaned)
    if match_ym:
        return match_ym.group(1)
    return None


def extract_published_at(html: str, url: str = "") -> Optional[str]:
    """Extract publication date from HTML metadata (trafilatura/meta/JSON-LD) or URL."""
    if html:
        try:
            meta = trafilatura.extract_metadata(html)
            if meta and getattr(meta, "date", None):
                normalized = _normalize_extracted_date(str(meta.date))
                if normalized:
                    return normalized
        except Exception:
            pass

        for pattern in (_META_DATE_RE, _META_DATE_REV_RE, _JSONLD_DATE_RE):
            m = pattern.search(html)
            if m:
                normalized = _normalize_extracted_date(m.group(1))
                if normalized:
                    return normalized

    if url:
        m = _URL_DATE_RE.search(url)
        if m:
            year, month, day = m.groups()
            return f"{year}-{month}-{day}" if day else f"{year}-{month}"

    return None


def _extract_domain(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _is_public_ip(ip_str: str) -> bool:
    """Return True iff the IP address is strictly a globally routable public IP."""
    try:
        ip_obj = ipaddress.ip_address(ip_str.split("%")[0])
    except ValueError:
        return False

    # Unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1)
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped

    if ip_obj == _METADATA_IP:
        return False
    if isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in _CGNAT_NETWORK:
        return False

    if (
        not ip_obj.is_global
        or ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        return False

    return True


def _check_numeric_host(hostname: str) -> Optional[str]:
    """
    Detect numeric/decimal/hex/octal IPv4 literal hostnames (e.g. 2130706433, 0x7f000001)
    and return canonical dotted IPv4 string if numeric, else None.
    """
    stripped = hostname.strip()
    if not stripped:
        return None
    # Pure decimal integer (e.g., 2130706433)
    if stripped.isdigit():
        val = int(stripped, 10)
        if 0 <= val <= 0xFFFFFFFF:
            return str(ipaddress.IPv4Address(val))
    # Hexadecimal integer (e.g., 0x7f000001)
    if stripped.lower().startswith("0x"):
        try:
            val = int(stripped, 16)
            if 0 <= val <= 0xFFFFFFFF:
                return str(ipaddress.IPv4Address(val))
        except ValueError:
            pass
    return None


def validate_safe_url(url: str) -> Tuple[str, int]:
    """
    Validate scheme, port, and resolved DNS IP addresses for SSRF safety.
    Returns (normalized_url, port) or raises UnsafeURLError.
    """
    if not url or not isinstance(url, str):
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR)

    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR)

    hostname = parsed.hostname
    if not hostname:
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR)

    try:
        port = parsed.port
    except ValueError as exc:
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR) from exc

    if port is None:
        port = 443 if scheme == "https" else 80
    elif port not in ALLOWED_PORTS:
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR)

    # Reject numeric IP literals that are non-public before DNS
    numeric_ip = _check_numeric_host(hostname)
    if numeric_ip is not None and not _is_public_ip(numeric_ip):
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR)

    # Resolve all DNS records and ensure every returned IP is public
    try:
        addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR) from exc

    if not addr_infos:
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR)

    checked_ips: Set[str] = set()
    for info in addr_infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = sockaddr[0]
        if ip_str in checked_ips:
            continue
        checked_ips.add(ip_str)
        if not _is_public_ip(ip_str):
            raise UnsafeURLError(FRIENDLY_FETCH_ERROR)

    if not checked_ips:
        raise UnsafeURLError(FRIENDLY_FETCH_ERROR)

    return url.strip(), port


def resolve_final_url(url: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> Optional[str]:
    """
    Follow redirects manually (max 3 hops) without reading the response body,
    re-validating every hop against SSRF rules.
    Returns the final validated URL, or None if invalid/blocked/unreachable.
    """
    current_url = url
    try:
        with httpx.Client(
            follow_redirects=False,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            for _ in range(MAX_REDIRECTS + 1):
                validated_url, _ = validate_safe_url(current_url)
                with client.stream("GET", validated_url) as resp:
                    if resp.is_redirect:
                        location = resp.headers.get("location")
                        if not location:
                            return None
                        current_url = urljoin(validated_url, location)
                        continue
                    if resp.status_code >= 400:
                        return None
                    return validated_url
    except (UnsafeURLError, httpx.HTTPError, ValueError):
        return None
    return None


def fetch_text(url: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> FetchResult:
    """
    Safely fetch a URL (max 3 validated redirects, 10s timeout, 2 MB cap,
    text/html or text/plain only) and extract main article text via trafilatura.
    """
    domain = _extract_domain(url)
    current_url = url

    try:
        with httpx.Client(
            follow_redirects=False,
            timeout=timeout,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
            },
        ) as client:
            for hop in range(MAX_REDIRECTS + 1):
                validated_url, _ = validate_safe_url(current_url)
                with client.stream("GET", validated_url) as resp:
                    if resp.is_redirect:
                        if hop >= MAX_REDIRECTS:
                            return FetchResult(
                                url=url,
                                final_url=validated_url,
                                domain=_extract_domain(validated_url) or domain,
                                text="",
                                page_retrieved=False,
                                retrieved_at=None,
                                error=FRIENDLY_FETCH_ERROR,
                            )
                        location = resp.headers.get("location")
                        if not location:
                            return FetchResult(
                                url=url,
                                final_url=validated_url,
                                domain=_extract_domain(validated_url) or domain,
                                text="",
                                page_retrieved=False,
                                retrieved_at=None,
                                error=FRIENDLY_FETCH_ERROR,
                            )
                        current_url = urljoin(validated_url, location)
                        continue

                    if resp.status_code >= 400:
                        return FetchResult(
                            url=url,
                            final_url=validated_url,
                            domain=_extract_domain(validated_url) or domain,
                            text="",
                            page_retrieved=False,
                            retrieved_at=None,
                            error=FRIENDLY_FETCH_ERROR,
                        )

                    content_type = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
                    if content_type not in ALLOWED_CONTENT_TYPES:
                        return FetchResult(
                            url=url,
                            final_url=validated_url,
                            domain=_extract_domain(validated_url) or domain,
                            text="",
                            page_retrieved=False,
                            retrieved_at=None,
                            error=FRIENDLY_FETCH_ERROR,
                        )

                    # Stream body up to MAX_DOWNLOAD_BYTES (2 MB)
                    chunks = []
                    total_bytes = 0
                    for chunk in resp.iter_bytes():
                        total_bytes += len(chunk)
                        if total_bytes > MAX_DOWNLOAD_BYTES:
                            return FetchResult(
                                url=url,
                                final_url=validated_url,
                                domain=_extract_domain(validated_url) or domain,
                                text="",
                                page_retrieved=False,
                                retrieved_at=None,
                                error=FRIENDLY_FETCH_ERROR,
                            )
                        chunks.append(chunk)

                    raw_bytes = b"".join(chunks)
                    encoding = resp.encoding or "utf-8"
                    decoded = raw_bytes.decode(encoding, errors="replace")

                    if content_type == "text/plain":
                        extracted = decoded.strip()
                        published_at = extract_published_at("", validated_url)
                    else:
                        extracted = (
                            trafilatura.extract(
                                decoded,
                                include_comments=False,
                                include_tables=False,
                            )
                            or ""
                        ).strip()
                        published_at = extract_published_at(decoded, validated_url)

                    retrieved_at = datetime.now(timezone.utc).isoformat()
                    final_domain = _extract_domain(validated_url) or domain
                    return FetchResult(
                        url=url,
                        final_url=validated_url,
                        domain=final_domain,
                        text=extracted,
                        page_retrieved=bool(extracted),
                        retrieved_at=retrieved_at,
                        error=None if extracted else FRIENDLY_FETCH_ERROR,
                        published_at=published_at,
                    )

    except (UnsafeURLError, httpx.HTTPError, ValueError):
        return FetchResult(
            url=url,
            final_url=current_url,
            domain=_extract_domain(current_url) or domain,
            text="",
            page_retrieved=False,
            retrieved_at=None,
            error=FRIENDLY_FETCH_ERROR,
        )

    return FetchResult(
        url=url,
        final_url=current_url,
        domain=_extract_domain(current_url) or domain,
        text="",
        page_retrieved=False,
        retrieved_at=None,
        error=FRIENDLY_FETCH_ERROR,
    )


# Backwards-compatible alias
safe_fetch = fetch_text
