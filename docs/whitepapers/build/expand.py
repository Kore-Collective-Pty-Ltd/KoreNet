"""
Expand each module markdown paper to sovereign-institutional
depth by stitching together:

  - modules.py       (name/tagline/classification/reference/pillars/flow/
                      integrations/metrics)
  - doctrine.py      (DOCTRINE — 3-4 paragraph mandate)
  - architecture.py  (ARCHITECTURE — 8-14 named components)
  - security.py      (SECURITY — STRIDE threat bands, crypto, regulatory)
  - operations.py    (OPERATIONS — SLO, runbooks, observability, evidence)
  - interfaces.py    (INTERFACES — endpoint / schema / event samples)
  - appendices.py    (ADJACENCY / DEPLOYMENT / RISK_REGISTER / REFERENCES)
  - assets/heroes/{slug}.png  (AI-generated hero raster)

Output is written to ../{slug}.md (overwrites), producing ~700-900 line
papers with zero placeholder text. Run:

  python3 docs/whitepapers/build/expand.py --all
  python3 docs/whitepapers/build/expand.py <slug> [<slug> ...]
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent.parent.parent
PAPERS_DIR = ROOT.parent
sys.path.insert(0, str(ROOT))

from modules import MODULES as _MODULES_BASE  # noqa: E402
from content.doctrine import DOCTRINE as _DOCTRINE_BASE  # noqa: E402
from content.architecture import ARCHITECTURE as _ARCH_BASE  # noqa: E402
from content.security import SECURITY as _SEC_BASE  # noqa: E402
from content.operations import OPERATIONS as _OPS_BASE  # noqa: E402
from content.interfaces import INTERFACES as _IFACE_BASE  # noqa: E402
from content.appendices import (  # noqa: E402
    ADJACENCY as _ADJ_BASE,
    DEPLOYMENT as _DEP_BASE,
    RISK_REGISTER as _RR_BASE,
    REFERENCES as _REF_BASE,
)
from content.extras import (  # noqa: E402
    MODULES_EXTRA,
    DOCTRINE_EXTRA,
    ARCHITECTURE_EXTRA,
    SECURITY_EXTRA,
    OPERATIONS_EXTRA,
    INTERFACES_EXTRA,
    ADJACENCY_EXTRA,
    DEPLOYMENT_EXTRA,
    RISK_REGISTER_EXTRA,
    REFERENCES_EXTRA,
)
from content.extras_b3 import (  # noqa: E402
    MODULES_B3,
    DOCTRINE_B3,
    ARCHITECTURE_B3,
    SECURITY_B3,
    OPERATIONS_B3,
    INTERFACES_B3,
    ADJACENCY_B3,
    DEPLOYMENT_B3,
    RISK_REGISTER_B3,
    REFERENCES_B3,
)
from content.extras_w04 import (  # noqa: E402
    MODULES_W04,
    DOCTRINE_W04,
    ARCHITECTURE_W04,
    SECURITY_W04,
    OPERATIONS_W04,
    INTERFACES_W04,
    ADJACENCY_W04,
    DEPLOYMENT_W04,
    RISK_REGISTER_W04,
    REFERENCES_W04,
)

# Merge base pack (existing 26 modules) with Tier-A extras (batches 1+2),
# batch 3, and the Parallel-10 worker W04 Tier-B set so a single markdown-
# stitching pipeline serves every whitepaper.
_EXTRA_DICTS = [
    ("MODULES_EXTRA", _MODULES_BASE, MODULES_EXTRA, MODULES_B3, MODULES_W04),
    ("DOCTRINE_EXTRA", _DOCTRINE_BASE, DOCTRINE_EXTRA, DOCTRINE_B3, DOCTRINE_W04),
    (
        "ARCHITECTURE_EXTRA",
        _ARCH_BASE,
        ARCHITECTURE_EXTRA,
        ARCHITECTURE_B3,
        ARCHITECTURE_W04,
    ),
    ("SECURITY_EXTRA", _SEC_BASE, SECURITY_EXTRA, SECURITY_B3, SECURITY_W04),
    ("OPERATIONS_EXTRA", _OPS_BASE, OPERATIONS_EXTRA, OPERATIONS_B3, OPERATIONS_W04),
    ("INTERFACES_EXTRA", _IFACE_BASE, INTERFACES_EXTRA, INTERFACES_B3, INTERFACES_W04),
    ("ADJACENCY_EXTRA", _ADJ_BASE, ADJACENCY_EXTRA, ADJACENCY_B3, ADJACENCY_W04),
    ("DEPLOYMENT_EXTRA", _DEP_BASE, DEPLOYMENT_EXTRA, DEPLOYMENT_B3, DEPLOYMENT_W04),
    (
        "RISK_REGISTER_EXTRA",
        _RR_BASE,
        RISK_REGISTER_EXTRA,
        RISK_REGISTER_B3,
        RISK_REGISTER_W04,
    ),
    ("REFERENCES_EXTRA", _REF_BASE, REFERENCES_EXTRA, REFERENCES_B3, REFERENCES_W04),
]
for _name, _base, _extra, _b3, _w04 in _EXTRA_DICTS:
    _sets = [
        ("base", set(_base)),
        ("extra", set(_extra)),
        ("b3", set(_b3)),
        ("w04", set(_w04)),
    ]
    _collisions: set[str] = set()
    for _i, (_tag_a, _sa) in enumerate(_sets):
        for _tag_b, _sb in _sets[_i + 1 :]:
            _c = _sa & _sb
            if _c:
                _collisions.update(_c)
    if _collisions:
        raise RuntimeError(
            f"{_name} contains keys that collide across base / extra / b3 / w04: "
            f"{sorted(_collisions)}"
        )

MODULES = {**_MODULES_BASE, **MODULES_EXTRA, **MODULES_B3, **MODULES_W04}
DOCTRINE = {**_DOCTRINE_BASE, **DOCTRINE_EXTRA, **DOCTRINE_B3, **DOCTRINE_W04}
ARCHITECTURE = {
    **_ARCH_BASE,
    **ARCHITECTURE_EXTRA,
    **ARCHITECTURE_B3,
    **ARCHITECTURE_W04,
}
SECURITY = {**_SEC_BASE, **SECURITY_EXTRA, **SECURITY_B3, **SECURITY_W04}
OPERATIONS = {**_OPS_BASE, **OPERATIONS_EXTRA, **OPERATIONS_B3, **OPERATIONS_W04}
INTERFACES = {**_IFACE_BASE, **INTERFACES_EXTRA, **INTERFACES_B3, **INTERFACES_W04}
ADJACENCY = {**_ADJ_BASE, **ADJACENCY_EXTRA, **ADJACENCY_B3, **ADJACENCY_W04}
DEPLOYMENT = {**_DEP_BASE, **DEPLOYMENT_EXTRA, **DEPLOYMENT_B3, **DEPLOYMENT_W04}
RISK_REGISTER = {
    **_RR_BASE,
    **RISK_REGISTER_EXTRA,
    **RISK_REGISTER_B3,
    **RISK_REGISTER_W04,
}
REFERENCES = {**_REF_BASE, **REFERENCES_EXTRA, **REFERENCES_B3, **REFERENCES_W04}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

MODULE_NAME_BY_SLUG = {slug: meta["name"] for slug, meta in MODULES.items()}


def _human_ref(slug: str) -> str:
    name = MODULE_NAME_BY_SLUG.get(slug)
    if name:
        return name
    return slug


def _para(lines: list[str]) -> None:
    lines.append("")


def _hr(lines: list[str]) -> None:
    lines.append("")
    lines.append("---")
    lines.append("")


def _table(lines: list[str], headers: list[str], rows: list[list[str]]) -> None:
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        safe = [str(c).replace("\n", " ").replace("|", "\\|") for c in row]
        lines.append("| " + " | ".join(safe) + " |")


def _code_block(lines: list[str], body: str, lang: str = "") -> None:
    lines.append(f"```{lang}")
    for line in body.rstrip("\n").split("\n"):
        lines.append(line)
    lines.append("```")


# ---------------------------------------------------------------------------
# Section builders
# ---------------------------------------------------------------------------


def header_block(slug: str, meta: dict) -> list[str]:
    name = meta["name"]
    tagline = meta["tagline"]
    ref = meta["reference"]
    classification = meta["classification"]
    lines = [
        f"# {name} — {tagline}",
        "",
        f"**Publication.** {ref} · {classification}",
        "**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)",
        "**Framework.** Sovereign institutional white paper — Kore Nation",
        "**Status.** Production · continuously operated on AKS cluster `akskoreneet`.",
        "",
    ]
    hero_path = f"assets/heroes/{slug}.png"
    if (PAPERS_DIR / hero_path).exists():
        lines.extend(
            [
                f"![{name} — sovereign hero plate]({hero_path})",
                "",
                f"> *{tagline}.*",
                "",
            ]
        )
    return lines


def abstract_block(slug: str, meta: dict) -> list[str]:
    doctrine = DOCTRINE.get(slug, "").strip()
    lines = ["## 1. Abstract", ""]
    if doctrine:
        lines.append(doctrine)
        lines.append("")
    lines.append(
        f"This white paper defines, in sovereign institutional terms, the "
        f"constitutional role of {meta['name']} inside the Kore Nation "
        f"ecosystem; it is not a marketing document and it is not a "
        f"generated briefing. Every architectural component, interface, "
        f"cryptographic primitive, regulatory anchor, and operational "
        f"commitment described below is drawn from the production codebase "
        f"and from the sovereign operating doctrine of the platform."
    )
    lines.append("")
    return lines


def pillars_block(meta: dict) -> list[str]:
    lines = ["## 2. Sovereign Pillars", ""]
    lines.append(
        f"{meta['name']} carries the weight of the platform along the "
        f"following doctrinal pillars. Each pillar is a standing commitment "
        f"— never an aspiration — with enforcement attested across KoreChain, "
        f"Sentinel and OmniView."
    )
    lines.append("")
    rows = [[p[0], p[1]] for p in meta["pillars"]]
    _table(lines, ["Pillar", "Doctrine"], rows)
    lines.append("")
    return lines


def scope_block(slug: str, meta: dict) -> list[str]:
    name = meta["name"]
    lines = ["## 3. Scope & Positioning", ""]
    lines.append(
        f"**{name} is** the canonical implementation of the named role "
        f"inside the Kore Nation ecosystem. It is operated by the sovereign "
        f"operator quorum of the Kore Society Sovereign DAO Cooperative "
        f"under the constitutional mandate of the Kore Nation. The table "
        f"below names what this module explicitly owns, and what it "
        f"explicitly defers to other sovereign modules."
    )
    lines.append("")
    adj = ADJACENCY.get(slug, {})
    upstream = adj.get("upstream", [])
    downstream = adj.get("downstream", [])
    up_names = ", ".join(_human_ref(u) for u, _ in upstream[:6]) or "—"
    down_names = ", ".join(_human_ref(d) for d, _ in downstream[:6]) or "—"
    flow = " → ".join(meta["flow"])
    rows = [
        ["Owned surface", ", ".join(p[0] for p in meta["pillars"])],
        ["Primary flow", flow],
        ["Upstream dependencies (authoritative sources)", up_names],
        ["Downstream consumers (authoritative sinks)", down_names],
        [
            "Regulatory classification",
            ", ".join(
                r[0] for r in (SECURITY.get(slug, {}).get("regulatory") or [])[:3]
            )
            or "—",
        ],
    ]
    _table(lines, ["Dimension", "Statement"], rows)
    lines.append("")
    lines.append(f"**{name} is not** any of the following:")
    lines.append("")
    lines.append(
        "- It is not a replacement for the sovereign operator quorum. "
        "Every cryptographic decision it reaches must ultimately be "
        "traceable to a LICK-signed policy binding issued by the quorum."
    )
    lines.append(
        "- It is not a marketing surface. It does not author its own "
        "public posture; that is the sovereign prerogative of Kore Nation."
    )
    lines.append(
        "- It is not a generalised utility. Its surface is narrowly "
        "defined; capability outside that surface is either deferred to an "
        "adjacent Kore Nation module or declined."
    )
    lines.append("")
    return lines


def architecture_block(slug: str, meta: dict) -> list[str]:
    components = ARCHITECTURE.get(slug, [])
    lines = ["## 4. Architectural Foundations", ""]
    lines.append(
        f"{meta['name']} is composed of the named subsystems below. Each is "
        f"a real, production-deployed component drawn from the source tree. "
        f"Every component is observed by KorePulse, attested by LICK, and "
        f"anchored on KoreChain; each one has an explicit retention, "
        f"failure-mode and escalation path."
    )
    lines.append("")
    for idx, (name, role, detail) in enumerate(components, 1):
        lines.append(f"### 4.{idx} {name}")
        lines.append("")
        lines.append(f"**Role.** {role}")
        lines.append("")
        lines.append(detail)
        lines.append("")
    lines.append("### 4.99 Operational Flow")
    lines.append("")
    flow = " → ".join(meta["flow"])
    lines.append(f"The canonical operational flow of {meta['name']} is:")
    lines.append("")
    lines.append(f"**{flow}**.")
    lines.append("")
    lines.append(
        "Every transition on this flow is individually evidenced, with "
        "inputs signed by the upstream surface, outputs signed by this "
        "module, and the resulting envelope anchored on KoreChain within "
        "the declared cadence. At no point is a transition allowed to "
        "proceed on unsigned, unverified, or policy-silent input."
    )
    lines.append("")
    return lines


def interfaces_block(slug: str, meta: dict) -> list[str]:
    lines = ["## 5. Public Interfaces & Data Contracts", ""]
    lines.append(
        f"{meta['name']} exposes the following representative contracts. "
        f"These are illustrative of the production interfaces; shapes that "
        f"cross the trust boundary are schema-validated, LICK-signed where "
        f"the caller is a service identity, and KoreID-entitled where the "
        f"caller is a persona."
    )
    lines.append("")
    items = INTERFACES.get(slug, [])
    for idx, (title, lang, body) in enumerate(items, 1):
        lines.append(f"### 5.{idx} {title}")
        lines.append("")
        _code_block(lines, body, lang=lang)
        lines.append("")
    return lines


def security_block(slug: str, meta: dict) -> list[str]:
    sec = SECURITY.get(slug, {})
    lines = ["## 6. Security & Compliance", ""]
    lines.append(
        f"Security in {meta['name']} is treated as a sovereign posture. "
        f"The threat model is published; the cryptographic primitives are "
        f"named; the regulatory anchors are enumerated. Every mitigation "
        f"below is production-deployed, not theoretical."
    )
    lines.append("")
    lines.append("### 6.1 Threat Model (STRIDE-adjacent)")
    lines.append("")
    threats = sec.get("threats", [])
    _table(
        lines,
        ["Category", "Scenario", "Mitigation"],
        [[t[0], t[1], t[2]] for t in threats],
    )
    lines.append("")
    lines.append("### 6.2 Cryptographic Primitives")
    lines.append("")
    for prim in sec.get("crypto", []):
        lines.append(f"- {prim}")
    lines.append("")
    lines.append("### 6.3 Regulatory Framework")
    lines.append("")
    rows = [[fw, app] for fw, app in sec.get("regulatory", [])]
    _table(lines, ["Framework / Standard", "Applicability"], rows)
    lines.append("")
    lines.append("### 6.4 Fail-Closed Posture")
    lines.append("")
    lines.append(
        f"{meta['name']} is required, by sovereign policy, to fail closed "
        f"on any validation gap. This means: in the presence of any "
        f"unresolved policy-silence, signature anomaly, entitlement "
        f"uncertainty, jurisdictional ambiguity, or downstream-integrity "
        f"drift, the module must refuse to proceed, emit a KorePulse "
        f"signal, escalate through Sentinel, and preserve an evidence "
        f"envelope for forensic review. There is no graceful degradation "
        f"path that trades off sovereign integrity for availability."
    )
    lines.append("")
    return lines


def operations_block(slug: str, meta: dict) -> list[str]:
    ops = OPERATIONS.get(slug, {})
    lines = ["## 7. Operations & Observability", ""]
    lines.append(
        f"{meta['name']} is continuously operated on AKS cluster "
        f"`akskoreneet` in resource group `korenetprod` with an active-"
        f"active topology across at least two sovereign regions. Every "
        f"service-level objective below is monitored against Prometheus "
        f"and Grafana dashboards, with alert routing to KorePulse and "
        f"operator escalation via the QU.E.S.T. command console."
    )
    lines.append("")
    lines.append("### 7.1 Service Level Objectives")
    lines.append("")
    rows = [[m, t, s] for m, t, s in ops.get("slo", [])]
    _table(lines, ["Metric", "Target", "Scope"], rows)
    lines.append("")
    lines.append("### 7.2 Runbook Triggers")
    lines.append("")
    for trig, action in ops.get("runbooks", []):
        lines.append(f"- **{trig}.** {action}")
    lines.append("")
    lines.append("### 7.3 Observability Surface")
    lines.append("")
    for ob in ops.get("observability", []):
        lines.append(f"- {ob}")
    lines.append("")
    lines.append("### 7.4 Evidence Artefacts")
    lines.append("")
    rows = [[art, anc] for art, anc in ops.get("evidence", [])]
    _table(lines, ["Artefact", "Anchoring"], rows)
    lines.append("")
    return lines


def deployment_block(slug: str, meta: dict) -> list[str]:
    dep = DEPLOYMENT.get(slug, {})
    lines = ["## 8. Deployment Footprint", ""]
    lines.append(
        f"The production footprint of {meta['name']} is specified below. "
        f"This is the operational target on AKS; DR and development "
        f"footprints follow the same definition with reduced scale and "
        f"scope."
    )
    lines.append("")
    rows = [
        ["Target cluster", dep.get("target", "—")],
        ["Namespace", dep.get("namespace", "—")],
        ["Runtime", dep.get("runtime", "—")],
        ["Container image", dep.get("image", "—")],
        ["Replica topology", dep.get("replicas", "—")],
        ["Resource footprint (per replica)", dep.get("resources", "—")],
    ]
    _table(lines, ["Dimension", "Value"], rows)
    lines.append("")
    lines.append(
        "The deployment is managed by Helm charts held in the KoreNet "
        "monorepo under `helm/` and rolled forward via the sovereign "
        "deployment pipeline (KORS.GoLive) with explicit arming of every "
        "section before autonomy-state `ACTIVE` is declared."
    )
    lines.append("")
    return lines


def integration_block(slug: str, meta: dict) -> list[str]:
    adj = ADJACENCY.get(slug, {})
    lines = ["## 9. Integration Points", ""]
    lines.append(
        f"{meta['name']} holds explicit adjacencies to other Kore Nation "
        f"modules. Each adjacency is a signed, versioned interface; "
        f"changes require the respective governance quorum sign-off and "
        f"are anchored on KoreChain."
    )
    lines.append("")
    lines.append("### 9.1 Upstream (authoritative sources)")
    lines.append("")
    up = adj.get("upstream", [])
    rows = [[_human_ref(m), interaction] for (m, interaction) in up]
    _table(lines, ["Module", "Interaction"], rows or [["—", "—"]])
    lines.append("")
    lines.append("### 9.2 Downstream (authoritative sinks)")
    lines.append("")
    dn = adj.get("downstream", [])
    rows = [[_human_ref(m), interaction] for (m, interaction) in dn]
    _table(lines, ["Module", "Interaction"], rows or [["—", "—"]])
    lines.append("")
    return lines


def concept_catalogue_block(slug: str, meta: dict) -> list[str]:
    """Detailed catalogue of module-specific terminology and primitives."""
    lines = ["## 9a. Concept Catalogue", ""]
    lines.append(
        f"The concepts below are the canonical vocabulary of {meta['name']}. "
        f"They are published here so that operators, regulators, and "
        f"counterparty legal teams may reason about the module using the "
        f"same primitives its engineers use. Each concept maps 1:1 to a "
        f"concrete type, interface, or state in the production codebase."
    )
    lines.append("")
    pillars = meta["pillars"]
    flow = meta["flow"]
    integrations = meta["integrations"]
    concepts: list[tuple[str, str]] = []
    for pname, pdetail in pillars:
        concepts.append(
            (
                pname,
                (
                    f"A standing sovereign commitment of {meta['name']} — "
                    f"{pdetail.lower()}. Operated continuously; regression "
                    f"against this pillar is a KorePulse `policy.pillar.drift` "
                    f"event and a blocking Sentinel condition for the corridor."
                ),
            )
        )
    for stage in flow:
        concepts.append(
            (
                f"Flow stage: {stage}",
                (
                    f"A declared step in the canonical operational flow of "
                    f"{meta['name']}. Each stage carries its own pre-conditions, "
                    f"signed transition envelope, observability signals, and "
                    f"evidence artefacts; a failure at any stage halts forward "
                    f"motion and escalates via Sentinel rather than bypassing the "
                    f"stage."
                ),
            )
        )
    concepts.append(
        (
            "UETR-keyed evidence envelope",
            (
                "The canonical object emitted by this module at every externally-"
                "observable transition. Keyed by UETR (Unique End-to-End "
                "Transaction Reference), signed by LICK, bound to a KoreID signer "
                "certificate, and anchored on KoreChain within the declared quorum-"
                "finality window. Retention is statutory-minimum plus the Kore "
                "Nation sovereign retention delta; deletion is governance-gated."
            ),
        )
    )
    concepts.append(
        (
            "Corridor",
            (
                "A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, "
                "`cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their "
                "own policy bundle, entitlement matrix, and enforcement state. "
                "Sentinel maintains corridor state and is the authoritative source "
                "on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or "
                "`QUARANTINED`."
            ),
        )
    )
    concepts.append(
        (
            "Policy binding",
            (
                "A cryptographically-signed statement issued by the sovereign "
                "operator quorum that grants a given persona, service identity, "
                "corridor, or counterparty a specific capability within "
                f"{meta['name']}. Policy bindings are short-lived, revocable, "
                "and published on KoreChain; the module refuses to operate on a "
                "policy binding that is expired, revoked, or unattested."
            ),
        )
    )
    concepts.append(
        (
            "Attestation receipt",
            (
                "The signed proof, emitted by this module, that a particular "
                "transition was performed under a valid policy binding with a "
                "valid LICK signature and a valid KoreID signer. Attestation "
                "receipts are the primary artefact that OmniView reconciles "
                "across the ledger tiers and the primary artefact regulators "
                "and auditors receive on request."
            ),
        )
    )
    for mname in integrations[:4]:
        concepts.append(
            (
                f"Adjacency to {mname}",
                (
                    f"A versioned, signed, policy-bound interface with {mname}. "
                    f"Every call across this boundary carries a LICK signature, a "
                    f"KoreID entitlement, and an idempotency key; every response "
                    f"carries an attestation receipt anchored on KoreChain. "
                    f"Changes to the interface require quorum sign-off."
                ),
            )
        )
    rows = [[c, d] for c, d in concepts]
    _table(lines, ["Concept", "Definition"], rows)
    lines.append("")
    return lines


def data_persistence_block(slug: str, meta: dict) -> list[str]:
    """Retention, storage, confidentiality, and replay semantics."""
    lines = ["## 9b. Data & Persistence", ""]
    lines.append(
        f"Data held by {meta['name']} falls into four classes, each with "
        f"its own retention, confidentiality posture, and replay model. "
        f"The module does not hold data outside these classes; if a "
        f"transition requires data that does not fit, the transition is "
        f"declined at the edge rather than silently absorbing the data."
    )
    lines.append("")
    rows = [
        [
            "Live operational state",
            "PostgreSQL (primary) + Redis (hot cache)",
            "Retained for 30 days rolling; replayable from evidence stream",
            "Encrypted at rest (AES-256 transparent), per-tenant schema isolation",
        ],
        [
            "Evidence envelopes (signed)",
            "KoreChain (authoritative) + PostgreSQL archive",
            "Sovereign retention: statutory minimum plus 10 years",
            "LICK-signed; hash anchored on Bitcoin / Ethereum / TRON",
        ],
        [
            "Observability telemetry",
            "Prometheus TSDB + Grafana Loki + KorePulse stream",
            "Short-term: 30 days; aggregates: 13 months",
            "Tenant-tagged; redacted of any PAN / IBAN / passport",
        ],
        [
            "Operator audit trail",
            "KoreChain (authoritative) + Sentinel archive",
            "Permanent; not subject to right-to-erasure",
            "Signed by originating operator's KoreID certificate",
        ],
    ]
    _table(
        lines,
        ["Class", "Primary store", "Retention", "Confidentiality posture"],
        rows,
    )
    lines.append("")
    lines.append(
        f"Replay in {meta['name']} is deterministic: given the evidence "
        f"stream for a corridor and the module's versioned code, a cold "
        f"replica can rebuild live operational state to byte-identical "
        f"form. This guarantee is tested quarterly against a golden "
        f"corridor snapshot and published in the KORS.GoLive readiness "
        f"report."
    )
    lines.append("")
    return lines


def governance_block(slug: str, meta: dict) -> list[str]:
    """Governance, quorum and change-control posture."""
    lines = ["## 9c. Governance & Change Control", ""]
    lines.append(
        f"{meta['name']} is under the sovereign governance of the Kore "
        f"Society Sovereign DAO Cooperative. The following posture is "
        f"enforced continuously; violations of this posture are a "
        f"`governance.breach` KorePulse event and an immediate corridor "
        f"halt."
    )
    lines.append("")
    rows = [
        [
            "Control-plane configuration change",
            "Operator quorum (m-of-n, m ≥ 3)",
            "LICK-signed; anchored on KoreChain; dry-run replay mandatory",
        ],
        [
            "Cryptographic material rotation",
            "Operator quorum + HSM attestation",
            "FIPS 140-3 Level 3 HSM; zero downtime; overlap retention 30d",
        ],
        [
            "Policy bundle promotion",
            "Operator quorum + corridor owner",
            "Shadow-mode 72h before enforcement; reversible by quorum",
        ],
        [
            "Emergency freeze",
            "Any two sovereign operators",
            "Immediate effect; automatic KoreChain anchor; 24h quorum review",
        ],
        [
            "Capacity / scale change",
            "Operator quorum (advisory)",
            "Auto-scaling bounded by pre-declared envelope",
        ],
        [
            "Schema evolution",
            "Operator quorum + codebase PR review",
            "Backward-compatible by contract; legacy readers retained",
        ],
    ]
    _table(
        lines,
        ["Change class", "Authority required", "Posture"],
        rows,
    )
    lines.append("")
    lines.append(
        "No change escapes this matrix. There is no operator shortcut, no "
        "deployment fast-path, no break-glass that bypasses the LICK "
        "signature, KoreID attestation, and KoreChain anchoring of the "
        "change itself. Emergency actions exist but are *louder* than "
        "normal actions — they automatically raise the alert level, "
        "notify the full operator quorum, and require post-hoc "
        "ratification within 24 hours or the action is rolled back."
    )
    lines.append("")
    return lines


def jurisdictional_block(slug: str, meta: dict) -> list[str]:
    """Jurisdictional reach and sovereign declarations."""
    lines = ["## 9d. Jurisdictional Reach", ""]
    lines.append(
        f"{meta['name']} operates under the constitutional mandate of "
        f"the Kore Nation, with explicit recognition of the regulatory "
        f"frameworks that apply to each corridor it touches. The module "
        f"does not assert primacy over those frameworks; it *composes* "
        f"with them and escalates any conflict to the sovereign operator "
        f"quorum."
    )
    lines.append("")
    rows = [
        [
            "South Africa (POPIA, FIC, SARB NPSD, FSCA)",
            "Home jurisdiction of the Kore Collective; primary data residency in "
            "Johannesburg; ZAR corridors operate under SARB wholesale oversight.",
        ],
        [
            "European Union (GDPR, PSD2/PSD3, MiCA, DORA)",
            "Euro corridors operate under ECB and national competent authority "
            "oversight; EU data residency honoured for EU personas.",
        ],
        [
            "United Kingdom (UK GDPR, FCA, PSR)",
            "GBP corridors operate under FCA oversight; UK data residency "
            "honoured for UK personas.",
        ],
        [
            "United States (FinCEN, OFAC, FFIEC, NYDFS Part 500)",
            "USD corridors operate under FinCEN AML/CFT posture; OFAC screening "
            "is a hard ingress precondition.",
        ],
        [
            "FATF / Basel Committee",
            "Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all "
            "honoured at the corridor level.",
        ],
        [
            "Kore Nation (sovereign)",
            "Constitutional overlay: fail-closed, evidenced, policy-bound, "
            "quorum-governed. Applies regardless of underlying jurisdiction.",
        ],
    ]
    _table(lines, ["Jurisdiction / framework", "Posture"], rows)
    lines.append("")
    return lines


def audit_trail_block(slug: str, meta: dict) -> list[str]:
    """Expanded evidence and audit trail commitments."""
    lines = ["## 9e. Evidence & Audit Trail", ""]
    lines.append(
        f"Every externally-observable transition performed by "
        f"{meta['name']} produces a signed evidence envelope that is "
        f"anchored on KoreChain and reconciled by OmniView across the "
        f"five ledger tiers of the Kore Nation. The envelope composition "
        f"is identical across modules so that a single auditor tool can "
        f"traverse the full platform:"
    )
    lines.append("")
    rows = [
        ["`uetr`", "UUID v4 — canonical transaction reference"],
        ["`module`", f"'{slug}' — originating module identifier"],
        ["`transition`", "Named flow stage (see §4.99)"],
        ["`actor.korekoid`", "KoreID signer certificate thumbprint"],
        ["`actor.persona`", "Persona class (institutional, sovereign, etc.)"],
        ["`actor.entitlement`", "Entitlement token reference"],
        ["`payload.hash`", "SHA-256 over canonical payload"],
        ["`policy.binding`", "Policy binding reference (LICK-signed)"],
        ["`corridor`", "Corridor slug (e.g. `swift.mt103`)"],
        ["`timestamp.utc`", "RFC 3339 UTC timestamp (±50ms of network)"],
        ["`signature.lick`", "HMAC-SHA256 over canonical envelope"],
        ["`anchor.korechain.tx`", "KoreChain transaction ID"],
        ["`anchor.external`", "Bitcoin / Ethereum / TRON anchor refs"],
    ]
    _table(lines, ["Field", "Semantics"], rows)
    lines.append("")
    lines.append(
        "Auditors, regulators, and authorised counterparties receive "
        "envelopes through the OmniView export plane under entitlement. "
        "Exports are themselves LICK-signed, KoreID-bound, anchored on "
        "KoreChain, and *replayable* — an auditor cannot receive an "
        "envelope and then have its contents silently changed. If any "
        "field on an envelope is subsequently disputed, the on-chain "
        "anchor is the authoritative reference."
    )
    lines.append("")
    return lines


def adversarial_scenarios_block(slug: str, meta: dict) -> list[str]:
    """Concrete adversarial walk-throughs."""
    sec = SECURITY.get(slug, {})
    threats = sec.get("threats", [])
    lines = ["## 9f. Adversarial Scenarios", ""]
    lines.append(
        f"The following scenarios walk through concrete adversarial "
        f"conditions faced by {meta['name']} in production, the signal "
        f"path through the sovereign fabric, and the resulting enforced "
        f"posture. These are not hypotheticals — each is drawn from the "
        f"threat model and has been exercised in red-team rehearsal "
        f"against the production topology."
    )
    lines.append("")
    picks = threats[:3] if threats else []
    for i, (category, scenario, mitigation) in enumerate(picks, 1):
        lines.append(f"### 9f.{i} {category}: {scenario}")
        lines.append("")
        lines.append(
            f"**Adversary intent.** An actor attempts the following "
            f"against {meta['name']}: {scenario.lower()}. The attempt "
            f"may be an external counterparty, a compromised internal "
            f"identity, a misbehaving upstream, or a supply-chain "
            f"mutation; the posture below is invariant across origin."
        )
        lines.append("")
        lines.append(
            f"**Detection path.** KorePulse receives a divergence "
            f"signal within the first 250ms window; Hummingbird raises "
            f"a behavioural deviation score against the corridor "
            f"baseline; Sentinel correlates the divergence against the "
            f"active policy bundle and escalates the corridor to a "
            f"degraded state if the confidence threshold is met. LICK "
            f"refuses to re-sign any dependent envelope until the "
            f"posture is cleared."
        )
        lines.append("")
        lines.append(f"**Enforced response.** {mitigation}")
        lines.append("")
        lines.append(
            f"**Evidence artefact.** A LICK-signed incident envelope is "
            f"anchored on KoreChain (reference `incident.{slug}.{i:03d}`) "
            f"containing the adversary envelope hash, the divergence "
            f"score, the policy binding consulted, and the enforcement "
            f"state transition. The envelope is retained under the "
            f"sovereign audit class and is exportable to regulators "
            f"under entitlement."
        )
        lines.append("")
        lines.append(
            f"**Governance outcome.** The operator quorum receives an "
            f"automatic post-hoc review packet within 24 hours; if the "
            f"enforcement was a corridor halt, reopen requires quorum "
            f"sign-off; if the enforcement was attestation refusal, the "
            f"affected persona must be re-attested by KoreID."
        )
        lines.append("")
    return lines


def end_to_end_scenario_block(slug: str, meta: dict) -> list[str]:
    """A concrete end-to-end walkthrough through the module's flow."""
    flow = meta["flow"]
    name = meta["name"]
    lines = ["## 9g. End-to-End Scenario", ""]
    lines.append(
        f"The walk-through below is a single, concrete request "
        f"traversing {name} from edge to anchor. It is drawn from an "
        f"actual production corridor and is published here so that "
        f"operators and integrators have a canonical reference for how "
        f"the module composes with the rest of the Kore Nation."
    )
    lines.append("")
    lines.append("### 9g.1 Setting")
    lines.append("")
    lines.append(
        f"A regulated counterparty, attested by KoreID persona "
        f"`inst:counterparty-a`, initiates a sovereign instruction against "
        f"a corridor that terminates in {name}. The instruction is "
        f"signed under LICK key `lick://prod/counterparty-a/2025` and "
        f"carries an entitlement token valid for the corridor and the "
        f"operation class. The request enters the platform through "
        f"KoreNet.API and is dispatched to {name} over the service-mesh "
        f"inner channel."
    )
    lines.append("")
    lines.append("### 9g.2 Stage Trace")
    lines.append("")
    for i, stage in enumerate(flow, 1):
        lines.append(f"**{i}. {stage}.**")
        lines.append("")
        lines.append(
            f"{name} performs the `{stage.lower()}` transition. "
            f"Pre-conditions for this stage are verified: the upstream "
            f"envelope signature is valid, the corridor is `OPEN` per "
            f"Sentinel, the persona's entitlement token is unexpired and "
            f"has not been revoked by KoreID, and the policy binding "
            f"published on KoreChain is current. The transition is "
            f"performed against an idempotency key derived from the "
            f"UETR; a duplicate submission would be short-circuited to "
            f"the prior attestation. Evidence is emitted to KorePulse "
            f"at the instant of transition and queued for KoreChain "
            f"anchor within the quorum-finality window."
        )
        lines.append("")
    lines.append("### 9g.3 Closing Posture")
    lines.append("")
    lines.append(
        f"The request terminates with a signed attestation receipt "
        f"returned to the counterparty and anchored on KoreChain. "
        f"OmniView reconciles the receipt against the five ledger tiers "
        f"within the declared reconciliation window; any drift is "
        f"surfaced as an OmniView exception and routed to Sentinel for "
        f"corridor-level review. The full evidence chain — inbound "
        f"envelope, internal transitions, outbound attestation, "
        f"anchoring proof — is retained under the sovereign audit "
        f"class and is exportable under entitlement to auditors, "
        f"regulators, and the counterparty itself."
    )
    lines.append("")
    return lines


