# OMEGA_FULL — KoreNation Sovereign Experience Design System

**Version:** `omega_full / KoreNation Sovereign Experience / v1.0.0` (draft, 2026-10-03)
**Authority:** Kore Ecosystem Final Publication Release (Oct 2026) —
`Publication_Standards/31_Kore_Brand_Identity_and_Publication_Standard.pdf`.
**Supersedes:** all prior `omega_full` visual definitions (none were implemented
in code; previous references were documentation-only).
**Artifacts:**
- Tokens: `assets/design-system/omega_full/omega_full.tokens.json` + `.tokens.css`
- Asset registry: `config/brand/kore-brand-asset-registry.v1.yaml`
- Web derivatives: `assets/branding/derivatives/`
- Source package: `assets/brand-release/Kore_Ecosystem_Final_Publication_Release_Oct2026/`

## 1. Character

SOVEREIGN · PREMIUM · INSTITUTIONAL · FUTURISTIC · HUMAN-CENTRIC ·
AFRICAN-GLOBAL · TRUSTWORTHY · CALM · COMMANDING · COFFEE-TABLE-GRADE ·
FINANCIAL-INFRASTRUCTURE-GRADE.

Derived (not invented) from the supplied release: deep navy fields, a mid
royal-navy band, thin gold rules, gold display labels in tracked caps, white
body — minimalist institutional, **not** heavy heraldry and **not**
black-and-gold-everything.

## 2. Palette (sampled from release masters)

| Role | Token | Hex |
|---|---|---|
| Page base (dark) | `sovereign.navy` | `#07182B` |
| Deepest surface | `sovereign.navyDeep` | `#041423` |
| Raised panel | `sovereign.navyPanel` | `#0F2A3D` |
| Royal band / hero | `sovereign.navyRoyal` | `#0A3A67` |
| Interactive blue | `sovereign.blueBright` | `#3D8BFD` |
| Canonical gold | `gold.champagne` | `#C8A349` |
| Metallic gold (marks) | `gold.metallic` | `#D4AF37` |
| Gold on light (AA) | `gold.deep` | `#8F7226` |
| Editorial panel (light) | `neutral.ivory` | `#F5F0E4` |
| Ink on light | `neutral.ink` | `#16202C` |
| System accent | `accent.cyan` | `#3EC6D8` (sparing) |

**Gold rule:** emphasis only — authority, priority, brand, selection,
milestones, important totals, section framing. Never body text, never
every control. Functional states stay immediately readable.

## 3. Modes

- **SOVEREIGN DARK** — command centre, treasury, payments, crypto,
  superadmin, high-value dashboards, control surfaces.
- **SOVEREIGN LIGHT** — reports, approvals, forms, dense admin, evidence,
  documentation, long-form.
Both modes share one token graph (`data-omega-mode`), one type scale, one
component library — unmistakably the same system.

## 4. Typography

- Display: `"Cormorant Garamond","Playfair Display",Georgia,serif` —
  hero/section/ceremonial only. Font files are never distributed; the stack
  degrades gracefully to Georgia.
- UI: `"Inter","Segoe UI",Roboto,sans-serif` — tables, forms, nav, values,
  logs, buttons. Operational readability is non-negotiable.
- Tracked-caps labels (`letter-spacing .14em`) carry the publication look —
  e.g. `KORE ECOSYSTEM • MODULE 01`, `FINAL INSTITUTIONAL EDITION`.

## 5. Marks (placement rules — registry-enforced)

| Context | Mark |
|---|---|
| Principal sovereign identity | `korenation-royal-eagle-crest` |
| Ceremonial/authority (approvals, attestation, privileged surfaces) | `korenation-sovereign-authority-seal` |
| Compact nav/footer identity | `korenation-royal-wordmark` |
| Kore Collective contexts only | `korecollective-gold-logo` |

Max 2 marks per screen. Clear space ≥ 0.25× mark height. Never stretch,
recolor, or sit marks on noisy imagery without a holding field. Do not
subordinate the KoreNation mark to partner marks.

## 6. Portal personalities

| Portal | Mode | Character |
|---|---|---|
| APPROVALS | Sovereign Light (ivory-forward) | decision cards, evidence, signatures, audit trail |
| ADMIN | balanced light/dark | dense but elegant operations |
| SUPERADMIN | deep navy | privileged-control distinction, high density |
| UNIFIED | flagship dark | clearest expression of omega_full |
| TREASURY | deep navy + gold | balances, liquidity, reconciliation, evidence prominent |
| CRYPTO | navy/royal blue, restrained luminous accent | no speculative/gambling language |
| PAYMENTS | institutional dark | lifecycle, state, evidence, finality dominant |

## 7. Canonical components (spec)

`OmegaFullPortalShell`: SovereignHeader, PrimaryNavigation,
ContextNavigation, CommandBar, Breadcrumbs, EnvironmentBadge, RegionBadge,
ReleaseBadge, IdentityControl, NotificationCentre, AssuranceStatus, Footer,
BrandMark.

Status components: PaymentLifecycle, DeliveryFinalityVector (11 legs, each
its own token — never one PAID), TransactionTwin, EvidenceChain,
BankReadinessVector, RegionalReadinessVector, ReconciliationState,
KRPTException, FlightRecorderTimeline, DeploymentState, DataAuthorityState.

**Finality states are distinct:** SETTLEMENT_ACCEPTED → SETTLEMENT_FINAL →
BANK_RECEIVED → BANK_GL_POSTED → CUSTOMER_LEDGER_POSTED → VISIBLE →
AVAILABLE → SPENDABLE → CONFIRMED → RECONCILED. Legs with no
bank-originated evidence render `UNOBSERVED` (neutral grey), never green.

## 8. Environment & accessibility

- EnvironmentBadge is mandatory on every shell: PROD gold / UAT blue /
  TEST amber / DEV grey — a test portal must never pass for prod.
- Contrast: white-on-navy AAA; champagne gold on navy is large-text only;
  `gold.deep` on ivory is body-safe. Focus ring 2px `blueBright`.
- Status is never colour-alone; `prefers-reduced-motion` kills glow/motion.

## 9. Adoption contract

- Portals consume `omega_full.tokens` (JSON for build tooling, CSS custom
  properties at runtime) — no divergent private color systems.
- Brand assets only via `config/brand/kore-brand-asset-registry.v1.yaml`.
- Version is exposed in safe build metadata as `omegaFullVersion`.

## 10. Status vs the brief's gates

This file + tokens + registry deliver the *system*. `OMEGA_FULL_BRAND_VERIFIED`
still requires: portal-by-portal migration, zero legacy active branding,
visual regression + accessibility + responsive passes — none claimed here.
`korenation-royal-africa-crest` remains `NEEDS_MASTER` pending owner supply
or confirmation the eagle crest covers that role.
