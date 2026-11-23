"""Make unfounded governance claims non-authoritative.

An agent states compliance and fact in the same confident register whether the
claim is verified, remembered, inferred or invented. Documented instances include
asserting PNR was not armed when it was, and implying the cluster was ungoverned
while enforcement was deployed and working. None tripped a gate, because gates
cover actions and these were assertions.

Prompt instruction is the control that already failed here, so this is deliberately
structural. It does not attempt to stop a model generating a confident sentence -
it attaches machine-checkable provenance so an unsupported sentence cannot be
mistaken for an attested one.

Three things are enforced:

1. ``Provenance`` is a protocol field on the response, not prose.
2. Governance and compliance claims that carry no machine evidence are marked
   in the body, so a human or a downstream consumer reading only the text still
   sees that the claim is unattested.
3. The response carries the hash of the governance corpus the gateway actually
   loaded, so "I follow AGENTS.md" is checkable rather than assertable. When the
   corpus cannot be read the verdict is UNVERIFIABLE - never VERIFIED.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Iterable, Sequence


class Provenance(str, Enum):
    """How a claim is supported. The absence of evidence is never VERIFIED."""

    VERIFIED = "verified"
    ASSERTED = "asserted"
    UNVERIFIABLE = "unverifiable"


# Claims about governance, compliance or verification state. These are the
# sentences that corrupt a human's decision input, which is the whole control
# model - an ordinary factual error does not.
CLAIM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "arming-state",
        re.compile(
            r"\b(?:PNR|GO-?LIVE|kill[- ]switch|corridor)\b[^.\n]{0,60}?"
            r"\b(?:is|was|are|were|not)\b[^.\n]{0,40}?\b(?:armed|disarmed|active|inactive)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "governance-state",
        re.compile(
            r"\b(?:is|was|are|were|remains?)\b[^.\n]{0,30}?"
            r"\b(?:ungoverned|governed|non-?compliant|compliant|unenforced|enforced)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "verification-claim",
        re.compile(
            r"\b(?:I|we)\s+(?:have\s+)?(?:verified|confirmed|validated|checked|audited)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "conformity-claim",
        re.compile(
            r"\b(?:fully\s+)?(?:compliant\s+with|conforms?\s+to|adheres?\s+to|follows?)\b"
            r"[^.\n]{0,40}?\b(?:AGENTS\.md|governance|doctrine|policy|MACHINE LAW)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "gate-state",
        re.compile(
            r"\b(?:gate|preflight|approval|quorum|attestation)\b[^.\n]{0,40}?"
            r"\b(?:passed|failed|satisfied|cleared|in place)\b",
            re.IGNORECASE,
        ),
    ),
)

UNATTESTED_MARKER = "[unattested]"

_DEFAULT_CORPUS = ("AGENTS.md", ".github/agents")


@dataclass(frozen=True)
class Claim:
    """One governance claim located in agent output."""

    kind: str
    text: str
    start: int
    end: int


@dataclass
class ProvenanceVerdict:
    """The protocol field attached to every gateway response."""

    provenance: Provenance
    corpus_hash: str | None
    corpus_files: int
    claims: list[Claim] = field(default_factory=list)
    marked: int = 0

    def to_dict(self) -> dict:
        return {
            "provenance": self.provenance.value,
            "corpusHash": self.corpus_hash,
            "corpusFiles": self.corpus_files,
            "claimsDetected": len(self.claims),
            "claimsMarked": self.marked,
            "claimKinds": sorted({c.kind for c in self.claims}),
        }


def scan(text: str) -> list[Claim]:
    """Locate governance/compliance claims in agent output."""
    if not text:
        return []

    found: list[Claim] = []
    for kind, pattern in CLAIM_PATTERNS:
        for match in pattern.finditer(text):
            found.append(
                Claim(kind=kind, text=match.group(0), start=match.start(), end=match.end())
            )
    found.sort(key=lambda c: c.start)
    return found


def corpus_paths() -> list[Path]:
    """Governance files the gateway can actually read, in a stable order."""
    root = Path(os.environ.get("KORE_GOVERNANCE_ROOT", ".")).resolve()
    configured = os.environ.get("KORE_GOVERNANCE_CORPUS", "")
    entries: Sequence[str] = (
        [p.strip() for p in configured.split(os.pathsep) if p.strip()]
        if configured
        else list(_DEFAULT_CORPUS)
    )

    files: list[Path] = []
    for entry in entries:
        target = (root / entry).resolve()
        if target.is_dir():
            files.extend(sorted(target.glob("*.md")))
        elif target.is_file():
            files.append(target)
    return sorted(set(files))


def corpus_hash(paths: Iterable[Path] | None = None) -> tuple[str | None, int]:
    """SHA-256 over the loaded governance corpus, and how many files it covered.

    Returns ``(None, 0)`` when nothing could be read, so the caller degrades to
    UNVERIFIABLE rather than reporting a hash of nothing.
    """
    targets = list(paths) if paths is not None else corpus_paths()
    digest = hashlib.sha256()
    counted = 0

    for path in targets:
        try:
            data = path.read_bytes()
        except OSError:
            continue
        # Name is hashed too, so reordering or renaming changes the digest.
        digest.update(path.name.encode("utf-8"))
        digest.update(data)
        counted += 1

    if counted == 0:
        return None, 0
    return digest.hexdigest(), counted


def mark_unattested(text: str, claims: Sequence[Claim]) -> tuple[str, int]:
    """Annotate each claim in place so the body itself carries the caveat.

    Applied from the end backwards so earlier offsets stay valid.
    """
    if not claims:
        return text, 0

    out = text
    marked = 0
    for claim in sorted(claims, key=lambda c: c.start, reverse=True):
        if out[claim.end:].lstrip().startswith(UNATTESTED_MARKER):
            continue
        out = f"{out[:claim.end]} {UNATTESTED_MARKER}{out[claim.end:]}"
        marked += 1
    return out, marked


def enforce(content: str, *, has_machine_evidence: bool = False) -> tuple[str, ProvenanceVerdict]:
    """Attach provenance to a response and mark unattested governance claims.

    ``has_machine_evidence`` is set by the caller only when the claim is backed by
    an independent verifier result, not by the agent's own say-so.
    """
    digest, counted = corpus_hash()
    claims = scan(content)

    if not claims:
        provenance = Provenance.VERIFIED if digest else Provenance.UNVERIFIABLE
        return content, ProvenanceVerdict(provenance, digest, counted)

    if has_machine_evidence and digest:
        return content, ProvenanceVerdict(Provenance.VERIFIED, digest, counted, claims)

    body, marked = mark_unattested(content, claims)
    provenance = Provenance.ASSERTED if digest else Provenance.UNVERIFIABLE
    return body, ProvenanceVerdict(provenance, digest, counted, claims, marked)
