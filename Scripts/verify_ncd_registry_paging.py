#!/usr/bin/env python3
"""Verify NCD portal registry no longer uses client-side paging."""
import json
import urllib.request

BASE = "https://ncd.korenet.cloud"


def main() -> None:
    with urllib.request.urlopen(f"{BASE}/api/instruments", timeout=120) as r:
        api = json.loads(r.read())
    count = api.get("count") or len(api.get("instruments") or [])
    print("instrument_count", count)

    with urllib.request.urlopen(f"{BASE}/", timeout=60) as r:
        html = r.read().decode("utf-8", "replace")

    checks = {
        "showMoreRegistry_absent": "showMoreRegistry" not in html,
        "_registryRenderLimit_absent": "_registryRenderLimit" not in html,
        "no_client_paging_comment": "no client paging" in html,
        "full_forEach_render": "instruments.forEach(function(m)" in html,
        "no_showing_x_of_y": not (
            "Showing " in html and " of " in html and "instruments</p>" in html
        ),
    }
    for name, ok in checks.items():
        print(name, ok)
    if not all(checks.values()):
        raise SystemExit(1)
    print("OK: registry renders all instruments without Show more paging")


if __name__ == "__main__":
    main()
