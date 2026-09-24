#!/usr/bin/env python3
"""
Inject 6 secretKeyRef env vars from korenet-secrets into all Helm deployment.yaml charts.

Handles every template pattern found across 269 charts:
  skip          - already contains SERVICEBUS_CONNECTION_STRING (2 charts)
  toyaml-direct - {{- toYaml .Values.env | nindent N }} (237 charts)
  toyaml-with   - {{- with .Values.env }} env: {{- toYaml . | nindent N }} {{- end }} (18 charts)
  range-env     - {{- range .Values.env }} (2 charts)
  hardcoded-env - hardcoded env entries (2 charts)
  no-env        - no env block at all (8 charts)
"""

import re
import pathlib

CHART_DIR = pathlib.Path(__file__).parent / "Infrastructure" / "helm" / "KoreNet-umbrella" / "charts"
SKIP_MARKER = "SERVICEBUS_CONNECTION_STRING"

SECRETS = [
    ("SERVICEBUS_CONNECTION_STRING",       "azure-servicebus-connection-string"),
    ("AZURE_SERVICEBUS_CONNECTION_STRING", "azure-servicebus-connection-string"),
    ("JWT__SecretKey",                     "jwt-secret"),
    ("DATABASE_CONNECTION_STRING",         "database-connection-string"),
    ("ENCRYPTION_KEY",                     "encryption-key"),
    ("HMAC_KEY",                           "UNIVERSAL_LICK_HMAC_KEY"),
    ("Events__Redis__ConnectionString",    "redis-connection-string"),
]


def make_env_items(indent: int) -> str:
    """Return YAML env-item block with correct indent. No leading newline."""
    p1 = " " * indent
    p2 = " " * (indent + 2)
    p3 = " " * (indent + 4)
    p4 = " " * (indent + 6)
    lines = []
    for env_name, secret_key in SECRETS:
        lines += [
            f"{p1}- name: {env_name}",
            f"{p2}valueFrom:",
            f"{p3}secretKeyRef:",
            f"{p4}name: korenet-secrets",
            f"{p4}key: {secret_key}",
        ]
    return "\n".join(lines)


def process(filepath: pathlib.Path) -> str:
    content = filepath.read_text(encoding="utf-8")

    # ── 0. Skip if already injected ─────────────────────────────────────────
    if SKIP_MARKER in content:
        return "skip"

    # ── 1. Direct toYaml .Values.env | nindent N (most common) ──────────────
    m = re.search(
        r"(\{\{-\s*toYaml\s+\.Values\.env\s*\|\s*nindent\s*(\d+)\s*\}\})",
        content
    )
    if m:
        tag = m.group(1)
        indent = int(m.group(2))
        block = "\n" + make_env_items(indent)
        new = content.replace(tag, tag + block, 1)
        filepath.write_text(new, encoding="utf-8")
        return f"direct_nindent{indent}"

    # ── 2. {{- with .Values.env }} env: {{- toYaml . | nindent N }} {{- end}} ─
    #    Also matches {{- with .Values.env }}\n  env:\n    {{- toYaml . | nindent N }}\n  {{- end}}
    with_pat = re.compile(
        r"(\{\{-\s*with\s+\.Values\.env\s*\}\})"     # open with
        r"(\s*env:\s*)"                               # env: key
        r"(\{\{-\s*toYaml\s+\.\s*\|\s*nindent\s*(\d+)\s*\}\})"  # toYaml
        r"(\s*\{\{-\s*end\s*\}\})"                   # close with
    )
    m = with_pat.search(content)
    if m:
        indent = int(m.group(4))
        tag = m.group(3)   # the toYaml . | nindent N tag
        block = "\n" + make_env_items(indent)
        # replace just the toYaml tag — the with block still wraps optional env from values
        # but we add the secrets outside the with block so they're always rendered
        env_indent = len(re.search(r"^( *)", m.group(2), re.MULTILINE).group(1)) if re.search(r"^( *)", m.group(2), re.MULTILINE) else indent - 2
        # We'll inject the secrets INSIDE the with block so they're always collocated in env:
        new = content.replace(tag, tag + block, 1)
        filepath.write_text(new, encoding="utf-8")
        return f"with_nindent{indent}"

    # ── 3. {{- if .Values.extraEnv }} / {{- toYaml .Values.extraEnv | nindent N }} ─
    m = re.search(
        r"(\{\{-\s*toYaml\s+\.Values\.extraEnv\s*\|\s*nindent\s*(\d+)\s*\}\})",
        content
    )
    if m:
        tag = m.group(1)
        indent = int(m.group(2))
        block = "\n" + make_env_items(indent)
        new = content.replace(tag, tag + block, 1)
        filepath.write_text(new, encoding="utf-8")
        return f"extraenv_nindent{indent}"

    # ── 4. range .Values.env or env: {{- range ... ─────────────────────────
    #    Insert secrets right after the closing {{- end }} of the range
    range_pat = re.compile(r"(\benv:\s*\n)(.*?)(\{\{-\s*end\s*\}\})", re.DOTALL)
    m = range_pat.search(content)
    if m and "range" in content[m.start():m.end()]:
        close_pos = m.end(3)
        # Determine indent from the env: line
        env_line = m.group(1)
        env_indent = len(re.match(r"( *)", env_line).group(1)) + 2
        block = "\n" + make_env_items(env_indent)
        new = content[:close_pos] + block + content[close_pos:]
        filepath.write_text(new, encoding="utf-8")
        return f"range_inject_nindent{env_indent}"

    # ── 5. Hardcoded env block — find env: then insert before resources: ────
    env_block_pat = re.compile(r"( +)env:\n((?:.+\n)*?)( +resources:)", re.MULTILINE)
    m = env_block_pat.search(content)
    if m:
        indent = len(m.group(1)) + 2   # env items are 2 deeper than 'env:'
        before_resources = m.start(3)
        block = make_env_items(indent) + "\n"
        new = content[:before_resources] + block + content[before_resources:]
        filepath.write_text(new, encoding="utf-8")
        return f"hardcoded_nindent{indent}"

    # ── 6. No env block at all — insert env: section before resources: ──────
    res_pat = re.compile(r"^( +)resources:", re.MULTILINE)
    m = res_pat.search(content)
    if m:
        res_indent = len(m.group(1))       # e.g. 8 or 10 or 12
        env_indent = res_indent + 2        # env items sit 2 deeper than 'env:'
        env_key_indent = " " * res_indent
        env_block = (
            f"{env_key_indent}env:\n"
            + make_env_items(env_indent)
            + "\n"
        )
        new = content[:m.start()] + env_block + content[m.start():]
        filepath.write_text(new, encoding="utf-8")
        return f"noenv_inject_nindent{env_indent}"

    return "unhandled"


