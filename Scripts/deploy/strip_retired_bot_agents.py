#!/usr/bin/env python3
"""Remove the retired Benjii / GeneralBenjii bot entries from the teams-integration
values and renumber the BotAgents__N__ env indices so they stay contiguous.

Both personas were merged into Benjii Prime (see AGENTS.md) and neither appId
exists in Entra, so they can never authenticate — they only generate noise.

.NET binds BotAgents__N__ as an array by contiguous index; a gap silently
truncates the list, so renumbering is mandatory, not cosmetic.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

RETIRED_APP_IDS = {
    "7178fbe6-a8a9-4637-b28b-89f55ee03307",  # Benjii  -> merged into Benjii Prime
    "4e87a6ca-db47-4fbe-ad55-f8633d2c1823",  # GeneralBenjii -> merged into Benjii Prime
}
RETIRED_SLUGS = {"benjii", "general-benjii", "generalbenjii"}

APPID_RE = re.compile(r"^(\s*)- name: BotAgents__(\d+)__AppId\s*$")
PASSWORD_RE = re.compile(r"^\s*- name: BotAgents__(\d+)__AppPassword\s*$")
VALUE_RE = re.compile(r"^\s*value:\s*(\S+)\s*$")


def strip_env_blocks(lines: list[str]) -> tuple[list[str], int]:
    """Drop the AppId+AppPassword pair for each retired bot, then renumber."""
    out: list[str] = []
    removed = 0
    i = 0
    while i < len(lines):
        m = APPID_RE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue

        value_match = VALUE_RE.match(lines[i + 1]) if i + 1 < len(lines) else None
        app_id = value_match.group(1) if value_match else None
        if app_id not in RETIRED_APP_IDS:
            out.append(lines[i])
            i += 1
            continue

        # Skip this AppId line + its value, then the whole AppPassword block,
        # which runs until the next "- name:" at the same indent.
        i += 2
        if i < len(lines) and PASSWORD_RE.match(lines[i]):
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith("- name:"):
                i += 1
        removed += 1
    return out, removed


def renumber(lines: list[str]) -> list[str]:
    counter = 0
    index_map: dict[str, int] = {}
    out: list[str] = []
    for line in lines:
        m = re.match(r"^(\s*- name: BotAgents__)(\d+)(__AppId\s*)$", line)
        if m:
            index_map[m.group(2)] = counter
            out.append(f"{m.group(1)}{counter}{m.group(3)}")
            counter += 1
            continue
        m = re.match(r"^(\s*- name: BotAgents__)(\d+)(__AppPassword\s*)$", line)
        if m:
            mapped = index_map.get(m.group(2))
            if mapped is None:
                raise SystemExit(f"orphan AppPassword index {m.group(2)}")
            out.append(f"{m.group(1)}{mapped}{m.group(3)}")
            continue
        out.append(line)
    return out


def strip_agent_entries(lines: list[str]) -> tuple[list[str], int]:
    """Remove matching entries from the botAgents.agents list."""
    out: list[str] = []
    removed = 0
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)- slug:\s*(\S+)\s*$", lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue

        indent, slug = m.group(1), m.group(2)
        block = [lines[i]]
        j = i + 1
        while j < len(lines) and not re.match(rf"^{indent}- ", lines[j]):
            if lines[j].strip() and not lines[j].startswith(indent + "  "):
                break
            block.append(lines[j])
            j += 1

        block_text = "\n".join(block)
        drop = slug.lower() in RETIRED_SLUGS or any(
            app_id in block_text for app_id in RETIRED_APP_IDS
        )
        if drop:
            removed += 1
        else:
            out.extend(block)
        i = j
    return out, removed


def main() -> int:
    path = Path(sys.argv[1])
    # Read bytes: read_text() applies universal newlines and would hide CRLF,
    # rewriting the whole file with LF and burying the real change.
    raw = path.read_bytes()
    original = raw.decode("utf-8")
    newline = "\r\n" if "\r\n" in original else "\n"
    lines = original.splitlines()

    lines, env_removed = strip_env_blocks(lines)
    lines = renumber(lines)
    lines, agent_removed = strip_agent_entries(lines)

    result = newline.join(lines) + (newline if original.endswith(("\n", "\r")) else "")
    path.write_bytes(result.encode("utf-8"))

    indices = [int(x) for x in re.findall(r"BotAgents__(\d+)__AppId", result)]
    print(f"env blocks removed   : {env_removed}")
    print(f"agent entries removed: {agent_removed}")
    print(f"remaining bot entries: {len(indices)}")
    print(f"contiguous 0..n      : {indices == list(range(len(indices)))}")
    for app_id in RETIRED_APP_IDS:
        print(f"{app_id} still present: {app_id in result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
