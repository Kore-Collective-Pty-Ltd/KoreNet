# KoreNet Module Whitepapers — Parallel 10 Authoring Brief

**Target branch**: `devin/1776799488-whitepaper-placeholder-sweep` (DO NOT push directly; push to your own `devin/parallel10-wXX-<slug>` sub-branch off this parent, then open a PR into the parent branch).

**Quality floor**: PR #4486 Tier A batch 1. Concrete yardsticks to meet or exceed:

- Each whitepaper ≥ 500 markdown lines when rendered via `expand.py`
- Each PDF ≥ 22 pp A4 when built via `build_pdfs.py`
- **Zero** placeholder tokens: no `<sha>`, no `…` (ellipsis), no `...` at the end of a line, no `TBD`, no `TODO`, no `FIXME`, no `PLACEHOLDER`, no `lorem` / `Lorem`
- All hashes, UETRs, IDs must be fully enumerated (realistic values)

## Canonical facts — LOCKED

| Concept | Canonical form |
|---|---|
| APO states | `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` (exact order, no other states) |
| Sentinel enums | `TransactionState` (0..12) + `SentinelState` tier escalation. **Never** invent `LEGAL_HOLD`. |
| LICK signing | HMAC-SHA256 |
| UETR | 36-char alphanumeric, **no hyphens**, RFC 9562 UUIDv4 derivative, immutable |
| KoreChain anchoring | triple: KoreChain + BTC + ETH |
| Company | Kore Collective (Pty) Ltd, Reg. 2020/118214/07 |
| Image tags | `v1.0.0-g{12-char-hex}` where hex = SHA256(slug)[:12] — NO `<sha>` placeholders |

## Authoring pattern — 7 content dicts per slug (Tier A bespoke)

Create `docs/whitepapers/build/content/extras_wXX.py` with these ten dicts populated for all of your assigned slugs (where XX = 01..10):

```python
MODULES_WXX: dict[str, dict] = {
    "yourslug": {
        "name": "YourSlug",
        "tagline": "...",
        "classification": "Core Platform · <category>",
        "reference": "KN-WP-<NNN>",      # unique, see REFERENCE ALLOCATION below
        "pillars": [(title, detail), ...],  # 5-7 pillars
        "flow": [...5-7 stages...],
        "integrations": [...other slugs...],
        "metrics": [(metric, target, note), ...],  # 3-5 metrics
    },
}
ORDER_WXX: list[str] = [...your slugs in order...]
DOCTRINE_WXX: dict[str, str] = {...}             # 3-4 paragraphs of mandate prose per slug
ARCHITECTURE_WXX: dict[str, list[tuple]] = {...} # 9-10 (component, role, detail) tuples per slug
SECURITY_WXX: dict[str, dict] = {...}            # STRIDE + crypto + regulatory per slug
OPERATIONS_WXX: dict[str, dict] = {...}          # SLO + runbooks + observability + evidence per slug
INTERFACES_WXX: dict[str, list[tuple]] = {...}   # 3 (title, lang, code) per slug
ADJACENCY_WXX: dict[str, dict] = {...}           # upstream + downstream per slug
DEPLOYMENT_WXX: dict[str, dict] = {...}          # target + namespace + runtime + image + replicas + resources per slug
RISK_REGISTER_WXX: dict[str, list[tuple]] = {...} # 5 (risk_id, desc, rating, control) per slug
REFERENCES_WXX: dict[str, list[tuple]] = {...}   # regulatory + internal per slug
```

Use the existing `docs/whitepapers/build/content/extras_b3.py` as your depth/structure gold standard. Use the `docs/whitepapers/build/content/extras.py` as a broader reference for batch 1+2 style.

## Tier B generator shortcut

If your worker is Tier B (slugs listed under "GENERATOR" in the partition), you MAY use a lighter generator pattern: bespoke `MODULES_WXX` + `DOCTRINE_WXX` entries (mandatory, not generator-derived), but `ARCHITECTURE_WXX` / `SECURITY_WXX` / `OPERATIONS_WXX` / `INTERFACES_WXX` / `ADJACENCY_WXX` / `DEPLOYMENT_WXX` / `RISK_REGISTER_WXX` / `REFERENCES_WXX` entries may reuse a generator that weaves slug-specific seeds into standard sovereign scaffolding. The MODULES + DOCTRINE dicts **must** be hand-authored with slug-specific pillars / flow / doctrine prose.

## Pipeline changes

1. Register your extras module in both `docs/whitepapers/build/expand.py` and `docs/whitepapers/build/build_pdfs.py` following the exact pattern used for `extras_b3`. Three-way collision guards across `_BASE` / `EXTRAS` / `EXTRAS_B3` / `WXX`.
2. Render markdown: `python3 docs/whitepapers/build/expand.py <your slugs>`
3. Build PDFs: `python3 docs/whitepapers/build/build_pdfs.py <your slugs>`
4. Verify markdown: `rg -n '…|<sha>|TBD|TODO|FIXME|PLACEHOLDER|lorem|Lorem' docs/whitepapers/<slug>.md` → **must return zero lines**
5. Verify PDF: `pdftotext docs/whitepapers/pdf/<slug>.pdf - | rg -c '…|<sha>|TBD|TODO|FIXME|PLACEHOLDER|lorem|Lorem'` → **must return 0**

## Reference allocation (KN-WP numbers)

Already used: KN-WP-001..049.

Your worker is assigned a block in the partition.

## Commit discipline

- Branch name: `devin/parallel10-wXX-modules` (XX = 01..10)
- Commit message: `docs(whitepapers): parallel-10 wXX — <N> <tier> module whitepapers (KN-WP-<range>)`
- DO NOT modify the base 26, Tier A batches 1-3, or other workers' extras files
- DO NOT modify the `.gitignore`, course files, or anything outside `docs/whitepapers/`
- Open a PR from your sub-branch into `devin/1776799488-whitepaper-placeholder-sweep` titled `parallel-10 wXX`

## Hard failure modes (instant rejection)

- Any placeholder token (`<sha>`, `…`, `...` at line end, `TBD`, `TODO`, `FIXME`, `PLACEHOLDER`) in any authored file
- Any UETR containing hyphens
- Any APO state other than VISIBLE/DEPENDABLE/AVAILABLE/SPENDABLE
- Any `LEGAL_HOLD` state
- Collision with any existing dict key (base, extras, extras_b3, or other worker's extras)
- PDF under 22pp or markdown under 500 lines
