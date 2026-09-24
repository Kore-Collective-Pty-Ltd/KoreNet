"""Verdict dashboards (Phase 4).

Pure aggregation of the monitor's in-memory state into a compact operational
summary, plus a dependency-free HTML render. No I/O; the FastAPI layer supplies
the live state and serves the output. Numbers are exact integer counts.
"""

from __future__ import annotations

import html
from datetime import datetime, timezone
from typing import Dict, List, Sequence

from .models import ControlCheck, Verdict
from .predictive import GapForecast, RiskLevel

_VERDICT_ORDER = (Verdict.PASS, Verdict.PENDING, Verdict.STALE, Verdict.GAP)
_RISK_ORDER = (RiskLevel.OK, RiskLevel.AT_RISK, RiskLevel.LIKELY_GAP)


def build_summary(
    checks: Sequence[ControlCheck],
    forecasts: Sequence[GapForecast],
    holds: Sequence[Dict[str, object]],
    silence: Dict[str, object],
    now: datetime | None = None,
) -> Dict[str, object]:
    """Aggregate live monitor state into a deterministic dashboard document."""
    now = now or datetime.now(timezone.utc)

    by_verdict: Dict[str, int] = {v.value: 0 for v in _VERDICT_ORDER}
    by_workflow: Dict[str, Dict[str, int]] = {}
    for c in checks:
        by_verdict[c.verdict.value] = by_verdict.get(c.verdict.value, 0) + 1
        wf = by_workflow.setdefault(c.workflow_type, {})
        wf[c.verdict.value] = wf.get(c.verdict.value, 0) + 1

    open_gaps = [
        c.to_dict() for c in checks if c.verdict in (Verdict.GAP, Verdict.STALE)
    ]

    by_risk: Dict[str, int] = {r.value: 0 for r in _RISK_ORDER}
    at_risk_open: List[Dict[str, object]] = []
    for f in forecasts:
        by_risk[f.risk.value] = by_risk.get(f.risk.value, 0) + 1
        if f.risk in (RiskLevel.AT_RISK, RiskLevel.LIKELY_GAP):
            at_risk_open.append(f.to_dict())

    streams = silence.get("streams", {}) if isinstance(silence, dict) else {}
    silent_streams = [
        name for name, s in streams.items() if isinstance(s, dict) and s.get("silent")
    ]

    return {
        "service": "event-compliance-monitor",
        "generatedAt": now.isoformat(),
        "executionMode": "read-only/shadow",
        "totals": {
            "checks": len(checks),
            "openGaps": len(open_gaps),
            "forecasts": len(forecasts),
            "atRisk": len(at_risk_open),
            "holdsRecommended": len(holds),
            "silentStreams": len(silent_streams),
        },
        "byVerdict": by_verdict,
        "byWorkflow": by_workflow,
        "byRisk": by_risk,
        "silentStreams": sorted(silent_streams),
        "streams": streams,
        "openGaps": open_gaps,
        "atRisk": at_risk_open,
        "holds": list(holds),
    }


def _cell(v: object) -> str:
    return html.escape(str(v))


