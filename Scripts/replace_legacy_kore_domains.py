# -*- coding: utf-8 -*-
"""Replace legacy KoreNet domain URLs with canonical cloud domains."""
from __future__ import annotations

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
    (".korechain.io", ".korechain.cloud"),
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
    ("korechain.io", "korechain.cloud"),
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
    "Infrastructure/helm/KoreNet-umbrella/rendered.yaml",
    "Infrastructure/helm/KoreNet-umbrella/rendered-clean.yaml",
}


def should_skip(path: Path) -> bool:
    rel = str(path.relative_to(ROOT)).replace("\\", "/")
    if rel in SKIP_FILES:
        return True
    if rel.startswith("Scripts/_scan") or rel == "Scripts/replace_legacy_kore_domains.py":
        return True
    if path.suffix.lower() in SKIP_EXT:
        return True
    try:
        if path.stat().st_size > 5_000_000:
            return True
    except OSError:
        return True
    return False


def process_text(text: str) -> str:
    for old, new in SUFFIX_REPLACEMENTS:
        text = text.replace(old, new)
    for old, new in BARE_REPLACEMENTS:
        text = re.sub(
            rf"(?<![.\w-]){re.escape(old)}(?![.\w-])",
            new,
            text,
            flags=re.IGNORECASE,
        )
    for bad, good in ANNOTATION_FIXES:
        text = text.replace(bad, good)
    return text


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
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
            for fn in filenames:
                candidate = Path(dirpath) / fn
                if not should_skip(candidate):
                    paths.append(candidate)
    return paths


def main() -> None:
    changed: list[str] = []
    for fp in iter_files():
        try:
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        updated = process_text(text)
        if updated != text:
            fp.write_text(updated, encoding="utf-8", newline="\n")
            changed.append(str(fp.relative_to(ROOT)))
    print(f"Updated {len(changed)} files")
    for path in sorted(changed)[:100]:
        print(f"  {path}")
    if len(changed) > 100:
        print(f"  ... +{len(changed) - 100} more")


if __name__ == "__main__":
    main()
