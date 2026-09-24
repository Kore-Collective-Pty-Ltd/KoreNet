# Portal Search / Navigation / Benjii Alignment — Evidence (Track 3: find_it)

> **Owner reference:** Bryan Maiden
> **Prepared by:** Copilot (`track_it` — no operational authority)
> **Date:** 2026-07-23
> **Status:** EVIDENCE / RECOMMENDATION ONLY. No portal, component, or config changed.
> Continues the Unified Operational Control directive (`searchbar_alignment`,
> `crm_control_panel_review`, `benjii_data_sync`, `navigation_consistency`).

## Purpose

Read-only alignment pass across the domain portals (KCM1 / NCD / Trading / Compliance /
CRM control panel) for the search bar → Benjii knowledge flow, navigation consistency, and
Benjii naming/data-sync. Every finding is backed by a file+line reference. Nothing is fixed here.

## Portals discovered (search-bar surface)

| Portal / surface | Path | Search mechanism | Backend? |
|---|---|---|---|
| onekore (unified) | `CardManagementPortal.Module/wwwroot/onekore.html` | `#globalSearch` → `KoreCore.bffFetch('/onekore/search?q=&filter=')` | YES — unified BFF "across all KoreNet services" |
| Card dashboard | `CardManagementPortal.Module/wwwroot/dashboard.html` | `bic-search-input` (BIC/UETR only) | partial (BIC DB / UETR track) |
| CRM control panel | `services/crm-portal/templates/index.html` | `dashSearch()` (client nav) + ~25 bespoke `filterTable(...)` inputs + per-desk `/api/...?q=` | mixed (local filter + CRM API), NO unified search |
| AdminPortal | `AdminPortal/src/components/Navigation.tsx` (`nav-search-input`, Ctrl+K) + per-page `search-input` | client-side filters only | NO backend search |
| frontend | `frontend/src/components/*` (Ncd, ProofOfReserves, TransactionHistory, …) | per-component local `search-input` | NO |
| gadget-portal | `services/gadget-portal/src/App.tsx` | `<GlobalSearch/>` React component | shared component (cleanest pattern) |

## Findings

### Search-bar alignment
| # | Finding | Evidence | Confidence |
|---|---|---|---|
| SB1 | **No shared search contract** — 4 incompatible patterns (unified BFF, CRM local+API, AdminPortal/frontend local-only, gadget-portal shared component) | table above | High |
| SB2 | **Only onekore reaches a "search across all services" endpoint** (`/onekore/search`). The Search Bar → Benjii knowledge flow is NOT wired in CRM, AdminPortal, or frontend — they filter local tables only | `onekore.html:186` vs `crm-portal/index.html:807` (`dashSearch` local) + `filterTable` calls | High |
| SB3 | **CSS/class-name drift** for the same control: `nav-search-input`, `search-input`, `bic-search-input`, `globalSearch` | grep across portals | High |
| SB4 | gadget-portal's `<GlobalSearch/>` is the only reusable component — a candidate canonical pattern to standardize on | `services/gadget-portal/src/App.tsx:66,203` | Moderate |

### Duplicate control paths (config drift)
| # | Finding | Evidence | Confidence |
|---|---|---|---|
| DUP1 | **AdminPortal exists in two trees** — root `AdminPortal/` and `.copilot/deploy-staging/adminportal/AdminPortal/`; `Navigation.tsx`, `SecurityRights.tsx`, `UserManagement.tsx` duplicated. Unclear which is authoritative/deployed | both trees matched identically | High |
| DUP2 | **Two publish snapshots** `_publish/korenet-api-treasury-fund-20260607/` and `…-20260607b/` carry full duplicate dashboard sets (~20 dashboards each) | grep 130-file spread | High |

### Benjii naming / data-sync drift
| # | Finding | Evidence | Confidence |
|---|---|---|---|
| BEN1 | **Retired agent name "General Benjii" is still shown to users.** AGENTS.md states Benjii Prime "supersedes and merges `benjii` and `general-benjii`". The name persists in **130 files** including **live source** `onekore.html:267` (quest bar) and `unified-dashboard.html` ("General Benjii (Commander)") | grep: 201 matches / 130 files | High |
| BEN2 | Most occurrences are in `_publish/*` build snapshots (see DUP2) — fixing live source + regenerating snapshots would clear the bulk | file distribution | High |

## Recommended next steps (all require human sign-off; nothing auto-executed)

1. **Adopt one canonical search component** (gadget-portal `<GlobalSearch/>` pattern) + one endpoint
   contract (`/onekore/search`-style) and wire every domain portal's search bar to it → the
   Search Bar → Benjii knowledge flow becomes uniform. *(engineer: fix_it — non-financial UI/config)*
2. **Resolve AdminPortal duplication (DUP1):** confirm the deployed tree, retire the stale copy.
3. **Regenerate/retire the two publish snapshots (DUP2)** from a single source of truth.
4. **Benjii name reconciliation (BEN1):** replace "General Benjii" → "Benjii Prime" across live
   portal source, then rebuild snapshots. Customer-visible, non-financial — but touches many files,
   so land as a reviewed batch, not ad-hoc.

## Guardrails honoured
- `evidence_before_representation`: every finding carries a file:line or grep-count reference.
- `chain_of_custody_preserved`: no portal, component, snapshot, or agent name changed.
- `copilot_operational_authority: false`: dispositions are recommendations for human decision.
- Freeze scope intact: no money movement, payroll, beneficiary activation, KoreID creation, or ledger mutation touched.