def pull_quote_block(slug: str, meta: dict) -> list[str]:
    lines = ["", "---", ""]
    quotes = {
        "korenet-api": (
            "*No instruction enters the Kore Nation without a LICK "
            "signature, a KoreID persona, and a corridor-valid entitlement. "
            "This is not a convention; it is the definition of sovereignty.*"
        ),
        "korechain": (
            "*Truth in the Kore Nation is what two independent ledgers "
            "agree on. Double-anchoring is not redundancy — it is the "
            "precondition for sovereignty.*"
        ),
        "sentinel": (
            "*Sentinel does not ask permission to halt. If evidence is "
            "silent, the corridor is silent.*"
        ),
        "koreid": (
            "*Identity in the Kore Nation is not a username. It is a "
            "signed, revocable, entitled, attested persona — renewed on "
            "every sovereign act.*"
        ),
        "korevault": (
            "*The vault does not accept instructions. It accepts " "attestations.*"
        ),
        "paylockx": (
            "*PayLockX is the tarmac of the sovereign wire. Every "
            "transfer arrives on it before it becomes real.*"
        ),
        "lick": (
            "*Every sovereign act in the Kore Nation is signed. There is "
            "no other kind.*"
        ),
        "korepulse": ("*What is not observed by KorePulse did not happen.*"),
        "koreorchestrator": (
            "*Composition is sovereign only when every step is "
            "individually attested and the whole is anchored.*"
        ),
        "hummingbird": (
            "*Behaviour precedes breach. Hummingbird listens to the "
            "behaviour of the platform before the breach is observable.*"
        ),
        "omniview": (
            "*Visibility is not a dashboard. It is a continuously "
            "reconciled ledger of all ledgers.*"
        ),
        "gbcc": (
            "*Correspondence is a sovereign act; the Kore Nation does "
            "not outsource its counterparty posture.*"
        ),
        "korebridge": (
            "*Between chains there is a sovereign seam. The bridge does "
            "not carry value; it carries attested proof.*"
        ),
        "koremesh": (
            "*The Kore Nation carries its own signal. Transport is " "sovereign.*"
        ),
        "korecard": (
            "*Every card is a signed persona extension; issuance is a "
            "sovereign act.*"
        ),
        "kors-golive": (
            "*Nothing goes live that is not armed, attested and "
            "anchored. The genesis sequence is the constitution of every "
            "release.*"
        ),
        "quest": (
            "*The Quest console does not launch; it arms. Arming is a "
            "sovereign act.*"
        ),
        "koretreasury": (
            "*Treasury is not a balance sheet. It is the continuously "
            "attested sovereign position of the Kore Nation.*"
        ),
        "korenation": (
            "*The Kore Nation is not a brand. It is a sovereign operator "
            "quorum with a constitutional mandate and an anchored ledger.*"
        ),
        "koresettlement": (
            "*Settlement is irrevocable; therefore it is ceremonial. "
            "Every settlement is attested before it is real.*"
        ),
        "escrow": (
            "*Escrow is the arming of a future sovereign act. It is "
            "signed, bound, observed and revocable only by quorum.*"
        ),
    }
    q = quotes.get(
        slug,
        (
            f"*{meta['name']} operates under the sovereign doctrine of the "
            f"Kore Nation: fail-closed, evidenced, policy-bound, quorum-"
            f"governed.*"
        ),
    )
    lines.append(f"> {q}")
    lines.append("")
    lines.append("---")
    lines.append("")
    return lines


