"""Seed the K-ALEF agent registry from agent-registry.v1.yaml.

Usage:
  KALEF_URL=http://localhost:8080 python config/kalef/seed_registry.py
  KALEF_URL=http://localhost:8080 python config/kalef/seed_registry.py --dry-run

Registers every declared agent via POST /api/v1/agents then activates the
fleet/service agents (external agents stay REGISTERED — they participate
through their provider adapters, not KoreNet activation).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

import yaml

KALEF_URL = os.getenv("KALEF_URL", "http://localhost:8080").rstrip("/")
SEED = Path(__file__).with_name("agent-registry.v1.yaml")


def _post(path: str, body: dict) -> dict:
    req = urllib.request.Request(
        f"{KALEF_URL}{path}", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())


def main() -> int:
    dry = "--dry-run" in sys.argv
    spec = yaml.safe_load(SEED.read_text(encoding="utf-8"))
    defaults = spec.get("defaults") or {}
    ok = skipped = failed = 0
    for a in spec["agents"]:
        body = {**defaults, **{k: v for k, v in a.items()
                               if k not in ("manifest", "note")},
                "actor": "kalef-seed"}
        if dry:
            print(f"[dry] register {body['agentId']} ({body.get('kind')})")
            ok += 1
            continue
        try:
            _post("/api/v1/agents", body)
            if body.get("kind") != "external":
                _post(
                    f"/api/v1/agents/{body['agentId']}/activate?actor=kalef-seed",
                    {},
                )
            ok += 1
            print(f"[ok] {body['agentId']}")
        except Exception as exc:
            failed += 1
            print(f"[fail] {body['agentId']}: {exc}", file=sys.stderr)
    print(f"done: {ok} registered, {skipped} skipped, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
