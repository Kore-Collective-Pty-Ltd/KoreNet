#!/usr/bin/env python3
"""Replace synthetic 503 health/readiness stubs and ProductionEndpointUnavailable bodies."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROLLERS = ROOT / "KoreNet.API" / "Controllers"

HEALTH_ARROW = re.compile(
    r'=>\s*StatusCode\(503,\s*new\s*\{\s*success\s*=\s*false,\s*error\s*=\s*"Live health endpoint unavailable\. Synthetic responses are disabled\.",\s*timestamp\s*=\s*DateTime\.UtcNow\s*\}\);'
)
READINESS_ARROW = re.compile(
    r'=>\s*StatusCode\(503,\s*new\s*\{\s*success\s*=\s*false,\s*error\s*=\s*"Live readiness endpoint unavailable\. Synthetic responses are disabled\.",\s*timestamp\s*=\s*DateTime\.UtcNow\s*\}\);'
)
HEALTH_RETURN = re.compile(
    r'return\s+StatusCode\(503,\s*new\s*\{\s*success\s*=\s*false,\s*error\s*=\s*"Live health endpoint unavailable\. Synthetic responses are disabled\.",\s*timestamp\s*=\s*DateTime\.UtcNow\s*\}\);'
)
READINESS_RETURN = re.compile(
    r'return\s+StatusCode\(503,\s*new\s*\{\s*success\s*=\s*false,\s*error\s*=\s*"Live readiness endpoint unavailable\. Synthetic responses are disabled\.",\s*timestamp\s*=\s*DateTime\.UtcNow\s*\}\);'
)
PROVIDER_HEALTH = re.compile(
    r'=>\s*StatusCode\(503,\s*new\s*\{\s*success\s*=\s*false,\s*status\s*=\s*"NOT_CONFIGURED",\s*isSimulated\s*=\s*false,\s*error\s*=\s*"Live (\w[\w ]*) health endpoint unavailable\. Synthetic responses are disabled\.",\s*timestamp\s*=\s*DateTime\.UtcNow\s*\}\);'
)

PRODUCTION_METHOD = re.compile(
    r"private IActionResult ProductionEndpointUnavailable\(string operation\)\s*\{.*?return StatusCode\(503,.*?\);\s*\}",
    re.DOTALL,
)

PRODUCTION_METHOD_ALT = re.compile(
    r"private IActionResult ProductionEndpointUnavailable\(string operation\)\s*\{\s*"
    r"return StatusCode\(StatusCodes\.Status503ServiceUnavailable,.*?\);\s*\}",
    re.DOTALL,
)

PRODUCTION_REPLACEMENT = """private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);"""

PRODUCTION_RESOLVER_ARROW = re.compile(
    r"private IActionResult ProductionEndpointUnavailable\(string operation\)\s*=>\s*"
    r"HttpContext\.RequestServices\.GetRequiredService<KoreNet\.API\.Services\.IProductionEndpointResolver>\(\)\s*"
    r"\.Resolve\(operation,\s*KoreNet\.API\.Helpers\.LiveHealthResponses\.ServiceName\(this\)\);"
)

USING_DI = "using Microsoft.Extensions.DependencyInjection;"
USING_HELPERS = "using KoreNet.API.Helpers;"


def ensure_usings(text: str) -> str:
    if "ProductionEndpointUnavailable" in text or "LiveHealthResponses" in text:
        if USING_DI not in text:
            text = text.replace("using Microsoft.AspNetCore.Mvc;", f"using Microsoft.AspNetCore.Mvc;\n{USING_DI}")
        if USING_HELPERS not in text and "LiveHealthResponses" in text:
            text = text.replace("using Microsoft.AspNetCore.Mvc;", f"using Microsoft.AspNetCore.Mvc;\n{USING_HELPERS}")
    return text


def transform(text: str) -> tuple[str, int]:
    changes = 0
    new_text, n = HEALTH_ARROW.subn("=> KoreNet.API.Helpers.LiveHealthResponses.Health(this);", text)
    changes += n
    new_text, n = READINESS_ARROW.subn("=> KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);", new_text)
    changes += n
    new_text, n = HEALTH_RETURN.subn("return KoreNet.API.Helpers.LiveHealthResponses.Health(this);", new_text)
    changes += n
    new_text, n = READINESS_RETURN.subn("return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);", new_text)
    changes += n

    def provider_repl(match: re.Match[str]) -> str:
        provider = match.group(1).strip()
        return f'=> KoreNet.API.Helpers.LiveHealthResponses.ProviderHealth("{provider}");'

    new_text, n = PROVIDER_HEALTH.subn(provider_repl, new_text)
    changes += n

    if "private IActionResult ProductionEndpointUnavailable(string operation)" in new_text:
        new_text2, n = PRODUCTION_RESOLVER_ARROW.subn(PRODUCTION_REPLACEMENT, new_text)
        if n:
            changes += n
            new_text = new_text2
        new_text2, n = PRODUCTION_METHOD.subn(PRODUCTION_REPLACEMENT, new_text)
        if n:
            changes += n
            new_text = new_text2
        new_text2, n = PRODUCTION_METHOD_ALT.subn(PRODUCTION_REPLACEMENT, new_text)
        if n:
            changes += n
            new_text = new_text2

    if "ProductionEndpointHelper" in new_text:
        helper_using = "using KoreNet.API.Helpers;"
        if helper_using not in new_text:
            new_text = new_text.replace("using Microsoft.AspNetCore.Mvc;", f"using Microsoft.AspNetCore.Mvc;\n{helper_using}")

    new_text = ensure_usings(new_text)
    return new_text, changes


def main() -> None:
    total_files = 0
    total_changes = 0
    for path in CONTROLLERS.rglob("*.cs"):
        original = path.read_text(encoding="utf-8", errors="replace")
        updated, changes = transform(original)
        if changes:
            path.write_text(updated, encoding="utf-8")
            total_files += 1
            total_changes += changes
            print(f"{path.relative_to(ROOT)}: {changes} replacements")
    print(f"Done. {total_files} files, {total_changes} replacements.")


if __name__ == "__main__":
    main()