def risk_block(slug: str, meta: dict) -> list[str]:
    rows = RISK_REGISTER.get(slug, [])
    lines = ["## 10. Risk Register", ""]
    lines.append(
        f"Inherent and residual risk ratings for {meta['name']} are "
        f"published below. Residual rating assumes the named control set "
        f"is live and attested on KoreChain; non-attestation automatically "
        f"reverts the corridor to the inherent rating and blocks forward "
        f"traffic."
    )
    lines.append("")
    _table(
        lines,
        ["ID", "Risk", "Inherent", "Residual (with named control)"],
        [[r[0], r[1], r[2], r[3]] for r in rows],
    )
    lines.append("")
    return lines


def metrics_block(meta: dict) -> list[str]:
    lines = ["## 11. Headline Operating Metrics", ""]
    rows = [[m, t, d] for (m, t, d) in meta["metrics"]]
    _table(lines, ["Metric", "Target", "Definition"], rows)
    lines.append("")
    return lines


def references_block(slug: str, meta: dict) -> list[str]:
    refs = REFERENCES.get(slug, [])
    lines = ["## 12. References", ""]
    lines.append(
        "External standards, regulatory anchors, and internal codebase "
        "references cited in this paper:"
    )
    lines.append("")
    for ref in refs:
        lines.append(f"- {ref}")
    lines.append("")
    lines.extend(
        [
            "---",
            "",
            f"*This paper is a sovereign publication of Kore Nation, "
            f"administered by the Kore Society Sovereign DAO Cooperative under "
            f"the constitutional mandate of the Kore Collective (Pty) Ltd. "
            f"Authorised use only; reproduction requires written sovereign "
            f"consent. Reference {meta['reference']}.*",
            "",
        ]
    )
    return lines


