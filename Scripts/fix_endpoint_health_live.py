#!/usr/bin/env python3
"""Wire FastAPI dashboard health/readiness to live fail-gated resolvers."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FASTAPI_DIR = ROOT / "api" / "fastapi"

HEALTH_RE = re.compile(
    r"(@[\w.]+\.get\(\"/health\"\)\s*\n"
    r"async def \w+\(\):\s*\n?"
    r"\s*)return _ok\(service=\"([^\"]+)\", state=\"LIVE\"\)",
    re.MULTILINE,
)

HEALTH_INLINE_RE = re.compile(
    r"(@router\.get\(\"/health\"\)\s*\n"
    r"async def health\(\): )return _ok\(service=\"([^\"]+)\", state=\"LIVE\"\)",
    re.MULTILINE,
)

READINESS_RE = re.compile(
    r"(@[\w.]+\.get\(\"/readiness\"\)\s*\n"
    r"async def \w+\(\):\s*\n?"
    r"\s*)return \{\"ready\": True, \"service\": \"([^\"]+)\"\}",
    re.MULTILINE,
)

READINESS_INLINE_RE = re.compile(
    r"(@router\.get\(\"/readiness\"\)\s*\n"
    r"async def readiness\(\): )return \{\"ready\": True, \"service\": \"([^\"]+)\"\}",
    re.MULTILINE,
)


def _ensure_imports(text: str) -> str:
    if "live_health" in text and "live_readiness" in text:
        return text
    if "from korenet_infrastructure.api.dashboard_live import" in text:
        text = text.replace(
            "    live_action_ok,\n    live_ok,\n)",
            "    live_action_ok,\n    live_health,\n    live_ok,\n    live_readiness,\n)",
        )
        if "live_health" not in text:
            text = text.replace(
                "    live_ok,\n)",
                "    live_health,\n    live_ok,\n    live_readiness,\n)",
            )
        return text
    return text


def _module_domain_from_file(path: Path, text: str) -> str:
    m = re.search(r'_MODULE_DOMAIN = domain_from_module\("([^"]+)"\)', text)
    if m:
        stem = m.group(1)
    else:
        stem = path.stem
    name = stem.replace("_endpoints", "")
    if name.endswith("_dashboard"):
        return name.replace("_", "-")
    if name == "treasury_hub":
        return "treasury-hub"
    if name in ("superadmin", "admin", "unified", "bpm"):
        return name
    return name.replace("_", "-")


def patch_file(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    original = text
    if "_ok(" not in text and '"ready": True' not in text:
        return False

    text = _ensure_imports(text)
    domain = _module_domain_from_file(path, text)

    def health_repl_router(m: re.Match) -> str:
        service = m.group(2)
        return f'{m.group(1)}return live_health("{service}", "{domain}")'

    def health_repl_inline(m: re.Match) -> str:
        service = m.group(2)
        return f'{m.group(1)}return live_health("{service}", "{domain}")'

    def readiness_repl(m: re.Match) -> str:
        service = m.group(2)
        return f'{m.group(1)}return live_readiness("{service}", "{domain}")'

    text = HEALTH_RE.sub(health_repl_router, text)
    text = HEALTH_INLINE_RE.sub(health_repl_inline, text)
    text = READINESS_RE.sub(readiness_repl, text)
    text = READINESS_INLINE_RE.sub(readiness_repl, text)

    if text != original:
        path.write_text(text, encoding="utf-8")
        return True
    return False


def main() -> None:
    changed = 0
    for path in sorted(FASTAPI_DIR.glob("*_endpoints.py")):
        if patch_file(path):
            print(f"patched {path.name}")
            changed += 1
    print(f"done: {changed} files")


if __name__ == "__main__":
    main()
