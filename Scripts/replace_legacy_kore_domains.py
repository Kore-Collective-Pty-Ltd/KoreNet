# -*- coding: utf-8 -*-
"""Replace legacy KoreNet domain URLs with canonical cloud domains."""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "bin",
    "obj",
    "dist",
    "build",
    "packages",
    "agent-transcripts",
    ".cursor",
    "korenet-env",
    "TestResults",
    "target",
    "vendor",
    "artifacts",
}
SKIP_EXT = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
    ".woff",
    ".woff2",
    ".ttf",
    ".dll",
    ".exe",
    ".wasm",
    ".lock",
    ".min.js",
    ".map",
    ".pdb",
    ".pem",
    ".crt",
    ".key",
    ".pfx",
}

SUFFIX_REPLACEMENTS = [
    (".kore-collective.com", ".korenet.cloud"),
    (".korecollective.com", ".korenet.cloud"),
    (".korecollective.co.za", ".korenet.cloud"),
    (".korechain.io", ".korenet.cloud"),
    (".korenow.global", ".korenet.cloud"),
    (".korenation.cloud", ".korenet.cloud"),
    (".korenet.global", ".korenet.cloud"),
    (".korenet.tech", ".korenet.cloud"),
    (".kore.cloud", ".korenet.cloud"),
    (".korenet.io", ".korenet.cloud"),
]

BARE_REPLACEMENTS = [
    ("kore-collective.com", "korenet.cloud"),
    ("korecollective.com", "korenet.cloud"),
    ("korecollective.co.za", "korenet.cloud"),
    ("korechain.io", "korenet.cloud"),
    ("korenow.global", "korenet.cloud"),
    ("korenation.cloud", "korenet.cloud"),
    ("korenet.global", "korenet.cloud"),
    ("korenet.tech", "korenet.cloud"),
    ("kore.cloud", "korenet.cloud"),
    ("korenet.io", "korenet.cloud"),
]

ANNOTATION_FIXES = [
    ("korenet.cloud/tls-source", "korenet.io/tls-source"),
    ("korenet.cloud/tls-secret-locked", "korenet.io/tls-secret-locked"),
    ("korenet.cloud/tls-host", "korenet.io/tls-host"),
    ("korenet.cloud/do-not-cert-manager", "korenet.io/do-not-cert-manager"),
    ("korenet.cloud/layer", "korenet.io/layer"),
    ("korenet.cloud/guardrail", "korenet.io/guardrail"),
    ("korenet.cloud/canonical-route", "korenet.io/canonical-route"),
    ("korenet.cloud/retired-routes", "korenet.io/retired-routes"),
    ("korenet.cloud/component", "korenet.io/component"),
    ("korenet.cloud/governance", "korenet.io/governance"),
    ("korenet.cloud/tier", "korenet.io/tier"),
    ("korenet.cloud/version", "korenet.io/version"),
    ("korenet.cloud/chain-id", "korenet.io/chain-id"),
    ("korenet.cloud/chain", "korenet.io/chain"),
    ("korenet.cloud/network", "korenet.io/network"),
    ("korenet.cloud/koresafe-kbtc-federation", "korenet.io/koresafe-kbtc-federation"),
]


SKIP_FILES = {
    "_alldeploys.json",
    "_deploys_default.json",
    "_deploys_prod.json",
    "helm-manifests.yaml",
    "_all_ingresses.json",
    "_all_ingresses_check.json",
    "_all_ingresses_check2.json",
    "_ucc_rs.json",
    # "KoreChain.io Ltd" is the bond counterparty's legal name, not a URL.
    "Infrastructure/helm/korenet-umbrella/charts/acquisition-bond/Chart.yaml",
    "Infrastructure/helm/korenet-umbrella/charts/acquisition-bond/values.yaml",
    "KoreNet.API/Controllers/AcquisitionBondController.cs",
}

