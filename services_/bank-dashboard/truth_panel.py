# -*- coding: utf-8 -*-
"""Truthful reporting helpers for KoreNet dashboard surfaces.

Directive §3/§4/§8: a read-only surface must faithfully report underlying
state. Where a module/page has no wired telemetry or evidence source, the
surface MUST render an explicit ``unverified`` state naming the missing
dependency — never canned success, uptime, volume, or connectivity claims.

These helpers emit the HTML fragments used by the legacy ``*-dashboard``
Flask services so that placeholder-free output is uniform across the fleet.
"""

from __future__ import annotations

import html
import os
import time
from typing import Iterable, Mapping, Optional, Sequence, Tuple


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _badge(kind: str, label: str) -> str:
    colours = {
        "unverified": ("#d97706", "rgba(217,119,6,.15)"),
        "blocked": ("#ef4444", "rgba(239,68,68,.15)"),
        "verified": ("#22c55e", "rgba(34,197,94,.15)"),
        "process-up": ("#22c55e", "rgba(34,197,94,.15)"),
        "info": ("#38bdf8", "rgba(56,189,248,.15)"),
    }
    fg, bg = colours.get(kind, colours["info"])
    return (
        f'<span style="display:inline-block;padding:2px 10px;border-radius:10px;'
        f'font-size:11px;font-weight:700;letter-spacing:.06em;'
        f'background:{bg};color:{fg};border:1px solid {fg}55">{esc(label)}</span>'
    )


def unverified_panel(
    title: str,
    *,
    service: str,
    dependency: str = "telemetry source",
    note: Optional[str] = None,
    endpoints: Optional[Sequence[Tuple[str, str]]] = None,
) -> str:
    """Render a truthful 'unverified' body for a surface with no data source.

    ``endpoints`` is a sequence of (method+path, description) tuples for the
    real JSON APIs the service does expose, so the page still aids navigation.
    """
    default_note = (
        "No {dep} is wired to this view. Nothing on this page asserts live "
        "operational state. Any previously displayed metrics, uptime figures, "
        "status badges, volumes, or connectivity indicators were static "
        "placeholders and have been removed as non-evidential."
    ).format(dep=dependency)
    rows = ""
    if endpoints:
        lis = "\n".join(
            f'<tr><td style="font-family:monospace;font-size:11px;color:#8ab4f8">{esc(p)}</td>'
            f'<td style="font-size:11px;color:#9aa4b2">{esc(d)}</td></tr>'
            for p, d in endpoints
        )
        rows = (
            '<table style="width:100%;border-collapse:collapse;margin-top:12px">'
            '<thead><tr><th style="text-align:left;font-size:11px;color:#6b7280;'
            'padding:4px 6px;border-bottom:1px solid #273045">Endpoint</th>'
            '<th style="text-align:left;font-size:11px;color:#6b7280;padding:4px 6px;'
            'border-bottom:1px solid #273045">Description</th></tr></thead>'
            f"<tbody>{lis}</tbody></table>"
        )
    return f"""
<div style="max-width:960px;margin:0 auto">
  <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
    <h1 style="margin:0;font-size:22px;color:#e6edf3">{esc(title)}</h1>
    {_badge("unverified", "UNVERIFIED")}
  </div>
  <div style="background:#141b2d;border:1px solid #2a3550;border-left:4px solid #d97706;
              border-radius:8px;padding:16px 18px;color:#cbd5e1;font-size:13px;line-height:1.6">
    <p style="margin:0 0 8px 0"><strong style="color:#fbbf24">State: unverified
    — blocked: {esc(dependency)}.</strong></p>
    <p style="margin:0">{esc(note or default_note)}</p>
  </div>
  {('<div style="margin-top:18px"><h2 style="font-size:14px;color:#e6edf3">'
    'Real endpoints exposed by this service</h2>' + rows + '</div>') if endpoints else ''}
  <div style="margin-top:18px;font-size:11px;color:#6b7280">
    Service: {esc(service)} · Rendered {esc(time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime()))}
  </div>
</div>
"""


def process_health(service: str) -> dict:
    """Truthful liveness: reports only that this Python process is serving.

    Deliberately carries no uptime %, no replica counts, no 'tier' claims —
    those were fabricated by the legacy templates.
    """
    return {
        "status": "up",
        "scope": "process_liveness_only",
        "service": service,
        "note": (
            "process liveness only — carries no claim about upstream "
            "dependencies, replicas, or settlement state"
        ),
    }


def readiness(readiness_probe) -> Tuple[dict, int]:
    """Run a caller-supplied probe -> (payload, http_status).

    ``readiness_probe`` must return (ready: bool, detail: Mapping). This keeps
    every service honest about what it actually checked rather than returning
    a canned 'ready'.
    """
    ready, detail = readiness_probe()
    status = 200 if ready else 503
    payload = {
        "status": "ready" if ready else "not_ready",
        "service": detail.get("service"),
        "checks": detail.get("checks", {}),
        "blocked": detail.get("blocked"),
    }
    return payload, status


def env_flag_ready(name: str) -> Tuple[bool, str]:
    val = os.getenv(name, "").strip()
    return bool(val), ("configured" if val else f"missing env {name}")
