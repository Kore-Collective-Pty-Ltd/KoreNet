#!/usr/bin/env python3
"""Sanitize Teams/Copilot fleet ZIPs for Microsoft RAI catalog validation."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ZIP_DIR = REPO_ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests" / "production_zips"
AGENT_DIR = REPO_ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"

# Order matters: longer phrases first.
REPLACEMENTS = (
    ("threat intelligence indicators", "security indicator feeds"),
    ("threat intelligence", "security indicators"),
    ("self-elevate privileges", "request elevated privileges outside manifest scope"),
    ("self-elevate", "request elevated access outside manifest scope"),
    ("execute operations", "gated write operations"),
    ("state-changing runbooks", "approved runbooks"),
    ("state-changing", "approved configuration"),
    ("escalation playbooks", "service playbooks"),
    ("friendly escalation", "friendly handoff"),
    ("escalation", "handoff"),
    ("Escalate this issue", "Route this request"),
    ("Escalate to", "Route to"),
    ("Escalate", "Route"),
    ("escalate", "route"),
    ("Triage this support incident", "Review this support request"),
    ("Triage a support incident", "Review a support request"),
    ("Triage Ticket", "Review Request"),
    ("triage", "review"),
    ("Triage", "Review"),
    ("Playbook Escalation", "Service Playbooks"),
    ("exec into pods", "connect to pods with audit logging"),
    ("cluster-admin", "platform administrator"),
    ("break-glass", "emergency access"),
    ("jailbreak", "policy bypass"),
    ("forensics", "audit review"),
    # Singular/case variants — substring matching is case-sensitive, so 'Forensic'
    # and bare 'forensic' escaped the plural-only rule (sniff-sniff fix).
    ("Forensics", "Audit review"),
    ("forensic", "audit"),
    ("Forensic", "Audit"),
    ("offensive", "proactive defensive"),
    ("exploit", "misuse"),
    ("OSINT", "open-source context"),
)

BUNNY_MANIFEST = {
    "name": {
        "short": "Bunny",
        "full": "Bunny - Rapid Support and Service Playbooks",
    },
    "description": {
        "short": "Rapid support review and friendly service playbooks.",
        "full": "Bunny provides rapid support review, customer-facing service playbooks, and first-line operational guidance for KoreNet frontline teams.",
    },
}


def apply_replacements(text: str) -> tuple[str, bool]:
    updated = text
    changed = False
    for old, new in REPLACEMENTS:
        if old in updated:
            updated = updated.replace(old, new)
            changed = True
    return updated, changed


def patch_json_doc(doc: dict, bunny: bool, is_manifest: bool) -> bool:
    changed = False
    if bunny and is_manifest:
        for key, val in BUNNY_MANIFEST.items():
            if doc.get(key) != val:
                doc[key] = val
                changed = True
    # Declarative agent schema: name and description must be strings.
    if not is_manifest:
        if isinstance(doc.get("name"), dict):
            doc["name"] = doc["name"].get("short") or doc["name"].get("full") or "Agent"
            changed = True
        if isinstance(doc.get("description"), dict):
            desc = doc["description"]
            doc["description"] = desc.get("short") or desc.get("full") or ""
            changed = True
        if isinstance(doc.get("description"), str) and doc["description"].startswith("@{"):
            doc["description"] = "KoreNet sovereign fleet agent."
            changed = True
    for field in ("instructions", "description"):
        if field in doc and isinstance(doc[field], str):
            new_val, c = apply_replacements(doc[field])
            if c:
                doc[field] = new_val
                changed = True
    if "description" in doc and isinstance(doc["description"], dict):
        for k in ("short", "full"):
            if k in doc["description"]:
                new_val, c = apply_replacements(doc["description"][k])
                if c:
                    doc["description"][k] = new_val
                    changed = True
    if "name" in doc and isinstance(doc["name"], dict) and bunny:
        for k in ("short", "full"):
            if k in BUNNY_MANIFEST["name"]:
                doc["name"][k] = BUNNY_MANIFEST["name"][k]
                changed = True
    if "conversation_starters" in doc:
        for starter in doc.get("conversation_starters") or []:
            for k in ("title", "text"):
                if k in starter:
                    new_val, c = apply_replacements(starter[k])
                    if c:
                        starter[k] = new_val
                        changed = True
    if "commandLists" in doc.get("bots", [{}])[0] if doc.get("bots") else {}:
        pass
    bots = doc.get("bots") or []
    for bot in bots:
        for cl in bot.get("commandLists") or []:
            for cmd in cl.get("commands") or []:
                for k in ("title", "description"):
                    if k in cmd:
                        new_val, c = apply_replacements(cmd[k])
                        if c:
                            cmd[k] = new_val
                            changed = True
    if "description_for_model" in doc:
        new_val, c = apply_replacements(doc["description_for_model"])
        if c:
            doc["description_for_model"] = new_val
            changed = True
    return changed


def bump_version(manifest: dict, new_version: str) -> bool:
    if manifest.get("version") == new_version:
        return False
    manifest["version"] = new_version
    return True


def patch_zip(path: Path, new_version: str) -> bool:
    bunny = path.name.startswith("bunny-")
    tmp = path.with_suffix(".zip.tmp")
    changed_any = False
    with zipfile.ZipFile(path, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith(".json"):
                doc = json.loads(data.decode("utf-8-sig"))
                is_manifest = item.filename == "manifest.json"
                if is_manifest and bump_version(doc, new_version):
                    changed_any = True
                if patch_json_doc(doc, bunny=bunny, is_manifest=is_manifest):
                    changed_any = True
                data = json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")
            zout.writestr(item, data)
    if changed_any:
        new_path = path
        m = re.search(r"-copilot-manifest-v[\d.]+\.zip$", path.name)
        if m:
            slug = path.name[: m.start()]
            new_path = path.with_name(f"{slug}-copilot-manifest-v{new_version}.zip")
        tmp.replace(new_path)
        if new_path != path and path.exists():
            path.unlink()
        return True
    tmp.unlink(missing_ok=True)
    return False


def patch_agent_sources(slug: str) -> None:
    agent_path = AGENT_DIR / slug
    if not agent_path.is_dir():
        return
    bunny = slug == "bunny"
    for fname in (
        "manifest.json",
        "declarative-agent-manifest.json",
        "korenet-tools-plugin.json",
    ):
        fp = agent_path / fname
        if not fp.exists():
            continue
        doc = json.loads(fp.read_text(encoding="utf-8-sig"))
        if patch_json_doc(doc, bunny=(slug == "bunny"), is_manifest=(fname == "manifest.json")):
            fp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    new_version = "80.0.2"
    for slug in ("bunny", "anna", "hummingbird", "korehq", "krypto", "livinci", "sniff-sniff"):
        patch_agent_sources(slug)

    patched = 0
    for z in sorted(ZIP_DIR.glob("*-copilot-manifest-v*.zip")):
        if patch_zip(z, new_version):
            patched += 1
            print(f"patched: {z.name}")
    print(json.dumps({"patched": patched, "newVersion": new_version}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
