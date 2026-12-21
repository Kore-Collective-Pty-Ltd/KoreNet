#!/usr/bin/env python3
"""Wire api/fastapi stub endpoints to korenet_infrastructure.api.dashboard_live."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FASTAPI_DIR = ROOT / "api" / "fastapi"

SKIP = {
    "control_plane_endpoints.py",
    "visibility_endpoints.py",
    "transaction_endpoints.py",
    "settlement_endpoints.py",
    "trade_finance_endpoints.py",
    "pipeline_endpoints.py",
    "quest_sovereign_endpoints.py",
    "crm_endpoints.py",
    "globalpassport_endpoints.py",
    "escrow_endpoints.py",
    "kip_endpoints.py",
    "orchestration_endpoints.py",
    "gbcc_sentinel_endpoints.py",
    "router_bootstrap.py",
    "simulation_guard.py",
    "sovereign_stack_live_proxy.py",
    "korenet_api_proxy.py",
    "gbcc_sentinel_live_proxy.py",
}

IMPORT_BLOCK = """from korenet_infrastructure.api.dashboard_live import (
    domain_from_module,
    live_action_ok,
    live_ok,
)
"""

HELPER_BLOCK_TEMPLATE = """
_MODULE_DOMAIN = domain_from_module("{stem}")


def _live(service: str, route: str, **kwargs):
    return live_ok(service, _MODULE_DOMAIN, route, version=VERSION, **kwargs)


def _live_post(service: str, route: str, body=None, **kwargs):
    params = dict(kwargs)
    if body is not None:
        params["body"] = body.model_dump() if hasattr(body, "model_dump") else body
    return live_action_ok(service, _MODULE_DOMAIN, route, version=VERSION, **params)
"""

DECORATOR_RE = re.compile(
    r"^@(?P<router>\w+)\.(?P<method>get|post|put|patch|delete)\(\s*[\"'](?P<path>[^\"']+)[\"']",
    re.MULTILINE,
)


def _service_name_from_stem(stem: str) -> str:
    name = stem.replace("_endpoints", "")
    if name.endswith("_dashboard"):
        return "".join(p.capitalize() for p in name.replace("_dashboard", "").split("_")) + "Dashboard"
    parts = name.split("_")
    return "".join(p.capitalize() for p in parts)


def _ensure_helpers(text: str, stem: str) -> str:
    if "_MODULE_DOMAIN = domain_from_module" in text:
        return text
    if "from korenet_infrastructure.api.dashboard_live import" not in text:
        if "from __future__ import annotations" in text:
            text = text.replace(
                "from __future__ import annotations\n",
                "from __future__ import annotations\n" + IMPORT_BLOCK,
                1,
            )
        else:
            text = IMPORT_BLOCK + text
    helper = HELPER_BLOCK_TEMPLATE.format(stem=stem)
    marker = "def _ok("
    if marker in text:
        return text.replace(marker, helper + "\n" + marker, 1)
    return text + helper


def _extract_service_from_return(block: str, default: str) -> str:
    m = re.search(r'service\s*=\s*["\']([^"\']+)["\']', block)
    return m.group(1) if m else default


def _path_params(path: str) -> list[str]:
    return re.findall(r"\{(\w+)\}", path)


def upgrade_file(path: Path, dry_run: bool = False) -> bool:
    if path.name in SKIP:
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    if "live_ok(" in text or "live_payload(" in text:
        return False
    if 'VERSION = "7.7.7"' not in text and "def _ok(" not in text:
        return False

    stem = path.stem
    default_service = _service_name_from_stem(stem)
    text = _ensure_helpers(text, stem)

    # Find all route handlers
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    i = 0
    changed = False
    while i < len(lines):
        line = lines[i]
        dec_match = DECORATOR_RE.match(line.strip())
        if dec_match and dec_match.group("method") in ("get", "post", "put", "patch", "delete"):
            method = dec_match.group("method")
            route_path = dec_match.group("path")
            # skip health/readiness
            if route_path in ("/health", "/readiness"):
                out.append(line)
                i += 1
                continue
            # collect function block
            block = [line]
            i += 1
            while i < len(lines) and not lines[i].startswith("@") and not (
                lines[i].startswith("def ") and i > 0 and not lines[i - 1].strip().startswith("@")
            ):
                if lines[i].startswith("@router") or lines[i].startswith("@") and ".get(" in lines[i]:
                    break
                if lines[i].startswith("# ---"):
                    break
                block.append(lines[i])
                i += 1
                if lines[i - 1].strip() and not lines[i - 1].rstrip().endswith(":"):
                    if "return " in lines[i - 1]:
                        break
            block_text = "".join(block)
            if "return _ok(" not in block_text and "return _live(" not in block_text:
                out.extend(block)
                continue

            # parse function signature
            sig_match = re.search(r"async def (\w+)\(([^)]*)\)", block_text)
            if not sig_match:
                out.extend(block)
                continue
            func_name = sig_match.group(1)
            sig_params = sig_match.group(2)
            service = _extract_service_from_return(block_text, default_service)
            path_params = _path_params(route_path)
            kwargs_parts = []
            for p in path_params:
                kwargs_parts.append(f"{p}={p}")
            kwargs = ", ".join(kwargs_parts)
            kwargs_suffix = f", {kwargs}" if kwargs else ""

            if method == "get":
                if route_path in ("/health",):
                    new_return = f'    return _live("{service}", "health"{kwargs_suffix})\n'
                else:
                    route_arg = route_path.lstrip("/")
                    new_return = f'    return _live("{service}", "{route_arg}"{kwargs_suffix})\n'
            else:
                route_arg = route_path.lstrip("/")
                has_body = "body" in sig_params or "Body" in sig_params
                if has_body:
                    new_return = (
                        f'    return _live_post("{service}", "{route_arg}", body=body{kwargs_suffix})\n'
                    )
                else:
                    new_return = f'    return _live_post("{service}", "{route_arg}"{kwargs_suffix})\n'

            # rebuild block keeping signature, replace body
            new_block = []
            in_body = False
            for bl in block:
                if bl.strip().startswith("async def "):
                    new_block.append(bl)
                    in_body = True
                    continue
                if in_body:
                    if bl.strip().startswith("return _ok("):
                        new_block.append(new_return)
                        changed = True
                        continue
                    if bl.strip().startswith("return "):
                        continue
                    if not bl.strip():
                        continue
                new_block.append(bl)
            if in_body and not any("return _live" in b for b in new_block):
                new_block.append(new_return)
                changed = True
            out.extend(new_block)
            continue

        out.append(line)
        i += 1

    if not changed:
        return False
    new_text = "".join(out)
    if dry_run:
        print(f"Would upgrade {path.name}")
        return True
    path.write_text(new_text, encoding="utf-8")
    print(f"Upgraded {path.name}")
    return True


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    count = 0
    for path in sorted(FASTAPI_DIR.glob("*_endpoints.py")):
        if upgrade_file(path, dry_run=dry_run):
            count += 1
    print(f"Done: {count} files {'would be ' if dry_run else ''}upgraded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
