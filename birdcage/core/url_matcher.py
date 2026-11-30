from urllib.parse import urlparse

BLOCKED_ROOT_DOMAINS = (
    "x.com",
    "twitter.com",
    "instagram.com",
    "facebook.com",
    "fb.com",
    "tiktok.com",
)


def is_blocked_host(raw_host: str) -> bool:
    host = raw_host.strip().lower().strip(".")
    if not host:
        return False
    for root in BLOCKED_ROOT_DOMAINS:
        if host == root or host.endswith("." + root):
            return True
    return False


def is_blocked_url(raw_url: str) -> bool:
    trimmed = raw_url.strip()
    if not trimmed:
        return False
    if "://" not in trimmed:
        if any(ch.isspace() for ch in trimmed):
            return False
        trimmed = "https://" + trimmed
    parsed = urlparse(trimmed)
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    host = parsed.hostname or ""
    return is_blocked_host(host)
