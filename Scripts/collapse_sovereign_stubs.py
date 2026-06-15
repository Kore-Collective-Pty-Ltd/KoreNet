#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Replace synthetic GFO/cross-integration/orchestrator stubs with ProductionEndpointHelper delegation."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROLLERS = ROOT / "KoreNet.API" / "Controllers"

STUB_MARKERS = (
    'BroadcastOperationAsync("gfo-execute"',
    'BroadcastOperationAsync("cross-integration-sync"',
    'BroadcastOperationAsync("orchestrator-execute"',
    "synced = true, targets",
    'executed = true, workflow = "complete"',
    "executed = true, operations",
    "crossIntegration = new",
    "lick = new { connected = true",
    'synced = true, targets = new[]',
<<<<<<< HEAD
=======
    "authenticated = true, variants",
    "visible = true, modes",
    "=> Ok(new { synced = true, service",
    "=> Ok(new { synced = true, targets",
    'omniversalBinding  = "OMEGA-777"',
    "executed           = true",
>>>>>>> origin/main
)

METHOD_OPS: dict[str, tuple[str, bool]] = {
    "GfoExecute": ("gfo/execute", True),
    "CrossIntegrationSync": ("cross-integration/sync", True),
    "OrchestratorExecute": ("orchestrator/execute", True),
    "GetCrossIntegrationStatus": ("payment/cross-integration/status", False),
    "CrossIntegrationStatus": ("payment/cross-integration/status", False),
<<<<<<< HEAD
}

=======
    "LickAuthenticate": ("lick/authenticate", True),
    "UvVisibility": ("uv/visibility", True),
}

METHOD_ROUTES = {name: op for name, (op, _) in METHOD_OPS.items()}

>>>>>>> origin/main
HELPER_USING = "using KoreNet.API.Helpers;"


def find_method_end(text: str, open_brace: int) -> int:
    depth = 0
    i = open_brace
    while i < len(text):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def ensure_helper_using(text: str) -> str:
    if "ProductionEndpointHelper" in text and HELPER_USING not in text:
        if "namespace KoreNet.API.Controllers" in text:
            return text.replace(
                "namespace KoreNet.API.Controllers",
                f"{HELPER_USING}\n\nnamespace KoreNet.API.Controllers",
                1,
            )
        return f"{HELPER_USING}\n{text}"
    return text


def build_replacement(method_name: str, operation: str, has_body: bool) -> str:
<<<<<<< HEAD
    if has_body:
        return (
            f"public async Task<IActionResult> {method_name}("
            f"[FromBody] object request, CancellationToken ct = default)\n"
            f"            => await ProductionEndpointHelper.ResolveAsync(this, \"{operation}\", request, ct);"
        )
    return (
        f"public async Task<IActionResult> {method_name}(CancellationToken ct = default)\n"
        f"            => await ProductionEndpointHelper.ResolveAsync(this, \"{operation}\", null, ct);"
=======
    route = METHOD_ROUTES.get(method_name, operation)
    signature = (
        "[FromBody] object request, CancellationToken ct = default"
        if has_body
        else "CancellationToken ct = default"
    )
    return (
        f'[HttpPost("{route}")]\n'
        f"    public async Task<IActionResult> {method_name}("
        f"{signature})\n"
        f'            => await ProductionEndpointHelper.ResolveAsync(this, "{operation}", '
        f'{"request" if has_body else "null"}, ct);'
>>>>>>> origin/main
    )


def read_controller_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


<<<<<<< HEAD
=======
def replace_oneliner_stubs(text: str) -> tuple[str, bool]:
    changed = False
    for method_name, (operation, has_body) in METHOD_OPS.items():
        pattern = re.compile(
            rf"(\[HttpPost[^\]]+\]\s*)?"
            rf"public\s+(?:async\s+)?(?:Task<IActionResult>|IActionResult)\s+{method_name}\s*\([^)]*\)\s*=>"
            rf"\s*Ok\([^;]+\);",
            re.MULTILINE,
        )
        replacement = build_replacement(method_name, operation, has_body)
        new_text, count = pattern.subn(replacement, text)
        if count:
            text = new_text
            changed = True
    return text, changed


def repair_missing_http_post_attributes(text: str) -> tuple[str, bool]:
    changed_any = False
    while True:
        lines = text.splitlines(keepends=True)
        inserted = False
        for idx, line in enumerate(lines):
            for method_name, route in METHOD_ROUTES.items():
                needle = f"public async Task<IActionResult> {method_name}("
                if needle not in line:
                    continue
                prev = lines[idx - 1] if idx > 0 else ""
                if f'[HttpPost("{route}")]' in prev:
                    continue
                indent = line[: len(line) - len(line.lstrip())]
                lines.insert(idx, f'{indent}[HttpPost("{route}")]\n')
                inserted = True
                changed_any = True
                break
            if inserted:
                break
        if not inserted:
            break
        text = "".join(lines)
    return text, changed_any


>>>>>>> origin/main
def process_file(path: Path) -> bool:
    original = read_controller_text(path)
    text = original
    changed = False

<<<<<<< HEAD
=======
    text, oneliner_changed = replace_oneliner_stubs(text)
    changed = changed or oneliner_changed

>>>>>>> origin/main
    for method_name, (operation, has_body) in METHOD_OPS.items():
        pattern = re.compile(
            rf"((?:public\s+)?(?:async\s+)?Task<IActionResult>\s+{method_name}\s*"
            rf"\([^)]*\)|public\s+IActionResult\s+{method_name}\s*\([^)]*\))"
            rf"\s*(?:=>[^;{{]+;|\{{)",
            re.MULTILINE,
        )
        for match in list(pattern.finditer(text)):
            start = match.start()
            segment = match.group(0)
            if "=>" in segment and "{" not in segment:
                body_start = text.find(";", match.end() - 1)
                if body_start < 0:
                    continue
<<<<<<< HEAD
                body = text[match.start(): body_start + 1]
                if not any(marker in body for marker in STUB_MARKERS):
                    continue
                replacement = build_replacement(method_name, operation, has_body)
                text = text[:start] + replacement + text[body_start + 1:]
=======
                body = text[match.start() : body_start + 1]
                if not any(marker in body for marker in STUB_MARKERS):
                    continue
                replacement = build_replacement(method_name, operation, has_body)
                text = text[:start] + replacement + text[body_start + 1 :]
>>>>>>> origin/main
                changed = True
                continue

            brace = text.find("{", match.end() - 1)
            if brace < 0:
                continue
            end = find_method_end(text, brace)
            if end < 0:
                continue
            body = text[start : end + 1]
            if not any(marker in body for marker in STUB_MARKERS):
                continue
            replacement = build_replacement(method_name, operation, has_body)
            text = text[:start] + replacement + text[end + 1 :]
            changed = True

    if changed:
        text = ensure_helper_using(text)
        path.write_text(text, encoding="utf-8", newline="\r\n" if "\r\n" in original else "\n")
    return changed


def main() -> None:
    updated = 0
    for path in sorted(CONTROLLERS.glob("*.cs")):
<<<<<<< HEAD
=======
        original = read_controller_text(path)
        text, repaired = repair_missing_http_post_attributes(original)
        if repaired:
            path.write_text(text, encoding="utf-8", newline="\r\n" if "\r\n" in original else "\n")
            print(f"repaired attrs: {path.name}")
>>>>>>> origin/main
        if process_file(path):
            updated += 1
            print(f"updated: {path.name}")
    print(f"done - {updated} controller files updated")


if __name__ == "__main__":
    main()
