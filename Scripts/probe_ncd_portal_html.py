#!/usr/bin/env python3
"""Probe NCD portal HTML/JS and API from production."""
import json
import re
import urllib.request

BASE = "https://ncd.korenet.cloud"


def main() -> None:
    with urllib.request.urlopen(f"{BASE}/health", timeout=60) as r:
        health = json.loads(r.read())
    print("health", health)

    with urllib.request.urlopen(f"{BASE}/api/instruments", timeout=120) as r:
        api = json.loads(r.read())
    print("api count", api.get("count"), "instruments", len(api.get("instruments") or []))

    with urllib.request.urlopen(f"{BASE}/", timeout=60) as r:
        html = r.read().decode("utf-8", "replace")
    print("html len", len(html))
    print("has loadRegistry", "function loadRegistry" in html)
    print("has DOMContentLoaded", "DOMContentLoaded" in html)
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, re.S | re.I)
    print("script blocks", len(scripts))
    for i, s in enumerate(scripts):
        if len(s.strip()) > 50:
            print(f"  script[{i}] chars={len(s)}")
    # Broken motion.div only affects analytics innerHTML string
    print("motion.div in page", "motion.div" in html)


if __name__ == "__main__":
    main()
