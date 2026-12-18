# Module Whitepaper Authoring Brief

## Goal

Author a sovereign-institutional-regulatory-grade module whitepaper at the
exact quality floor of `koreledger.pdf` / `korereconcile.pdf` / `railsync.pdf`
(shipped in PR #4486) for each slug assigned to your worker in
`docs/whitepapers/build/content/workers_partition.md`.

Output per slug:

1. **Python content** in `docs/whitepapers/build/content/workers/w<NN>.py`
   (see *File contract* below).
2. **Rendered markdown** at `docs/whitepapers/<slug>.md` — produced by the
   existing pipeline (`python3 docs/whitepapers/build/expand.py <slug>`).
3. **Rendered PDF** at `docs/whitepapers/pdf/<slug>.pdf` — produced by the
   existing pipeline (`python3 docs/whitepapers/build/build_pdfs.py <slug>`).

**Do not edit** `build_pdfs.py`, `template.py`, `modules.py`, the base
`content/*.py` dicts, the courses pipeline, or any other module's worker
file. You own `workers/w<NN>.py` and nothing else.

---

## Reading list before you write a line

1. `docs/whitepapers/koreledger.md` — reference text for batch 1 standard.
2. `docs/whitepapers/railsync.md` — APO pipeline canonical narrative.
3. `docs/whitepapers/build/content/extras.py` — bespoke content dict schema.
   You are mirroring this schema per-slug.
4. Production source for each slug (e.g. `KoreDex.Module/Services/*.cs`,
   `src/modules/KoreNet.SAPaymentVisibility.SA/...`).
5. `docs/whitepapers/build/AUTHORING_BRIEF.md` — doctrine invariants (APO,
   Sentinel enums, LICK, UETR, double-anchoring).

---

## Canonical facts (verbatim, do not paraphrase)

- **APO Pipeline**: `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` (only).
- **Sentinel**: dual enum — `TransactionState` (0..12) and `SentinelState`
  (tier escalation). Never invent a `LEGAL_HOLD` state.
- **LICK signing**: HMAC-SHA256.
- **UETR**: UUIDv4, deterministic per payment, indexes Ledger + Chain.
- **KoreChain + BTC + ETH triple anchoring** — every audit leaf anchored
  within finality window.
- **Kore Collective (Pty) Ltd** — Reg. `2020/118214/07`.
- **KORS.GoLive**: 19-section autonomous activation pipeline.
- **Bond of Honour** — governing sovereign covenant.

---

## File contract — `workers/w<NN>.py`

Required module-level exports (each a dict keyed by slug, plus `ORDER`):

```python
from __future__ import annotations

MODULES_W01: dict[str, dict] = {
    "<slug>": {
        "name": "<DisplayName>",
        "tagline": "<one-line statement of sovereign purpose>",
        "classification": "<Tier · Category>",
        "reference": "KN-WP-0<NN>",
        "pillars": [("Pillar Name", "Doctrine clause"), ... ≥6 entries],
        "flow": ["Verb", "Verb", ... 5-7 entries],
        "integrations": ["korenet-api", "korevault", ...],
        "metrics": [("Metric", "Target", "Measurement site"), ... ≥3],
    },
    ...
}

DOCTRINE_W01: dict[str, dict] = { "<slug>": { "abstract": "...", "sovereign_pillars": [...], ... }, ... }
ARCHITECTURE_W01: dict[str, dict] = { ... }
SECURITY_W01: dict[str, dict] = { ... }
OPERATIONS_W01: dict[str, dict] = { ... }
INTERFACES_W01: dict[str, dict] = { ... }
ADJACENCY_W01: dict[str, dict] = { ... }
DEPLOYMENT_W01: dict[str, dict] = { ... }
RISK_REGISTER_W01: dict[str, list] = { ... }
REFERENCES_W01: dict[str, list] = { ... }

ORDER_W01: list[str] = ["slug-1", "slug-2", "slug-3", "slug-4"]
```

Mirror the shape of the equivalent dicts in `extras.py` exactly — the
pipeline will break otherwise. If a field is optional in `extras.py`
(e.g. `deployment`) and absent, you can omit it; every required field
present in `extras.py` must also be present here.

---

## Depth floor per slug

Match the authored Python lines per slug of `koreledger` in `extras.py`
(~350 lines across doctrine + architecture + security + operations +
interfaces + appendices). Rendered markdown should land ≥500 lines, PDF
≥20 pages. Anchor every major claim to a real KoreNet subsystem,
enum/class/endpoint, or regulatory source. No placeholders, no Lorem,
no "representative" weasel-words.

---

## Commit & push

- Branch: `devin/modules-w<NN>` (branched off `main`).
- One commit per slug or one atomic commit for all four — your choice.
- Commit message per slug: `docs(whitepapers): author <slug> (W<NN>)`.
- Push the branch; **do not open a PR** — the parent session will
  collect and merge all 20 branches into one integration PR.
- After push, post a single session message listing the 4 slugs you
  authored and the `.pdf` paths.