stats: dict[str, int] = {}
unhandled = []
for chart_dir in sorted(CHART_DIR.iterdir()):
    deploy = chart_dir / "templates" / "deployment.yaml"
    if not deploy.is_file():
        continue
    result = process(deploy)
    stats[result] = stats.get(result, 0) + 1
    if result == "unhandled":
        unhandled.append(chart_dir.name)
    elif result not in ("skip",):
        pass  # quiet for normal success

print("=== SUMMARY ===")
for k, v in sorted(stats.items()):
    print(f"  {k}: {v}")
print(f"  TOTAL: {sum(stats.values())}")
if unhandled:
    print(f"\n⚠  UNHANDLED ({len(unhandled)}): {unhandled}")


CHART_DIR = pathlib.Path(__file__).parent / "Infrastructure" / "helm" / "KoreNet-umbrella" / "charts"
SKIP_MARKER = "SERVICEBUS_CONNECTION_STRING"

SECRETS = [
    ("SERVICEBUS_CONNECTION_STRING",       "azure-servicebus-connection-string"),
    ("AZURE_SERVICEBUS_CONNECTION_STRING", "azure-servicebus-connection-string"),
    ("JWT__SecretKey",                     "jwt-secret"),
    ("DATABASE_CONNECTION_STRING",         "database-connection-string"),
    ("ENCRYPTION_KEY",                     "encryption-key"),
    ("HMAC_KEY",                           "UNIVERSAL_LICK_HMAC_KEY"),
    ("Events__Redis__ConnectionString",    "redis-connection-string"),
]


def make_secret_block(indent: int) -> str:
    """Build YAML fragment with given indent (spaces before '- name:')."""
    p1 = " " * indent
    p2 = " " * (indent + 2)
    p3 = " " * (indent + 4)
    p4 = " " * (indent + 6)
    lines = []
    for env_name, secret_key in SECRETS:
        lines += [
            f"{p1}- name: {env_name}",
            f"{p2}valueFrom:",
            f"{p3}secretKeyRef:",
            f"{p4}name: korenet-secrets",
            f"{p4}key: {secret_key}",
        ]
    return "\n" + "\n".join(lines)


def process(filepath: pathlib.Path) -> str:
    content = filepath.read_text(encoding="utf-8")

    if SKIP_MARKER in content:
        return "skip"

    # Strategy 1: toYaml ... | nindent N  (covers all 4 variants)
    m = re.search(r"(\{\{-\s*toYaml\s+[\.\w]+\s*\|\s*nindent\s*(\d+)\s*\}\})", content)
    if m:
        full_tag = m.group(1)
        indent = int(m.group(2))
        block = make_secret_block(indent)
        new = content.replace(full_tag, full_tag + block, 1)
        filepath.write_text(new, encoding="utf-8")
        return f"toyaml_nindent{indent}"

    # Strategy 2: hardcoded env block — find 'env:' line, determine indent, insert before 'resources:'
    if re.search(r"^\s+env:", content, re.MULTILINE):
        # Find the indentation of the 'env:' line to derive item indent (env_indent + 2)
        env_match = re.search(r"^( +)env:", content, re.MULTILINE)
        indent = len(env_match.group(1)) + 2  # '- name:' sits 2 spaces deeper than 'env:'

        block = make_secret_block(indent)
        # Insert the block before the first 'resources:' line that follows 'env:'
        resources_pattern = re.compile(r"(\n( +)resources:)")
        rm = resources_pattern.search(content)
        if rm:
            new = content[:rm.start()] + block + content[rm.start():]
            filepath.write_text(new, encoding="utf-8")
            return f"hardcoded_nindent{indent}"
        return "hardcoded_no_resources_anchor"

    return "noenv"


stats: dict[str, int] = {}
for chart_dir in sorted(CHART_DIR.iterdir()):
    deploy = chart_dir / "templates" / "deployment.yaml"
    if not deploy.is_file():
        continue
    result = process(deploy)
    stats[result] = stats.get(result, 0) + 1
    if result not in ("skip",) and not result.startswith("toyaml"):
        print(f"  [{result}] {chart_dir.name}")

print("\n=== SUMMARY ===")
for k, v in sorted(stats.items()):
    print(f"  {k}: {v}")
total = sum(stats.values())
print(f"  TOTAL: {total}")