# Rendered/exported snapshots are regenerated from the charts. Editing them here
# only desynchronises the artifact from its source. Matched case-insensitively
# because these paths have been spelled both "KoreNet-umbrella" and "korenet-umbrella".
SKIP_PREFIXES = (
    "infrastructure/helm/korenet-umbrella/rendered",
    "infrastructure/helm/generated-manifests",
    "infrastructure/k8s/live-export-",
)

LEGACY_MAIL_DOMAINS = (
    r"korecollective\.co\.za|korecollective\.com|kore-collective\.com|korechain\.io"
)

# Mailbox hosting is a separate decision from web hosting: rewriting an address
# silently redirects notifications to a mailbox that may not exist.
EMAIL_RE = re.compile(rf"[A-Za-z0-9_.+*-]+@(?:{LEGACY_MAIL_DOMAINS})")

# A bare "@domain" with no local part is an email-matching shim (e.g. a SQL
# replace() mapping a legacy cardholder address to the current one). Rewriting
# it collapses the shim into a no-op and silently breaks the lookup.
AT_DOMAIN_RE = re.compile(rf"@(?:{LEGACY_MAIL_DOMAINS})")

# A record of fact is a point-in-time capture: a probe result, a dated audit, an
# integrity-sealed inventory. Rewriting a hostname inside one does not update it,
# it falsifies it -- and where the record is hash-sealed it also trips the seal.
# This rewrite once turned "api.korecollective.co.za failed DNS" into a claim that
# the live api.korenet.cloud had failed, and broke the OmegaFinal inventory hash.
EVIDENCE_MARKERS = re.compile(
    r'"(?:capturedAtUtc|capturedAt|observedAt|probedAt|collectedAt)"'
    r'|"payloadSha256"'
    r"|error:gaierror",
)


def is_record_of_fact(rel: str, text: str) -> bool:
    """True when *text* is captured evidence rather than configuration."""
    lowered = rel.lower()
    if "/audits/" in lowered or lowered.startswith("docs/audits/"):
        return True
    # A dated operational record, e.g. runbook-...-2026-06-12.md.
    if lowered.startswith("docs/ops/") and re.search(r"\d{4}-?\d{2}-?\d{2}", lowered):
        return True
    return bool(EVIDENCE_MARKERS.search(text))


def should_skip(path: Path) -> bool:
    rel = str(path.relative_to(ROOT)).replace("\\", "/")
    if rel in SKIP_FILES:
        return True
    if rel.lower().startswith(SKIP_PREFIXES):
        return True
    if (
        rel.startswith("Scripts/_scan")
        or rel == "Scripts/replace_legacy_kore_domains.py"
    ):
        return True
    if path.suffix.lower() in SKIP_EXT:
        return True
    try:
        if path.stat().st_size > 5_000_000:
            return True
    except OSError:
        return True
    return False


def process_text(
    text: str,
    rewrite_emails: bool = False,
    only: set[str] | None = None,
) -> str:
    preserved: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        preserved.append(match.group(0))
        return f"\x00KEEP{len(preserved) - 1}\x00"

    if not rewrite_emails:
        text = EMAIL_RE.sub(_stash, text)
        text = AT_DOMAIN_RE.sub(_stash, text)

    def wanted(domain: str) -> bool:
        return only is None or domain.lstrip(".") in only

    for old, new in SUFFIX_REPLACEMENTS:
        if wanted(old):
            text = text.replace(old, new)
    for old, new in BARE_REPLACEMENTS:
        if wanted(old):
            text = re.sub(
                rf"(?<![.\w-]){re.escape(old)}(?![.\w-])",
                new,
                text,
                flags=re.IGNORECASE,
            )
    if only is None:
        for bad, good in ANNOTATION_FIXES:
            # Only an annotation key, never a URL: reject a preceding hostname
            # label ("settlement.") or scheme separator ("https://").
            text = re.sub(rf"(?<![A-Za-z0-9./-]){re.escape(bad)}", good, text)

    for idx, original in enumerate(preserved):
        text = text.replace(f"\x00KEEP{idx}\x00", original)
    return _dedupe_domain_lists(text)