def render_html(summary: Dict[str, object]) -> str:
    """Render the summary as a self-contained HTML dashboard (no external assets)."""
    totals = summary.get("totals", {})
    by_verdict = summary.get("byVerdict", {})
    by_risk = summary.get("byRisk", {})
    streams = summary.get("streams", {})
    holds = summary.get("holds", [])
    at_risk = summary.get("atRisk", [])

    def kpi(label: str, value: object, danger: bool = False) -> str:
        cls = "kpi danger" if danger else "kpi"
        return (
            f'<div class="{cls}"><div class="num">{_cell(value)}</div>'
            f'<div class="lbl">{_cell(label)}</div></div>'
        )

    kpis = "".join(
        [
            kpi("Checks", totals.get("checks", 0)),
            kpi("Open gaps", totals.get("openGaps", 0), bool(totals.get("openGaps"))),
            kpi("At risk", totals.get("atRisk", 0), bool(totals.get("atRisk"))),
            kpi(
                "Holds recommended",
                totals.get("holdsRecommended", 0),
                bool(totals.get("holdsRecommended")),
            ),
            kpi(
                "Silent streams",
                totals.get("silentStreams", 0),
                bool(totals.get("silentStreams")),
            ),
        ]
    )

    verdict_rows = "".join(
        f"<tr><td>{_cell(k)}</td><td>{_cell(v)}</td></tr>"
        for k, v in by_verdict.items()
    )
    risk_rows = "".join(
        f"<tr><td>{_cell(k)}</td><td>{_cell(v)}</td></tr>" for k, v in by_risk.items()
    )
    stream_rows = "".join(
        f"<tr><td>{_cell(name)}</td>"
        f"<td>{_cell((s or {}).get('lastSeen'))}</td>"
        f"<td>{_cell((s or {}).get('silentSeconds'))}</td>"
        f"<td>{'SILENT' if (s or {}).get('silent') else 'ok'}</td></tr>"
        for name, s in (streams.items() if isinstance(streams, dict) else [])
    )
    hold_rows = "".join(
        f"<tr><td>{_cell(h.get('workflowType'))}</td>"
        f"<td>{_cell(h.get('correlationId'))}</td>"
        f"<td>{_cell(h.get('trigger'))}</td>"
        f"<td>{_cell(h.get('runbookId'))}</td></tr>"
        for h in holds
        if isinstance(h, dict)
    )
    risk_detail_rows = "".join(
        f"<tr><td>{_cell(f.get('workflowType'))}</td>"
        f"<td>{_cell(f.get('correlationId'))}</td>"
        f"<td>{_cell(f.get('risk'))}</td>"
        f"<td>{_cell(f.get('secondsToDeadline'))}</td></tr>"
        for f in at_risk
        if isinstance(f, dict)
    )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet Event Compliance Monitor</title>
<style>
 body{{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:0;background:#0f1115;color:#e6e6e6}}
 header{{padding:16px 24px;background:#161a22;border-bottom:1px solid #262b36}}
 h1{{font-size:18px;margin:0}} .mode{{color:#8a93a2;font-size:12px}}
 .kpis{{display:flex;flex-wrap:wrap;gap:12px;padding:20px 24px}}
 .kpi{{background:#161a22;border:1px solid #262b36;border-radius:10px;padding:14px 18px;min-width:120px}}
 .kpi.danger{{border-color:#7a2530;background:#2a1418}}
 .kpi .num{{font-size:28px;font-weight:700}} .kpi .lbl{{color:#8a93a2;font-size:12px}}
 section{{padding:0 24px 24px}} h2{{font-size:14px;color:#b7c0cf}}
 table{{border-collapse:collapse;width:100%;font-size:13px}}
 th,td{{text-align:left;padding:6px 10px;border-bottom:1px solid #262b36}}
 th{{color:#8a93a2;font-weight:600}}
</style></head>
<body>
<header><h1>KoreNet Event Compliance Monitor</h1>
<div class="mode">read-only / shadow-mode · generated {_cell(summary.get('generatedAt'))}</div></header>
<div class="kpis">{kpis}</div>
<section><h2>Verdicts</h2><table><tr><th>Verdict</th><th>Count</th></tr>{verdict_rows}</table></section>
<section><h2>Gap risk (predictive)</h2><table><tr><th>Risk</th><th>Count</th></tr>{risk_rows}</table>
<table><tr><th>Workflow</th><th>correlationId</th><th>Risk</th><th>Secs to deadline</th></tr>{risk_detail_rows}</table></section>
<section><h2>Stream liveness (silence detection)</h2>
<table><tr><th>Stream</th><th>Last seen</th><th>Silent (s)</th><th>State</th></tr>{stream_rows}</table></section>
<section><h2>Hold recommendations (money workflows · shadow-only)</h2>
<table><tr><th>Workflow</th><th>correlationId</th><th>Trigger</th><th>Runbook</th></tr>{hold_rows}</table></section>
</body></html>"""
