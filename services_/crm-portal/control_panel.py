"""Unified operator control panel for the CRM portal.

One surface from which a cross-domain process is run end to end, instead of
navigating between per-entity desks and re-keying references between them.

The catalogue below declares processes as ordered steps. Each step names the
endpoint that performs it, and its implementation status is resolved at request
time against the live Flask URL map -- never hard-coded. A step whose endpoint is
not registered reports NOT_IMPLEMENTED, so the panel cannot claim a capability the
service does not actually have.

Steps that move value are marked gated: the panel surfaces them and carries their
inputs, but execution routes through the existing runbook path (confirmation
phrase + PNR preflight). Nothing here bypasses that.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask import jsonify

from korenet_auth import require_role

# Step execution classes.
READ = "read"  # non-mutating
ACTION = "action"  # mutates KoreNet state, no value movement
GATED = "gated"  # moves value -- runbook + confirmation phrase + PNR preflight
CONTROL_PANEL_ROLES = ("admin", "superadmin", "crm_admin", "service")


def _step(
    key: str,
    label: str,
    method: str,
    rule: str,
    kind: str,
    produces: Optional[str] = None,
    requires: Optional[str] = None,
    note: Optional[str] = None,
) -> Dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "method": method.upper(),
        "rule": rule,
        "kind": kind,
        "produces": produces,
        "requires": requires,
        "note": note,
    }


# Ordered process catalogue. `requires`/`produces` name the reference that is
# carried between steps so the operator does not re-key it across systems.
PROCESSES: List[Dict[str, Any]] = [
    {
        "key": "instrument-monetisation",
        "label": "Instrument Monetisation",
        "domain": "trading",
        "summary": "Register an instrument, monetise it, convert to cash or crypto, place to treasury.",
        "steps": [
            _step(
                "register",
                "Register instrument",
                "POST",
                "/api/instruments",
                ACTION,
                produces="instrumentId",
            ),
            _step(
                "import-isin",
                "Import from ISIN registry",
                "POST",
                "/api/instruments/import-from-isin-registry",
                ACTION,
                produces="instrumentId",
            ),
            _step(
                "monetise",
                "Monetise instrument",
                "POST",
                "/api/instruments/<instrument_id>/monetise",
                GATED,
                requires="instrumentId",
                produces="proceedsRef",
                note="No executable monetisation runbook is registered. Direct execution "
                "is refused until confirmation, PNR preflight and rollback are governed.",
            ),
            _step(
                "confirm",
                "Confirm counterparty settlement",
                "POST",
                "/api/instruments/monetisations/<ref>/confirm",
                GATED,
                requires="proceedsRef",
                produces="confirmedRef",
                note="Captures the counterparty-issued settlement reference. Fails closed "
                "with RUNBOOK_REQUIRED until a reviewed runbook is registered.",
            ),
            _step(
                "to-crypto",
                "Convert proceeds to crypto",
                "POST",
                "/api/crypto/transactions",
                GATED,
                requires="proceedsRef",
                produces="cryptoTxId",
            ),
            _step(
                "to-cash",
                "Convert proceeds to cash (card load)",
                "POST",
                "/api/cards/<card_id>/fund",
                GATED,
                requires="proceedsRef",
                produces="fundingRef",
            ),
            _step(
                "treasury-place",
                "Place to treasury",
                "POST",
                "/api/treasuries/<treasury_id>/place",
                GATED,
                requires="confirmedRef",
                note="Direct treasury balance mutation is prohibited. A registered, "
                "confirmation-gated runbook is required.",
            ),
        ],
    },
    {
        "key": "payroll-run",
        "label": "Payroll Run",
        "domain": "payroll",
        "summary": "Execute a payroll run, provision cards, load funds, distribute payslips.",
        "steps": [
            _step("prepare", "Create payroll record", "POST", "/api/payroll", ACTION),
            _step(
                "run",
                "Execute payroll run",
                "POST",
                "/api/payroll/run",
                GATED,
                produces="runRef",
            ),
            _step(
                "provision-cards",
                "Provision payroll cards",
                "POST",
                "/api/payroll/cards/provision",
                ACTION,
            ),
            _step(
                "load-cards",
                "Load payroll cards",
                "POST",
                "/api/payroll/cards/load",
                GATED,
                requires="runRef",
            ),
            _step(
                "sync-settlement",
                "Sync settlement",
                "POST",
                "/api/payroll/runs/<run_ref>/sync-settlement",
                ACTION,
                requires="runRef",
            ),
            _step(
                "payslips",
                "Generate and send payslips",
                "POST",
                "/api/payroll/payslips/generate-all",
                ACTION,
                requires="runRef",
            ),
        ],
    },
    {
        "key": "crypto-settlement",
        "label": "Crypto Settlement",
        "domain": "crypto",
        "summary": "Record a crypto transaction and reconcile it against authoritative outcomes.",
        "steps": [
            _step(
                "create",
                "Record crypto transaction",
                "POST",
                "/api/crypto/transactions",
                GATED,
                produces="cryptoTxId",
            ),
            _step(
                "reconcile",
                "Reconcile against Fabric outcome",
                "POST",
                "/api/crypto/transactions/reconcile",
                ACTION,
                requires="cryptoTxId",
            ),
        ],
    },
    {
        "key": "card-issuance",
        "label": "Card Issuance and Funding",
        "domain": "cards",
        "summary": "Issue a card, pair its vault, activate it and fund it.",
        "steps": [
            _step(
                "issue", "Issue card", "POST", "/api/cards", ACTION, produces="cardId"
            ),
            _step("pair-vault", "Pair vault", "POST", "/api/vaults/pair", ACTION),
            _step(
                "activate",
                "Activate sovereign stack",
                "POST",
                "/api/payroll/cards/activate-sovereign-stack",
                ACTION,
                requires="cardId",
            ),
            _step(
                "fund",
                "Fund card",
                "POST",
                "/api/cards/<card_id>/fund",
                GATED,
                requires="cardId",
                produces="fundingRef",
            ),
        ],
    },
    {
        "key": "ecosystem-fanout",
        "label": "Ecosystem Wiring and Fan-out",
        "domain": "platform",
        "summary": "Discover every wired KoreNet surface (orchestrators, control planes, "
        "gateways, services, fibre, meshes, topology, agents, bots, apps, sites, "
        "functions, panels, boards) and notify-only fan-out across them.",
        "steps": [
            _step(
                "surfaces",
                "List wired surfaces",
                "GET",
                "/api/ecosystem/surfaces",
                READ,
                produces="surfaceSet",
            ),
            _step(
                "topology",
                "Render ecosystem topology",
                "GET",
                "/api/ecosystem/topology",
                READ,
            ),
            _step(
                "health",
                "Ecosystem wiring health",
                "GET",
                "/api/ecosystem/health",
                READ,
            ),
            _step(
                "fanout",
                "Notify-only fan-out",
                "POST",
                "/api/ecosystem/fanout",
                ACTION,
                produces="fanoutId",
                note="Resolves the target set, LICK-signs an envelope and records a "
                "fan-out ledger entry. Notify-only: no target executes a value "
                "movement; state-changing surfaces stay gated.",
            ),
            _step(
                "ledger",
                "Fan-out ledger",
                "GET",
                "/api/ecosystem/fanout/ledger",
                READ,
                requires="fanoutId",
            ),
        ],
    },
]


def _registered_routes(app) -> Dict[str, set]:
    """Map every registered rule to the HTTP methods it accepts."""
    routes: Dict[str, set] = {}
    for rule in app.url_map.iter_rules():
        routes.setdefault(str(rule.rule), set()).update(rule.methods or set())
    return routes


def _resolve_step(step: Dict[str, Any], routes: Dict[str, set]) -> Dict[str, Any]:
    methods = routes.get(step["rule"])
    if methods is None:
        status = "NOT_IMPLEMENTED"
        detail = f"No route registered for {step['rule']}"
    elif step["method"] not in methods:
        status = "NOT_IMPLEMENTED"
        detail = (
            f"{step['rule']} exists but does not accept {step['method']} "
            f"(accepts {', '.join(sorted(m for m in methods if m not in ('HEAD', 'OPTIONS')))})"
        )
    elif step["kind"] == GATED:
        status = "GATED"
        detail = "Requires runbook confirmation phrase and PNR preflight."
    else:
        status = "AVAILABLE"
        detail = None

    resolved = dict(step)
    resolved["status"] = status
    resolved["detail"] = step.get("note") or detail
    return resolved


def build_catalogue(app) -> Dict[str, Any]:
    routes = _registered_routes(app)
    processes = []
    for proc in PROCESSES:
        steps = [_resolve_step(s, routes) for s in proc["steps"]]
        counts: Dict[str, int] = {}
        for s in steps:
            counts[s["status"]] = counts.get(s["status"], 0) + 1
        processes.append(
            {
                **{k: v for k, v in proc.items() if k != "steps"},
                "steps": steps,
                "counts": counts,
                "runnableEndToEnd": counts.get("NOT_IMPLEMENTED", 0) == 0,
            }
        )
    return {
        "processes": processes,
        "totals": {
            "processes": len(processes),
            "runnableEndToEnd": sum(1 for p in processes if p["runnableEndToEnd"]),
            "stepsNotImplemented": sum(
                p["counts"].get("NOT_IMPLEMENTED", 0) for p in processes
            ),
        },
    }


def register_control_panel(app) -> None:
    @app.route("/api/control-panel/processes", methods=["GET"])
    @require_role(*CONTROL_PANEL_ROLES)
    def api_control_panel_processes():
        return jsonify(build_catalogue(app))

    @app.route("/api/control-panel/gaps", methods=["GET"])
    @require_role(*CONTROL_PANEL_ROLES)
    def api_control_panel_gaps():
        catalogue = build_catalogue(app)
        gaps = [
            {
                "process": p["key"],
                "processLabel": p["label"],
                "step": s["key"],
                "stepLabel": s["label"],
                "endpoint": f"{s['method']} {s['rule']}",
                "detail": s["detail"],
            }
            for p in catalogue["processes"]
            for s in p["steps"]
            if s["status"] == "NOT_IMPLEMENTED"
        ]
        return jsonify({"gaps": gaps, "count": len(gaps)})
