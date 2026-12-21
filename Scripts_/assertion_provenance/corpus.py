"""Stable hash of the governance corpus an agent claims to have loaded.

"I follow AGENTS.md" is unfalsifiable. "I loaded corpus
``sha256:1f0c...`` (63 files, depth 1)" is checkable: the verifier recomputes it
from the repository on disk and compares. The agent cannot influence the
recomputed value.

The corpus is AGENTS.md plus the governance documents it references
(``.md`` / ``.yaml`` / ``.yml`` / ``.json`` inside the repository), resolved
breadth-first to a configurable depth. Ordering is by repository-relative POSIX
path so the digest is platform independent, and file bytes are line-ending
normalised so the digest tracks content change rather than checkout style.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Iterable, Sequence

from .protocol import normalize_bytes, sha256_file

CORPUS_SCHEMA = "korenet.governance-corpus/v1"
CORPUS_ALGORITHM = "sha256"
CORPUS_NORMALIZATION = "line-endings-lf"

DEFAULT_ROOTS: tuple[str, ...] = ("AGENTS.md",)
GOVERNANCE_SUFFIXES = frozenset({".md", ".yaml", ".yml", ".json"})
EXCLUDED_PREFIXES: tuple[str, ...] = (
    ".git/",
    ".tmp/",
    "node_modules/",
    "bin/",
    "obj/",
)

_BACKTICK = re.compile(r"`([^`\n]+)`")
_MD_LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")
_BARE_PATH = re.compile(
    r"(?<![\w./-])((?:[A-Za-z0-9_.\-]+/)+[A-Za-z0-9_.\-]+\.(?:md|yaml|yml|json))"
)
_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:")


def _candidate_strings(text: str) -> Iterable[str]:
    for match in _BACKTICK.finditer(text):
        yield match.group(1)
    for match in _MD_LINK.finditer(text):
        yield match.group(1)
    for match in _BARE_PATH.finditer(text):
        yield match.group(1)


def _normalise_candidate(raw: str) -> str | None:
    value = raw.strip().strip("<>").split("#", 1)[0].split("?", 1)[0].strip()
    if not value or _SCHEME.match(value):
        return None
    value = value.replace("\\", "/")
    while value.startswith("./"):
        value = value[2:]
    value = value.lstrip("/")
    if not value or ".." in value.split("/"):
        return None
    # `.agent.md` and friends are suffix patterns in prose, not repository paths.
    if "/" not in value and value.startswith("."):
        return None
    if Path(value).suffix.lower() not in GOVERNANCE_SUFFIXES:
        return None
    lowered = value.lower()
    if any(lowered.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
        return None
    return value


def extract_references(text: str) -> list[str]:
    """Repository-relative governance paths referenced by a document."""

    found: set[str] = set()
    for candidate in _candidate_strings(text):
        normalised = _normalise_candidate(candidate)
        if normalised:
            found.add(normalised)
    return sorted(found)


def _read_text(path: Path) -> str:
    return normalize_bytes(path.read_bytes()).decode("utf-8", errors="replace")


def collect_corpus_paths(
    repo_root: Path,
    roots: Sequence[str] = DEFAULT_ROOTS,
    *,
    depth: int = 1,
) -> tuple[list[str], list[str]]:
    """Breadth-first walk. Returns (present paths sorted, missing references)."""

    root = repo_root.resolve()
    present: set[str] = set()
    missing: set[str] = set()
    frontier: list[str] = []

    for candidate in roots:
        normalised = _normalise_candidate(candidate)
        if normalised is None:
            missing.add(candidate)
            continue
        if (root / normalised).is_file():
            present.add(normalised)
            frontier.append(normalised)
        else:
            missing.add(normalised)

    for _ in range(max(depth, 0)):
        next_frontier: list[str] = []
        for rel in frontier:
            path = root / rel
            if path.suffix.lower() != ".md":
                continue
            for reference in extract_references(_read_text(path)):
                target = (root / reference).resolve()
                try:
                    target.relative_to(root)
                except ValueError:
                    continue
                if not target.is_file():
                    missing.add(reference)
                    continue
                if reference not in present:
                    present.add(reference)
                    next_frontier.append(reference)
        frontier = next_frontier
        if not frontier:
            break

    return sorted(present), sorted(missing)


def build_corpus_manifest(
    repo_root: Path,
    roots: Sequence[str] = DEFAULT_ROOTS,
    *,
    depth: int = 1,
) -> dict:
    """Deterministic manifest + digest of the governance corpus."""

    root = repo_root.resolve()
    paths, missing = collect_corpus_paths(root, roots, depth=depth)

    files: list[dict] = []
    digest_input = bytearray(
        f"{CORPUS_SCHEMA}\n{CORPUS_ALGORITHM}\n{CORPUS_NORMALIZATION}\n".encode("utf-8")
    )
    for rel in paths:
        file_path = root / rel
        file_hash = sha256_file(file_path)
        files.append(
            {
                "path": rel,
                "sha256": file_hash,
                "bytes": len(normalize_bytes(file_path.read_bytes())),
            }
        )
        digest_input.extend(f"{rel}\n{file_hash}\n".encode("utf-8"))

    return {
        "schema": CORPUS_SCHEMA,
        "algorithm": CORPUS_ALGORITHM,
        "normalization": CORPUS_NORMALIZATION,
        "roots": list(roots),
        "depth": depth,
        "fileCount": len(files),
        "files": files,
        "missingReferences": missing,
        "corpusSha256": hashlib.sha256(bytes(digest_input)).hexdigest(),
    }


def compute_corpus_hash(
    repo_root: Path,
    roots: Sequence[str] = DEFAULT_ROOTS,
    *,
    depth: int = 1,
) -> str:
    return build_corpus_manifest(repo_root, roots, depth=depth)["corpusSha256"]
