"""Shared Redis connection-string normalization.

Azure Cache for Redis (portal / ``az redis``) emits its connection string in the
StackExchange.Redis format::

    <host>:<port>,password=<accesskey>,ssl=True,abortConnect=False

but the Python ``redis`` client's ``from_url()`` requires a URL with a scheme
(``redis://``, ``rediss://`` or ``unix://``). When the raw StackExchange string
is placed into ``KORENET_REDIS_URL`` / ``REDIS_CONNECTION_STRING`` verbatim,
``from_url()`` raises "Redis URL must specify one of the following schemes" and
every consumer silently falls back to its in-memory backend — so the managed
Azure Cache is never actually used.

``normalize_redis_url`` accepts either form and always returns a redis-py URL
(or ``""`` when nothing is configured), so callers can connect regardless of how
the secret was populated.
"""

from __future__ import annotations

import re
from urllib.parse import quote

_SCHEME_RE = re.compile(r"^(rediss?|unix)://", re.IGNORECASE)


def normalize_redis_url(raw: str | None) -> str:
    """Return a redis-py-compatible URL for ``raw``.

    - Empty / ``None`` -> ``""`` (Redis disabled).
    - Already a URL (``redis://`` / ``rediss://`` / ``unix://``) -> returned
      unchanged (after stripping surrounding whitespace).
    - Azure StackExchange format (``host:port,password=...,ssl=True``) ->
      converted to ``rediss://:<password>@<host>:<port>/0`` (``redis://`` and
      port 6379 when ``ssl=False``).
    - Anything else -> returned unchanged so the caller fails loudly rather than
      silently mis-parsing.
    """
    if not raw:
        return ""
    value = raw.strip()
    if _SCHEME_RE.match(value):
        return value

    parts = [p.strip() for p in value.split(",") if p.strip()]
    # Azure StackExchange format = host[:port] first, then comma-separated
    # key=value options (password=, ssl=, ...). Require an option-free first
    # segment and at least one following option; otherwise this is not a
    # recognizable Azure connection string and is returned unchanged.
    has_options = any("=" in segment for segment in parts[1:])
    if not parts or "=" in parts[0] or not has_options:
        return value

    host_port = parts[0]
    opts: dict[str, str] = {}
    for segment in parts[1:]:
        if "=" in segment:
            key, _, val = segment.partition("=")
            opts[key.strip().lower()] = val.strip()

    ssl_on = opts.get("ssl", "true").strip().lower() != "false"
    scheme = "rediss" if ssl_on else "redis"

    host, _, port = host_port.rpartition(":")
    if not host:  # no ':' in host_port
        host, port = host_port, ("6380" if ssl_on else "6379")

    password = opts.get("password", "")
    cred = f":{quote(password, safe='')}@" if password else ""
    return f"{scheme}://{cred}{host}:{port}/0"
