"""Scaffold a new bank audience for the Doc Vault.

Registers a bank in ``korenet_portal/app/docvault/taxonomy.yaml`` (the ``banks:``
list). Once registered, the canonical ``03-Banks/_template`` subtree is
materialised for that bank (``03-Banks/<bank_id>/...``) by the taxonomy loader,
the SharePoint provisioner, and the portal — no code changes needed.

Comment-preserving: the YAML is edited as text so Guy's inline notes survive.
Idempotent: re-running for an existing bank is a no-op.

Usage:
    python Scripts/scaffold_bank_audience.py <bank_id> --display-name "ABSA Bank"
    python Scripts/scaffold_bank_audience.py investec   # display name defaults to id
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

_DEFAULT_TAXONOMY = (
    Path(__file__).resolve().parent.parent
    / "korenet_portal"
    / "app"
    / "docvault"
    / "taxonomy.yaml"
)

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,38}[a-z0-9]$")


def _existing_bank_ids(text: str) -> set[str]:
    doc = yaml.safe_load(text) or {}
    return {str(b.get("id")) for b in (doc.get("banks") or []) if b.get("id")}


def _bank_template_folders(text: str) -> list[str]:
    """Folder leaf names under 03-Banks/_template, for the preview."""
    doc = yaml.safe_load(text) or {}
    for top in doc.get("tree", []):
        if top.get("name") == "03-Banks":
            for child in top.get("children", []):
                if child.get("template"):
                    return [c["name"] for c in child.get("children", [])]
    return []


def _insert_bank(text: str, bank_id: str, display_name: str) -> str:
    entry = f'  - id: "{bank_id}"\n    display_name: "{display_name}"\n'
    # Case 1: empty placeholder list.
    if re.search(r"^banks:\s*\[\s*\]\s*$", text, flags=re.MULTILINE):
        return re.sub(
            r"^banks:\s*\[\s*\]\s*$",
            "banks:\n" + entry.rstrip("\n"),
            text,
            count=1,
            flags=re.MULTILINE,
        )
    # Case 2: an existing `banks:` block. Append the entry at the end of file
    # (banks: is the last top-level key in taxonomy.yaml).
    if re.search(r"^banks:\s*$", text, flags=re.MULTILINE):
        if not text.endswith("\n"):
            text += "\n"
        return text + entry
    # Case 3: no banks key at all — append a fresh block.
    if not text.endswith("\n"):
        text += "\n"
    return text + "\nbanks:\n" + entry


def main() -> int:
    parser = argparse.ArgumentParser(description="Register a bank audience in the Doc Vault taxonomy")
    parser.add_argument("bank_id", help="lowercase bank id, e.g. 'absa' (becomes bank_scope)")
    parser.add_argument("--display-name", default=None, help="human display name")
    parser.add_argument("--taxonomy", default=str(_DEFAULT_TAXONOMY), help="path to taxonomy.yaml")
    args = parser.parse_args()

    bank_id = args.bank_id.strip().lower()
    if not _ID_RE.match(bank_id):
        print(f"ERROR: invalid bank_id '{bank_id}' (use a-z 0-9 - _, 3-40 chars)", file=sys.stderr)
        return 2
    display_name = args.display_name or bank_id

    path = Path(args.taxonomy)
    if not path.exists():
        print(f"ERROR: taxonomy not found: {path}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")

    if bank_id in _existing_bank_ids(text):
        print(f"OK (no-op): bank '{bank_id}' already registered.")
        return 0

    new_text = _insert_bank(text, bank_id, display_name)
    # Validate the result still parses before writing.
    yaml.safe_load(new_text)
    path.write_text(new_text, encoding="utf-8")

    folders = _bank_template_folders(text)
    print(f"Registered bank '{bank_id}' ({display_name}).")
    print("Materialised folders:")
    for f in folders:
        print(f"  03-Banks/{bank_id}/{f}")
    print("\nNext steps:")
    print("  1. Re-run Scripts/provision_docvault_sharepoint.py to create the SharePoint folders.")
    print("  2. Issue a bank access code via the portal: POST /docs/admin/grant "
          f"(audience=bank, bank_id={bank_id}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
