#!/usr/bin/env python3
"""Read-only guard against the G-P0-003 fabricated-health defect.

Two halves of one causal chain are checked, because the second is what produced
the first:

1. **Spoof manifests** - a container ``command:``/``args:`` that starts a raw
   socket responder answering *every* path with ``HTTP/1.1 200 OK``
   ``{"status":"ok"}``. The payload is normally base64, so the recorded
   signatures are the base64 prefixes of the python (``import socket...``) and
   perl (``use IO::Socket...``) responders.
2. **Masked builds** - ``dotnet restore|build|publish ... || true`` in a
   Dockerfile. That publishes an empty image, the empty image 502s, and the
   spoof responder was mass-applied to silence the 502s. Genuine fallback
   chains (``dotnet restore A || dotnet restore B``) are legitimate and are
   preserved.

Scans repo-tracked files only. Never mutates anything and never contacts a
cluster. Exits non-zero on any finding.

Four tracked files still carry the spoof (two are ``kubectl get -o yaml``
snapshots of the live estate, one is an injector payload, one is a live Helm
values file). Removing them is owner-gated, so the CI ratchet that bounds them
lives in ``tests/scripts/test_detect_health_spoof.py``; this script itself stays
strict so a clean subtree can gate on it directly.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

MANIFEST_SUFFIXES = (".yaml", ".yml", ".json", ".tpl")
DOCKERFILE_NAMES = ("dockerfile",)
DOCKERFILE_SUFFIXES = (".v7",)

# base64 prefixes of the two responder payloads recorded in the 2026-07-28 finding
SPOOF_B64_PREFIXES = (
    "aW1wb3J0IHNvY2tldD",  # "import socket"
    "dXNlIElPOjpTb2NrZXQ",  # "use IO::Socket"
)
FABRICATED_STATUS_LINE = "HTTP/1.1 200 OK"
# responders have been observed emitting "HTTP/1.1 200" with no reason phrase,
# "HTTP/1.0 200", or CRLF line endings — match the status code, not the phrase
_FAKE_200_LINE = re.compile(r"HTTP/1\.[01]\s+200(?!\d)", re.IGNORECASE)
# a responder is only a responder if it also binds/listens on a socket
SOCKET_TOKENS = (
    "socket",
    "IO::Socket",
    "nc -l",
    "nc -lk",
    "bind(",
    "listen(",
    "SO_REUSEADDR",
)

_B64_BLOB = re.compile(r"[A-Za-z0-9+/]{60,}={0,2}")
_DOTNET_STEP = re.compile(r"\bdotnet\s+(restore|build|publish)\b", re.IGNORECASE)
# `|| true` swallows the failure; `|| dotnet restore <other>` is a genuine fallback chain
_MASKED_FAILURE = re.compile(r"\|\|\s*true\s*(?:$|&&|;)")
_YAML_COMMAND_KEY = re.compile(r"^(\s*)(?:-\s+)?(command|args)\s*:")
_JSON_COMMAND_KEY = re.compile(r'"(command|args)"\s*:\s*\[')

# G-P0-003's sibling: a health body that states a counterparty is reachable instead of
# checking it. Narrowed to a status paired with a named institution, because a bare
# {"status":"ok"} is an honest claim about the process itself.
CONNECTIVITY_SUFFIXES = (".conf", ".yaml", ".yml", ".json", ".tpl")
_ASSERTED_STATUS = re.compile(
    r'"status"\s*:\s*"(LIVE|UP|CONNECTED|HEALTHY|ONLINE|ACTIVE|REACHABLE)"',
    re.IGNORECASE,
)
_NAMED_COUNTERPARTY = re.compile(r'"(bic|bank|bankSlug)"\s*:\s*"[^"]+"', re.IGNORECASE)


@dataclass(frozen=True)
class Finding:
    check: str
    path: str
    locator: str
    signature: str
    excerpt: str


def tracked_files(root: Path, pathspec: list[str] | None = None) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z", *(pathspec or [])],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return [p for p in result.stdout.split("\0") if p]


def candidate_manifests(root: Path) -> list[str]:
    """Tracked manifests that contain at least one spoof marker.

    Delegates the prefilter to ``git grep`` because this repository tracks over
    26k manifests and reading them all in Python takes minutes.
    """
    pathspec = [f"*{suffix}" for suffix in MANIFEST_SUFFIXES]
    markers: list[str] = []
    for marker in (*SPOOF_B64_PREFIXES, "HTTP/1.1 200", "HTTP/1.0 200"):
        markers += ["-e", marker]
    result = subprocess.run(
        ["git", "grep", "-l", "-I", "-F", *markers, "--", *pathspec],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if result.returncode == 1 and not result.stdout.strip():
        return []
    if result.returncode > 1:
        raise RuntimeError(f"git grep failed: {result.stderr.strip()[:400]}")
    return [line for line in result.stdout.splitlines() if line]


def _read_text(path: Path) -> str | None:
    try:
        return path.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return None


def _yaml_block(lines: list[str], start: int) -> tuple[str, int]:
    """Return the text of the block owned by ``lines[start]`` and the next index."""
    match = _YAML_COMMAND_KEY.match(lines[start])
    assert match is not None
    base = len(match.group(1))
    collected = [lines[start]]
    index = start + 1
    while index < len(lines):
        line = lines[index]
        if line.strip():
            indent = len(line) - len(line.lstrip())
            if indent < base or (
                indent == base and not re.match(r"-\s", line.lstrip())
            ):
                break
        collected.append(line)
        index += 1
    return "\n".join(collected), index


def _json_array(text: str, open_bracket: int) -> str:
    depth = 0
    in_string = False
    escaped = False
    for cursor in range(open_bracket, len(text)):
        char = text[cursor]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return text[open_bracket : cursor + 1]
    return text[open_bracket:]


def command_regions(text: str) -> list[tuple[str, str]]:
    """Extract every ``command:``/``args:`` value in a manifest as (locator, text).

    Works on both YAML (including Helm templates, which do not parse as YAML)
    and JSON, so the scan does not depend on the document being loadable.
    """
    regions: list[tuple[str, str]] = []

    lines = text.splitlines()
    index = 0
    while index < len(lines):
        if _YAML_COMMAND_KEY.match(lines[index]):
            block, index = _yaml_block(lines, index)
            regions.append((f"line {index}", block))
            continue
        index += 1

    for match in _JSON_COMMAND_KEY.finditer(text):
        open_bracket = text.index("[", match.start())
        line_no = text.count("\n", 0, match.start()) + 1
        regions.append((f"line {line_no}", _json_array(text, open_bracket)))

    return regions


def _decoded_blobs(region: str) -> list[str]:
    decoded: list[str] = []
    for blob in _B64_BLOB.findall(region):
        try:
            payload = base64.b64decode(blob + "=" * (-len(blob) % 4), validate=True)
        except (ValueError, TypeError):
            continue
        decoded.append(payload.decode("utf-8", errors="replace"))
    return decoded


def _excerpt(region: str, needle: str) -> str:
    position = region.find(needle)
    if position < 0:
        position = 0
    window = region[max(0, position - 40) : position + 120]
    return " ".join(window.split())


def scan_manifest(relative_path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    for locator, region in command_regions(text):
        for prefix in SPOOF_B64_PREFIXES:
            if prefix in region:
                findings.append(
                    Finding(
                        "spoof-manifest",
                        relative_path,
                        locator,
                        prefix,
                        _excerpt(region, prefix),
                    )
                )
        candidates = [region, *_decoded_blobs(region)]
        for candidate in candidates:
            match = _FAKE_200_LINE.search(candidate)
            if not match:
                continue
            if not any(token in candidate for token in SOCKET_TOKENS):
                continue
            findings.append(
                Finding(
                    "spoof-manifest",
                    relative_path,
                    locator,
                    "raw-socket responder emitting HTTP/1.x 200",
                    _excerpt(candidate, match.group(0)),
                )
            )
            break
    return findings


def candidate_connectivity_files(root: Path) -> list[str]:
    pathspec = [f"*{suffix}" for suffix in CONNECTIVITY_SUFFIXES]
    result = subprocess.run(
        ["git", "grep", "-l", "-I", "-E", _ASSERTED_STATUS.pattern, "--", *pathspec],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if result.returncode == 1 and not result.stdout.strip():
        return []
    if result.returncode > 1:
        raise RuntimeError(f"git grep failed: {result.stderr.strip()[:400]}")
    return [line for line in result.stdout.splitlines() if line]


def scan_connectivity(relative_path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    for number, raw in enumerate(text.splitlines(), 1):
        status = _ASSERTED_STATUS.search(raw)
        if not status or not _NAMED_COUNTERPARTY.search(raw):
            continue
        findings.append(
            Finding(
                "asserted-connectivity",
                relative_path,
                f"line {number}",
                f"hardcoded {status.group(1).upper()} beside a named counterparty",
                raw.strip()[:200],
            )
        )
    return findings


def scan_dockerfile(relative_path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    buffer: list[str] = []
    start = 0
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\r")
        if not buffer:
            start = number
        if line.rstrip().endswith("\\"):
            buffer.append(line.rstrip()[:-1])
            continue
        buffer.append(line)
        statement = " ".join(part.strip() for part in buffer).strip()
        buffer = []
        if _DOTNET_STEP.search(statement) and _MASKED_FAILURE.search(statement):
            findings.append(
                Finding(
                    "masked-build",
                    relative_path,
                    f"line {start}",
                    "|| true",
                    statement[:200],
                )
            )
    return findings


def is_dockerfile(relative_path: str) -> bool:
    name = relative_path.rsplit("/", 1)[-1].lower()
    if name in DOCKERFILE_NAMES:
        return True
    return name.startswith("dockerfile") and name.endswith(DOCKERFILE_SUFFIXES)


def run(root: Path | None = None) -> list[Finding]:
    root = root or REPO_ROOT
    findings: list[Finding] = []

    for relative_path in candidate_manifests(root):
        text = _read_text(root / relative_path)
        if text is not None:
            findings.extend(scan_manifest(relative_path, text))

    for relative_path in candidate_connectivity_files(root):
        text = _read_text(root / relative_path)
        if text is not None:
            findings.extend(scan_connectivity(relative_path, text))

    for relative_path in tracked_files(
        root, ["*Dockerfile", "Dockerfile", "*Dockerfile.v7"]
    ):
        if not is_dockerfile(relative_path):
            continue
        text = _read_text(root / relative_path)
        if text is not None:
            findings.extend(scan_dockerfile(relative_path, text))

    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", default=str(REPO_ROOT), help="repository root to scan"
    )
    parser.add_argument("--json", action="store_true", help="emit findings as JSON")
    args = parser.parse_args(argv)

    findings = run(Path(args.root).resolve())

    if args.json:
        print(json.dumps([asdict(f) for f in findings], indent=2))
    else:
        spoofs = [f for f in findings if f.check == "spoof-manifest"]
        masked = [f for f in findings if f.check == "masked-build"]
        print(f"spoof manifests : {len(spoofs)}")
        print(f"masked builds   : {len(masked)}")
        for finding in findings:
            print(
                f"  [{finding.check}] {finding.path}:{finding.locator} -- {finding.signature}"
            )
            print(f"      {finding.excerpt}")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