_DOMAIN_LIST_RE = re.compile(r'"((?:[A-Za-z0-9*.-]+)(?:,[A-Za-z0-9*.-]+)+)"')
# A hostname label set ending in an alphabetic TLD. Digit-only groups are
# excluded so thousands-separated money ("1,000,000,000.00") can never match.
_HOSTNAME_RE = re.compile(
    r"^(?=.*[A-Za-z])[A-Za-z0-9*-]+(?:\.[A-Za-z0-9*-]+)*\.[A-Za-z]{2,}$"
)


def _dedupe_domain_lists(text: str) -> str:
    """Collapse repeats the rename creates in comma-separated allow-lists."""

    def _fix(match: re.Match[str]) -> str:
        items = match.group(1).split(",")
        # Every item must be a hostname, or this is not a domain list. Never
        # rewrite a value we cannot positively identify -- money and numeric
        # vectors also use commas.
        if not all(_HOSTNAME_RE.match(item) for item in items):
            return match.group(0)
        seen: list[str] = []
        for item in items:
            if item not in seen:
                seen.append(item)
        return '"' + ",".join(seen) + '"'

    return _DOMAIN_LIST_RE.sub(_fix, text)


FOCUS_DIRS = [
    "KoreNet.API",
    "Education.Module",
    "Common.Fabric",
    "Fabric.Data",
    "services",
    "korenet_portal",
    "korenet_infrastructure",
    "Infrastructure",
    "config",
    "k8s",
    "manifests",
    "Scripts",
    "docs",
    "ops",
    "issue_card_api_credentials.py",
    "execute_abn_amro_15m_eur_intrabank_wieglia_beheer_ncd_call.py",
    "ull_anchoring_full_kit.py",
    "_bni_registry_entry.json",
    "_pod_registry_current.json",
    "KoreEcoSystem",
    ".github",
]


def iter_files() -> list[Path]:
    paths: list[Path] = []
    for rel in FOCUS_DIRS:
        fp = ROOT / rel
        if fp.is_file():
            if not should_skip(fp):
                paths.append(fp)
            continue
        if not fp.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(fp):
            dirnames[:] = [
                d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
            ]
            for fn in filenames:
                candidate = Path(dirpath) / fn
                if not should_skip(candidate):
                    paths.append(candidate)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report files that would change, write nothing",
    )
    parser.add_argument(
        "--rewrite-emails",
        action="store_true",
        help="also rewrite legacy-domain email addresses (off by default; mailbox must exist first)",
    )
    parser.add_argument(
        "--only",
        action="append",
        metavar="DOMAIN",
        help="restrict to these legacy domains (repeatable); annotation fixes are skipped",
    )
    args = parser.parse_args()
    only = set(args.only) if args.only else None

    changed: list[str] = []
    skipped_records: list[str] = []
    for fp in iter_files():
        try:
            # newline="" keeps CRLF intact; normalising it would bury a one-line
            # domain change under a whole-file line-ending diff.
            text = fp.read_text(encoding="utf-8", errors="ignore", newline="")
        except OSError:
            continue
        rel = str(fp.relative_to(ROOT)).replace("\\", "/")
        if is_record_of_fact(rel, text):
            if (
                process_text(text, rewrite_emails=args.rewrite_emails, only=only)
                != text
            ):
                skipped_records.append(rel)
            continue
        updated = process_text(text, rewrite_emails=args.rewrite_emails, only=only)
        if updated != text:
            if not args.dry_run:
                fp.write_text(updated, encoding="utf-8", newline="")
            changed.append(str(fp.relative_to(ROOT)))
    verb = "Would update" if args.dry_run else "Updated"
    print(f"{verb} {len(changed)} files")
    for path in sorted(changed)[:100]:
        print(f"  {path}")
    if len(changed) > 100:
        print(f"  ... +{len(changed) - 100} more")
    if skipped_records:
        print(
            f"\nLeft {len(skipped_records)} record(s) of fact untouched "
            f"(captured evidence; rewriting falsifies them):"
        )
        for path in sorted(skipped_records):
            print(f"  {path}")


if __name__ == "__main__":
    main()
