"""Validate the agent manifest fleet. Exits non-zero on any violation.

Guards the invariants that external rewrites have repeatedly broken: stripped
tool grants (including the PNR/arming gate servers), lost governance, and
duplicate tool entries. Run in CI or pre-commit.
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

AGENTS = pathlib.Path(".github/agents")
GOVERNANCE_MARKER = "korenet:governance:v777"
HUMAN_AUTHORITY_MARKER = "korenet:human-authority:v1"
# `auto` = gateway selects per request (Fable 5.1 -> Opus 5.5 -> model-router ->
# gpt-6-astra). Concrete names are still allowed as an explicit per-agent pin.
ALLOWED_MODELS = {
    "auto",
    "claude-fable-5-1",
    "claude-opus-5-5",
    "gpt-6-astra",
    "model-router",
    "claude-opus-5",
    "gpt-5.4-pro",
}
REQUIRED_FRONTMATTER = {"name", "description", "model", "version", "tools"}

# AGENTS.md -> "Authorized Go-Live Orchestration Agents". The whole golive
# server is gated, so holders must match this set exactly.
GOLIVE_AUTHORISED = {
    "sovereign-cloud",
    "copilot-prime",
    "the-commander",
    "benjii-prime",
    "bob-the-builder",
    "autonomous-operator",
}

# Servers whose loss previously went unnoticed: the gate/arming surface.
CRITICAL_SERVERS = {
    "koreops-mcp/*",
    "kors-mcp/*",
    "pnr-mcp/*",
    "golive-mcp/*",
    "gbcc-mcp/*",
    "sovereign-signing-mcp/*",
}


def tools_of(text: str) -> list[str] | None:
    m = re.search(r"^tools:\s*\[", text, re.M)
    if not m:
        return None
    i = m.end() - 1
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "[":
            depth += 1
        elif text[j] == "]":
            depth -= 1
            if depth == 0:
                return [
                    t.strip().strip("'\"")
                    for t in text[i + 1 : j].split(",")
                    if t.strip()
                ]
    return None


def head_blob(path: str) -> str:
    r = subprocess.run(
        ["git", "show", f"HEAD:{path}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return r.stdout if r.returncode == 0 else ""


def main() -> int:
    failures: list[str] = []
    golive_holders: set[str] = set()

    manifests = sorted(AGENTS.glob("*.agent.md"))
    if not manifests:
        print("no manifests found", file=sys.stderr)
        return 1

    for p in manifests:
        name = p.name.replace(".agent.md", "")
        text = p.read_text(encoding="utf-8")

        fm = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
        if not fm:
            failures.append(f"{name}: no YAML frontmatter")
            continue

        frontmatter = None
        try:
            import yaml

            frontmatter = yaml.safe_load(fm.group(1))
        except ImportError:
            pass
        except Exception as e:
            failures.append(f"{name}: frontmatter does not parse - {str(e)[:70]}")

        if frontmatter is not None:
            if not isinstance(frontmatter, dict):
                failures.append(f"{name}: frontmatter must be a YAML object")
            else:
                missing_keys = REQUIRED_FRONTMATTER - set(frontmatter)
                if missing_keys:
                    failures.append(
                        f"{name}: missing frontmatter keys -> {sorted(missing_keys)}"
                    )
                description = frontmatter.get("description")
                if not isinstance(description, str) or not description.strip():
                    failures.append(f"{name}: description must be a non-empty string")
                declared_name = frontmatter.get("name")
                if not isinstance(declared_name, str) or not declared_name.strip():
                    failures.append(f"{name}: name must be a non-empty string")

        marker_count = text.count(GOVERNANCE_MARKER)
        if marker_count == 0:
            failures.append(
                f"{name}: governance block missing (run propagate_agent_governance.py)"
            )
        elif marker_count > 1:
            failures.append(f"{name}: governance block duplicated {marker_count} times")

        human_count = text.count(HUMAN_AUTHORITY_MARKER)
        if human_count == 0:
            failures.append(
                f"{name}: human-authority block missing (run propagate_agent_governance.py)"
            )
        elif human_count > 1:
            failures.append(
                f"{name}: human-authority block duplicated {human_count} times"
            )

        model = re.search(r"^model:\s*(\S+)", fm.group(1), re.M)
        if not model:
            failures.append(f"{name}: no model key")
        elif model.group(1) not in ALLOWED_MODELS:
            failures.append(
                f"{name}: model '{model.group(1)}' not in {sorted(ALLOWED_MODELS)}"
            )

        if not re.search(r"^version:\s*\S+", fm.group(1), re.M):
            failures.append(f"{name}: no version key")

        tools = tools_of(text)
        if tools is None:
            failures.append(f"{name}: no inline 'tools: [...]' array")
            continue

        dupes = len(tools) - len(set(tools))
        if dupes:
            failures.append(f"{name}: {dupes} duplicate tool entries")
        invalid_tools = [
            tool for tool in tools if not tool or any(char.isspace() for char in tool)
        ]
        if invalid_tools:
            failures.append(f"{name}: invalid tool entries -> {invalid_tools[:5]}")

        if "golive-mcp/*" in tools:
            golive_holders.add(name)

        # Grant regression against the committed state is the corruption signature.
        prior = tools_of(head_blob(f".github/agents/{p.name}"))
        if prior:
            lost = set(prior) - set(tools)
            critical_lost = lost & CRITICAL_SERVERS
            if critical_lost:
                failures.append(
                    f"{name}: LOST GATE SERVERS vs HEAD -> {sorted(critical_lost)}"
                )
            elif len(lost) > 5:
                failures.append(
                    f"{name}: lost {len(lost)} tool grants vs HEAD -> {sorted(lost)[:5]}"
                )

    if golive_holders != GOLIVE_AUTHORISED:
        extra = golive_holders - GOLIVE_AUTHORISED
        missing = GOLIVE_AUTHORISED - golive_holders
        if extra:
            failures.append(f"golive-mcp held by UNAUTHORISED agents: {sorted(extra)}")
        if missing:
            failures.append(
                f"golive-mcp missing from authorised agents: {sorted(missing)}"
            )

    print(f"validated {len(manifests)} agent manifests")
    if failures:
        print(f"\nFAILED ({len(failures)}):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("all invariants hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
