from typing import Iterable, Optional, Set, Tuple
from urllib.parse import urlparse

ALL_SITES: Tuple[str, ...] = ("X", "Instagram", "Facebook", "TikTok")

BLOCKED_DOMAIN_SITES: Tuple[Tuple[str, str], ...] = (
    ("x.com", "X"),
    ("twitter.com", "X"),
    ("instagram.com", "Instagram"),
    ("facebook.com", "Facebook"),
    ("fb.com", "Facebook"),
    ("tiktok.com", "TikTok"),
)

BLOCKED_ROOT_DOMAINS = tuple(domain for domain, _ in BLOCKED_DOMAIN_SITES)


def _normalize_enabled(enabled_sites: Optional[Iterable[str]]) -> Optional[Set[str]]:
    if enabled_sites is None:
        return None
    return {s for s in enabled_sites if s in ALL_SITES}


def identify_blocked_host(
    raw_host: str,
    enabled_sites: Optional[Iterable[str]] = None,
) -> Optional[str]:
    host = raw_host.strip().lower().strip(".")
    if not host:
        return None
    allowed = _normalize_enabled(enabled_sites)
    for root, site_name in BLOCKED_DOMAIN_SITES:
        if allowed is not None and site_name not in allowed:
            continue
        if host == root or host.endswith("." + root):
            return site_name
    return None


def identify_blocked_url(
    raw_url: str,
    enabled_sites: Optional[Iterable[str]] = None,
) -> Optional[str]:
    trimmed = raw_url.strip()
    if not trimmed:
        return None
    if "://" not in trimmed:
        if any(ch.isspace() for ch in trimmed):
            return None
        trimmed = "https://" + trimmed
    parsed = urlparse(trimmed)
    if parsed.scheme.lower() not in ("http", "https"):
        return None
    host = parsed.hostname or ""
    return identify_blocked_host(host, enabled_sites=enabled_sites)


def is_blocked_host(
    raw_host: str,
    enabled_sites: Optional[Iterable[str]] = None,
) -> bool:
    return identify_blocked_host(raw_host, enabled_sites=enabled_sites) is not None


def is_blocked_url(
    raw_url: str,
    enabled_sites: Optional[Iterable[str]] = None,
) -> bool:
    return identify_blocked_url(raw_url, enabled_sites=enabled_sites) is not None
