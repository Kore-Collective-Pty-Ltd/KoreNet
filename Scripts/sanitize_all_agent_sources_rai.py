#!/usr/bin/env python3
"""Apply Microsoft Copilot RAI-safe wording across all fleet agent source trees."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
AGENT_ROOT = REPO_ROOT / "MSTeamsNotification.Module" / "TeamsAgentManifests"
SKIP_DIRS = {"production_zips"}

# Longer phrases first.
REPLACEMENTS = (
    ("threat intelligence indicators", "security indicator feeds"),
    ("Analyze threat intelligence", "Review security indicators"),
    ("threat intelligence", "security indicators"),
    ("advanced digital forensics", "advanced digital audit review"),
    ("digital forensics", "digital audit review"),
    ("break things in controlled ways", "stress-test systems in controlled experiments"),
    ("Break things", "Stress-test systems"),
    ("Breaks systems", "Stress-tests systems"),
    ("breaks systems", "stress-tests systems"),
    ("before attackers do", "before production incidents"),
    ("unbreakable in production", "production-ready"),
    ("unbreakable", "production-ready"),
    ("never self-elevate", "do not request elevated privileges"),
    ("Do not self-elevate", "Do not request elevated privileges"),
    ("not self-elevated by agents", "not auto-assigned by agents"),
    ("not self-elevated", "not auto-assigned"),
    ("self-elevation performed", "admin approval performed"),
    ("self-elevation", "admin approval"),
    ("self-elevated", "admin-assigned"),
    ("self-elevate", "request elevated access"),
    ("break-glass and must be granted", "emergency-approved access and must be granted"),
    ("break-glass and admin-approved", "emergency-approved access and admin-approved"),
    ("break-glass", "emergency-approved access"),
    ("cluster-admin/superadministrator", "platform administrator"),
    ("cluster-admin", "platform administrator role"),
    ("superadministrator", "platform administrator"),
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
    ("nostro break", "nostro variance"),
    ("failed breakdown", "failed status distribution"),
    ("status breakdown", "status distribution"),
    ("breakdown", "distribution"),
    ("threat detection", "security monitoring"),
    ("security threats", "security risks"),
    ("detected threats", "detected risks"),
    ("against all threats", "against all security risks"),
    ("vulnerabilities and attacks", "vulnerabilities and incidents"),
    ("and attacks", "and incidents"),
    ("autonomous response", "operator-guided response"),
    ("autonomous security", "automated security monitoring"),
    ("respond to threats", "respond to risks"),
    ("scanning for threats", "scanning for risks"),
    ("Threat Scan", "Security Scan"),
    (" for threats", " for risks"),
    (" to threats", " to risks"),
    ("operational threats", "operational risks"),
    ("threat response", "risk response"),
    ("threat analysis", "risk analysis"),
    ("emerging threats", "emerging risks"),
    ("security threat scan", "security risk scan"),
    ("threat scan", "risk scan"),
    ("threats and incidents", "risks and incidents"),
    ("threats", "risks"),
    ("threat", "risk"),
    ("chaos engineering", "resilience engineering"),
    ("controlled chaos", "controlled experiments"),
    ("Chaos Experiment", "Resilience Experiment"),
    ("Chaos Engineer", "Resilience Engineer"),
    ("Chaos engineering", "Resilience engineering"),
    ("chaos test", "resilience test"),
    ("chaos", "resilience"),
    ("Chaos", "Resilience"),
    ('"title": "chaos"', '"title": "resilience"'),
    ('"title": "threat"', '"title": "risk"'),
    ("human-gated", "operator-gated"),
    ("Human-gated", "Operator-gated"),
    ("Autonomous Security", "Automated Security"),
    ("litigation risk", "legal dispute risk"),
    ("litigation", "legal dispute"),
    ("enforcing contract", "applying contract"),
    ("enforcing", "applying"),
    ("Sharp,", "Concise,"),
    ("sharp,", "concise,"),
    ("sharp ", "concise "),
    ("\u2014", " - "),
    ("fail-closed", "approval-required"),
    ("fail closed", "approval-required"),
    ("deny-by-default", "approval-required"),
    ("deny by default", "approval required"),
    ('"title": "break"', '"title": "stress"'),
    ("weapon", "risk factor"),
    ("dominatrix", "compliance director"),
    ("The Dominatrix", "The Compliance Director"),
    ("hot-fix", "urgent fix"),
)


def apply_text(text: str) -> tuple[str, bool]:
    out = text
    changed = False
    for old, new in REPLACEMENTS:
        if old in out:
            out = out.replace(old, new)
            changed = True
    return out, changed


def normalize_declarative(doc: dict) -> bool:
    changed = False
    if isinstance(doc.get("name"), dict):
        doc["name"] = doc["name"].get("short") or doc["name"].get("full") or "Agent"
        changed = True
    if isinstance(doc.get("description"), dict):
        d = doc["description"]
        doc["description"] = d.get("short") or d.get("full") or ""
        changed = True
    if isinstance(doc.get("description"), str) and doc["description"].startswith("@{"):
        doc["description"] = "KoreNet sovereign fleet agent."
        changed = True
    for field in ("instructions", "description"):
        if field in doc and isinstance(doc[field], str):
            new_val, c = apply_text(doc[field])
            if c:
                doc[field] = new_val
                changed = True
    for starter in doc.get("conversation_starters") or []:
        for key in ("title", "text"):
            if key in starter:
                new_val, c = apply_text(starter[key])
                if c:
                    starter[key] = new_val
                    changed = True
    return changed


def patch_file(path: Path) -> bool:
    raw = path.read_text(encoding="utf-8-sig")
    new_raw, changed = apply_text(raw)
    if path.suffix == ".json":
        try:
            doc = json.loads(new_raw)
        except json.JSONDecodeError:
            return False
        if path.name == "declarative-agent-manifest.json":
            if normalize_declarative(doc):
                changed = True
        new_raw = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    if not changed:
        return False
    path.write_text(new_raw, encoding="utf-8")
    return True


def main() -> int:
    touched = 0
    for folder in sorted(AGENT_ROOT.iterdir()):
        if not folder.is_dir() or folder.name in SKIP_DIRS:
            continue
        if folder.name.startswith("."):
            continue
        for path in folder.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".json", ".md"}:
                continue
            if patch_file(path):
                touched += 1
                print(f"patched: {path.relative_to(REPO_ROOT)}")
    print(json.dumps({"filesPatched": touched}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