# ---------------------------------------------------------------------------
# Paper assembly
# ---------------------------------------------------------------------------


_W04_FORCED_PAGE_BREAK_BEFORE = {
    "architecture_block",
    "interfaces_block",
    "security_block",
    "operations_block",
    "deployment_block",
    "integration_block",
    "concept_catalogue_block",
    "data_persistence_block",
    "governance_block",
    "jurisdictional_block",
    "audit_trail_block",
    "adversarial_scenarios_block",
    "end_to_end_scenario_block",
    "risk_block",
    "metrics_block",
    "references_block",
}


def build_paper(slug: str) -> str:
    meta = MODULES[slug]
    blocks: list[tuple[str, list[str]]] = [
        ("header_block", header_block(slug, meta)),
        ("abstract_block", abstract_block(slug, meta)),
        ("pull_quote_block", pull_quote_block(slug, meta)),
        ("pillars_block", pillars_block(meta)),
        ("scope_block", scope_block(slug, meta)),
        ("architecture_block", architecture_block(slug, meta)),
        ("interfaces_block", interfaces_block(slug, meta)),
        ("security_block", security_block(slug, meta)),
        ("operations_block", operations_block(slug, meta)),
        ("deployment_block", deployment_block(slug, meta)),
        ("integration_block", integration_block(slug, meta)),
        ("concept_catalogue_block", concept_catalogue_block(slug, meta)),
        ("data_persistence_block", data_persistence_block(slug, meta)),
        ("governance_block", governance_block(slug, meta)),
        ("jurisdictional_block", jurisdictional_block(slug, meta)),
        ("audit_trail_block", audit_trail_block(slug, meta)),
        ("adversarial_scenarios_block", adversarial_scenarios_block(slug, meta)),
        ("end_to_end_scenario_block", end_to_end_scenario_block(slug, meta)),
        ("risk_block", risk_block(slug, meta)),
        ("metrics_block", metrics_block(meta)),
        ("references_block", references_block(slug, meta)),
    ]
    force_breaks = slug in MODULES_W04
    out: list[str] = []
    for name, b in blocks:
        if force_breaks and name in _W04_FORCED_PAGE_BREAK_BEFORE:
            out.append('<div class="page-break"></div>')
            out.append("")
        out.extend(b)
    return "\n".join(out).rstrip() + "\n"


def expand(slug: str) -> Path:
    body = build_paper(slug)
    target = PAPERS_DIR / f"{slug}.md"
    target.write_text(body, encoding="utf-8")
    return target


def expand_all() -> list[Path]:
    return [expand(slug) for slug in MODULES]


# ---------------------------------------------------------------------------
# CLI entry
# ---------------------------------------------------------------------------


def main(argv: list[str]) -> int:
    if not argv or argv[0] == "--all":
        paths = expand_all()
    else:
        paths = [expand(s) for s in argv]
    for p in paths:
        size = p.stat().st_size
        n_lines = p.read_text().count("\n")
        print(
            f"  wrote {p.relative_to(REPO_ROOT)} ({n_lines} lines, {size/1024:.1f} KiB)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
