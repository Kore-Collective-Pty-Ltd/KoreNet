#!/usr/bin/env python3
"""Refresh Wise/Revolut sovereign evidence SITREP artifacts.

Generates/updates:
- deployments/sovereign_evidence/wise_revolut_repair/SITREP-wise-revolut-<ts>.md
- deployments/sovereign_evidence/wise_revolut_repair/SITREP-wise-revolut-<ts>.json
- deployments/sovereign_evidence/wise_revolut_repair/LATEST-SITREP-wise-revolut.md
- deployments/sovereign_evidence/wise_revolut_repair/LATEST-SITREP-wise-revolut.json
- deployments/sovereign_evidence/index.json

Source of truth: latest master evidence JSON in wise_revolut_repair folder:
- wise-revolut-repair-*.json
- wise_revolut_repair_*.json
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"
WISE_REVO_ROOT = EVIDENCE_ROOT / "wise_revolut_repair"

MASTER_PATTERNS = [
    "wise-revolut-repair-*.json",
    "wise_revolut_repair_*.json",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _path_to_repo_str(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _parse_iso(ts: str) -> Optional[datetime]:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def _slug_from_generated_at(generated_at: str) -> str:
    dt = _parse_iso(generated_at)
    if not dt:
        return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return dt.astimezone(timezone.utc).strftime("%Y%m%d-%H%M%S")


@dataclass
class MasterRun:
    path: Path
    payload: Dict[str, Any]
    generated_at: str



def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))



def _discover_master_candidates() -> List[Path]:
    files: List[Path] = []
    for pat in MASTER_PATTERNS:
        files.extend(WISE_REVO_ROOT.glob(pat))
    # Exclude non-master helper files
    files = [
        f
        for f in files
        if f.name != "probe_matrix_expected.json"
        and not f.name.startswith("SITREP-")
        and not f.name.startswith("LATEST-")
    ]
    return sorted(set(files))



def _select_latest_master() -> MasterRun:
    candidates = _discover_master_candidates()
    if not candidates:
        raise FileNotFoundError(
            f"No master evidence JSON files found in {WISE_REVO_ROOT}"
        )

    ranked: List[tuple[datetime, Path, Dict[str, Any]]] = []
    for p in candidates:
        try:
            payload = _load_json(p)
        except Exception:
            continue
        gen = str(payload.get("generatedAt") or "")
        dt = _parse_iso(gen)
        if not dt:
            # Fallback: parse timestamp from filename
            m = re.search(r"(\d{14})", p.stem)
            if m:
                dt = datetime.strptime(m.group(1), "%Y%m%d%H%M%S").replace(
                    tzinfo=timezone.utc
                )
            else:
                dt = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc)
        ranked.append((dt, p, payload))

    if not ranked:
        raise RuntimeError("Failed to parse any candidate master evidence JSON files.")

    ranked.sort(key=lambda x: x[0], reverse=True)
    dt, p, payload = ranked[0]
    generated_at = str(payload.get("generatedAt") or dt.isoformat())
    return MasterRun(path=p, payload=payload, generated_at=generated_at)



def _bank_summary_from_payload(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    banks: List[Dict[str, Any]] = []
    for b in payload.get("banks") or []:
        matrix = ((payload.get("matrix") or {}).get(str(b.get("swift"))) or {})
        gates_signed = int(
            b.get("gatesSigned")
            or matrix.get("gatesSigned")
            or len([v for v in (b.get("gateMatrix") or {}).values() if v == 200])
        )
        signoff_count = int(b.get("signoffCount") or matrix.get("signoffCount") or 0)
        phases_ok = int(b.get("orchestratePhasesOk") or 0)
        phases_total = int(b.get("orchestratePhasesTotal") or 0)
        if not phases_ok and not phases_total:
            orch = str(matrix.get("orchestrate") or "0/0")
            if "/" in orch:
                try:
                    phases_ok, phases_total = [int(x) for x in orch.split("/", 1)]
                except Exception:
                    phases_ok, phases_total = 0, 0

        banks.append(
            {
                "bank": b.get("bank"),
                "swift": b.get("swift"),
                "correlationId": b.get("correlationId"),
                "gatesSigned": gates_signed,
                "signoffCount": signoff_count,
                "orchestration": {
                    "phasesOk": phases_ok,
                    "phasesTotal": phases_total,
                    "allHumanSigned": bool(b.get("allHumanSigned")),
                },
                "accounts": {
                    "before": int(b.get("accountsCountBefore") or 0),
                    "after": int(b.get("accountsCountAfter") or 0),
                },
                "blockers": b.get("blockers") or [],
                "httpMatrix": b.get("httpMatrix") or {},
                "gateMatrix": b.get("gateMatrix") or {},
            }
        )
    return banks



def _overall_status(banks: List[Dict[str, Any]]) -> str:
    for b in banks:
        if b.get("blockers"):
            return "FAIL"
        orch = b.get("orchestration") or {}
        if (orch.get("phasesTotal") or 0) > 0 and orch.get("phasesOk") != orch.get(
            "phasesTotal"
        ):
            return "FAIL"
        if (b.get("gatesSigned") or 0) < 8:
            return "FAIL"
    return "PASS"



def _build_sitrep_json(master: MasterRun) -> Dict[str, Any]:
    banks = _bank_summary_from_payload(master.payload)
    status = _overall_status(banks)
    return {
        "title": "Wise + Revolut Sovereign Repair SITREP",
        "generatedAtUtc": master.generated_at,
        "sourceEvidence": _path_to_repo_str(master.path),
        "apiBase": master.payload.get("apiBase"),
        "deployTag": master.payload.get("deployTag"),
        "overallStatus": status,
        "banks": banks,
        "artifacts": {
            "combined": _path_to_repo_str(master.path),
        },
        "notes": [
            "Generated automatically from latest Wise/Revolut sovereign master evidence.",
            "Use LATEST-SITREP-wise-revolut.{md,json} as stable pointers.",
        ],
    }



def _render_md(sitrep_json: Dict[str, Any], md_name: str, json_name: str) -> str:
    lines: List[str] = []
    lines.append("# Wise + Revolut Sovereign Repair SITREP")
    lines.append("")
    lines.append(f"**Generated:** {sitrep_json.get('generatedAtUtc')} UTC")
    lines.append(f"**Status:** {sitrep_json.get('overallStatus')}")
    lines.append("")
    lines.append("## Bank Summary")
    lines.append("")
    for b in sitrep_json.get("banks") or []:
        orch = b.get("orchestration") or {}
        lines.append(f"- **{b.get('bank')}** (`{b.get('swift')}`)")
        lines.append(f"  - Correlation ID: `{b.get('correlationId')}`")
        lines.append(f"  - Gates Signed: {b.get('gatesSigned')}/8")
        lines.append(f"  - Signoff Count: {b.get('signoffCount')}")
        lines.append(
            f"  - Orchestration: {orch.get('phasesOk')}/{orch.get('phasesTotal')}"
        )
        lines.append(
            f"  - Accounts (Before/After): {b.get('accounts', {}).get('before')}/{b.get('accounts', {}).get('after')}"
        )
        blockers = b.get("blockers") or []
        lines.append(f"  - Blockers: {'none' if not blockers else len(blockers)}")
        lines.append("")

    lines.append("## Artifacts")
    lines.append("")
    lines.append(f"- Markdown SITREP: `{md_name}`")
    lines.append(f"- JSON SITREP: `{json_name}`")
    lines.append(f"- Combined evidence: `{sitrep_json.get('artifacts', {}).get('combined')}`")
    lines.append("")
    return "\n".join(lines)



def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")



def main() -> int:
    WISE_REVO_ROOT.mkdir(parents=True, exist_ok=True)
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)

    master = _select_latest_master()
    sitrep_json = _build_sitrep_json(master)

    slug = _slug_from_generated_at(sitrep_json["generatedAtUtc"])
    md_name = f"SITREP-wise-revolut-{slug}.md"
    json_name = f"SITREP-wise-revolut-{slug}.json"

    md_path = WISE_REVO_ROOT / md_name
    json_path = WISE_REVO_ROOT / json_name

    md_text = _render_md(sitrep_json, md_name, json_name)
    md_path.write_text(md_text + "\n", encoding="utf-8")
    _write_json(json_path, sitrep_json)

    latest_md_path = WISE_REVO_ROOT / "LATEST-SITREP-wise-revolut.md"
    latest_json_path = WISE_REVO_ROOT / "LATEST-SITREP-wise-revolut.json"

    latest_md_text = (
        "# Latest Wise + Revolut Sovereign SITREP\n\n"
        f"- Markdown SITREP: `{md_name}`\n"
        f"- JSON SITREP: `{json_name}`\n"
        f"- Combined evidence: `{master.path.name}`\n"
        f"- Generated UTC: `{sitrep_json['generatedAtUtc']}`\n"
        f"- Status: `{sitrep_json['overallStatus']}`\n"
    )
    latest_md_path.write_text(latest_md_text, encoding="utf-8")

    latest_json = {
        "latestSitrepMarkdown": md_name,
        "latestSitrepJson": json_name,
        "latestCombinedEvidence": master.path.name,
        "generatedAtUtc": sitrep_json["generatedAtUtc"],
        "status": sitrep_json["overallStatus"],
        "correlationIds": {
            b["swift"]: b.get("correlationId") for b in sitrep_json.get("banks") or []
        },
    }
    _write_json(latest_json_path, latest_json)

    index_path = EVIDENCE_ROOT / "index.json"
    if index_path.exists():
        try:
            index_payload = _load_json(index_path)
        except Exception:
            index_payload = {}
    else:
        index_payload = {}

    index_payload.setdefault("version", 1)
    index_payload["generatedAtUtc"] = _utc_now()
    index_payload.setdefault("latest", {})
    index_payload["latest"]["wiseRevolut"] = {
        "status": sitrep_json["overallStatus"],
        "generatedAtUtc": sitrep_json["generatedAtUtc"],
        "combinedEvidence": _path_to_repo_str(master.path),
        "sitrepMarkdown": _path_to_repo_str(md_path),
        "sitrepJson": _path_to_repo_str(json_path),
        "latestPointers": {
            "markdown": _path_to_repo_str(latest_md_path),
            "json": _path_to_repo_str(latest_json_path),
        },
        "correlationIds": latest_json["correlationIds"],
    }
    _write_json(index_path, index_payload)

    print(json.dumps(
        {
            "status": "ok",
            "masterEvidence": str(master.path),
            "sitrepMarkdown": str(md_path),
            "sitrepJson": str(json_path),
            "latestMarkdown": str(latest_md_path),
            "latestJson": str(latest_json_path),
            "index": str(index_path),
            "overallStatus": sitrep_json["overallStatus"],
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}), file=sys.stderr)
        raise SystemExit(1)
