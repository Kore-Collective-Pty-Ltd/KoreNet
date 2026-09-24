"""List user-facing URLs not on canonical KoreNet domains."""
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
FOCUS_DIRS = (
    "services",
    "korenet_portal",
    "korenet_infrastructure",
    "KoreNet.API",
    "config",
    "k8s",
    "Infrastructure/k8s",
    "manifests",
    "Scripts",
    "Education.Module",
    "docs",
)
SKIP_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".lock", ".min.js", ".map", ".dll", ".exe", ".wasm", ".bin", ".pem", ".crt", ".key", ".pfx", ".svg"}
SKIP_HOST_SUFFIXES = (
    "microsoftonline.com",
    "microsoft.com",
    "office.com",
    "office365.com",
    "graph.microsoft.com",
    "azure.com",
    "azurecr.io",
    "azurewebsites.net",
    "azure.net",
    "windows.net",
    "github.com",
    "cdnjs.cloudflare.com",
    "w3.org",
    "isin.org",
    "anna-web.org",
    "svc.cluster.local",
    "localhost",
    "127.0.0.1",
    "build.nvidia.com",
    "infura.io",
    "registry.npmjs.org",
)
URL_RE = re.compile(r"https?://[^\s\"'<>\\)]+", re.I)


def allowed(host: str) -> bool:
    host = host.lower().split(":")[0]
    for suffix in ALLOWED_SUFFIXES:
        if host == suffix or host.endswith("." + suffix):
            return True
    return False


def skip_host(host: str) -> bool:
    host = host.lower()
    if not host or host == "+":
        return True
    for suffix in SKIP_HOST_SUFFIXES:
        if host == suffix or host.endswith("." + suffix):
            return True
    return False


def main() -> None:
    results: dict[str, set[str]] = {}
    for rel in FOCUS_DIRS:
        base = ROOT / rel
        if not base.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", "__pycache__", "dist", "build"}]
            for fn in filenames:
                if Path(fn).suffix.lower() in SKIP_EXT:
                    continue
                fp = Path(dirpath) / fn
                try:
                    if fp.stat().st_size > 1_500_000:
                        continue
                    text = fp.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                if "korenet.io/" in text and "https://" not in text.split("korenet.io/")[0][-20:]:
                    pass  # skip k8s annotation keys only files handled per-url
                for match in URL_RE.finditer(text):
                    url = match.group(0).rstrip(".,;)]}\"'`")
                    try:
                        host = urlparse(url).hostname or ""
                    except ValueError:
                        continue
                    if skip_host(host) or allowed(host):
                        continue
                    if "{" in url or "${" in url or "`" in url:
                        continue
                    if host.endswith(".io") and host.startswith("korenet.io"):
                        continue  # annotation namespace, not URL
                    results.setdefault(url, set()).add(str(fp.relative_to(ROOT)))

    by_domain: dict[str, list[tuple[str, list[str]]]] = {}
    for url, files in sorted(results.items()):
        host = (urlparse(url).hostname or "").lower()
        by_domain.setdefault(host, []).append((url, sorted(files)))

    print("=== NON-CANONICAL USER-FACING / CONFIG URLS ===")
    print("Canonical: korenet.cloud, korecollective.co.za, korenet.vip, korechain.cloud\n")
    for host in sorted(by_domain, key=lambda h: (-len(by_domain[h]), h)):
        entries = by_domain[host]
        print(f"## {host} ({len(entries)})")
        for url, files in entries[:25]:
            print(f"  {url}")
            for f in files[:2]:
                print(f"    -> {f}")
            if len(files) > 2:
                print(f"    ... +{len(files)-2} files")
        if len(entries) > 25:
            print(f"  ... +{len(entries)-25} more")
        print()
    print(f"TOTAL: {len(results)} URLs across {len(by_domain)} domains")


if __name__ == "__main__":
    main()
