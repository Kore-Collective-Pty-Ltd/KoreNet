"""Scan repo for URLs whose host is not a canonical KoreNet domain."""
from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_SUFFIXES = (
    "korenet.cloud",
    "korecollective.co.za",
    "korenet.vip",
    "korechain.cloud",
)
SKIP_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".venv",
    "venv",
    "packages",
    "bin",
    "obj",
    ".next",
    "coverage",
    ".pytest_cache",
    "target",
    "vendor",
}
SKIP_EXT = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".svg",
    ".mp4",
    ".mp3",
    ".lock",
    ".min.js",
    ".map",
    ".dll",
    ".exe",
    ".pdb",
    ".wasm",
    ".bin",
    ".dat",
    ".pem",
    ".crt",
    ".key",
    ".pfx",
}
URL_RE = re.compile(r"https?://[^\s\"'<>\\)]+", re.I)


def allowed(host: str) -> bool:
    if not host:
        return True
    host = host.lower().split(":")[0]
    if host in ("localhost", "127.0.0.1", "0.0.0.0"):
        return True
    if host.endswith(".svc.cluster.local") or host.endswith(".svc"):
        return True
    if host.endswith(".internal"):
        return True
    for suffix in ALLOWED_SUFFIXES:
        if host == suffix or host.endswith("." + suffix):
            return True
    return False


def main() -> None:
    results: dict[str, set[str]] = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            ext = Path(fn).suffix.lower()
            if ext in SKIP_EXT:
                continue
            fp = Path(dirpath) / fn
            try:
                if fp.stat().st_size > 2_000_000:
                    continue
                text = fp.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for match in URL_RE.finditer(text):
                url = match.group(0).rstrip(".,;)]}\"'")
                try:
                    host = urlparse(url).hostname or ""
                except ValueError:
                    continue
                if not allowed(host):
                    results.setdefault(url, set()).add(str(fp.relative_to(ROOT)))

    by_domain: dict[str, list[tuple[str, list[str], int]]] = {}
    for url, files in sorted(results.items()):
        host = (urlparse(url).hostname or "").lower()
        by_domain.setdefault(host, []).append((url, sorted(files)[:3], len(files)))

    print("=== NON-CANONICAL EXTERNAL URLS BY DOMAIN ===")
    print(f"Allowed: {', '.join(ALLOWED_SUFFIXES)}")
    print()
    for host in sorted(by_domain, key=lambda h: (-len(by_domain[h]), h)):
        entries = by_domain[host]
        print(f"## {host} ({len(entries)} unique URLs)")
        for url, files, count in entries[:20]:
            print(f"  {url}")
            for file_path in files:
                print(f"    - {file_path}")
            if count > 3:
                print(f"    ... +{count - 3} more files")
        if len(entries) > 20:
            print(f"  ... +{len(entries) - 20} more URLs on this domain")
        print()

    print(f"TOTAL: {len(results)} unique non-canonical URLs")


if __name__ == "__main__":
    main()
