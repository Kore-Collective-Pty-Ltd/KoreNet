# W6-DESK-RECON — Node Desk registry discrepancy reconciliation

> **SUPERSEDED 2026-11-26.** Desk/member conclusions below were falsified by the
> 2026-11-25 deployments documented in `config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml`
> (75 members / 0 member gap / 92 agent-node Deployments). Retained for historical
> reference only.

Wave-6 reconciliation of the 12 desk↔member mismatches and 11 BIC drifts
enumerated in `DESK-RECON.md` (registry ↔ desired-state ↔ live-verified
evidence). Config/docs/registry files only; no code, no replica values, no
commit. No member IDs, BICs, or topology were invented — every correction
below cites an authoritative in-repo source.

## Files changed

| File | Change |
|---|---|
| `config/usettl/member-bank-roots.json` | 10 members: corrected `bic` + BIC-derived `pairingId` (see §2). JSON re-validated (49 members). Mirror `.tmp-ctx/settle-build/config/usettl/member-bank-roots.json` synced (was byte-identical). |
| `config/desired-state/cluster-sa-southafricanorth.banks.json` | `Baseline.note` added to 11 unassigned desks + `rmb-agent-node` (NEEDS-OWNER-DECISION annotations). Pre-existing rename-history note on `absa-uganda-agent-node` preserved (merged). |
| `config/desired-state/cluster-sea-southeastasia.banks.json` | `Baseline.note` added to `bdo-agent-node` (unassigned) and `modhumoti-agent-node` (namespace-slug caveat). |
| `config/desired-state/cluster-sa-southafricanorth.korenet.json` | `Baseline.note` added to `fnb-agent-node` (shared-BIC ambiguity). |

No `MinReplicas`/`MaxReplicas`/`Required`/image/namespace values were touched.

## §1 — The 12 desk↔member mismatches (desks with no USETTL member)

Authoritative side: `config/usettl/member-bank-roots.json` is the member
roster; a desk cannot be bound to a member that does not exist, and adding a
member would invent an ID (prohibited). Removing a live-verified deployed desk
from desired state is a topology/retire action — an owner decision. All 12
are therefore **NEEDS-OWNER-DECISION**, now annotated in-place with
`Baseline.note` (existing annotation style, cf. `absa-uganda-agent-node`).

| # | Desk | Namespace (BIC) | Manifest | Disposition |
|---|---|---|---|---|
| 1 | absa-uganda-agent-node | bank-barcugkx (BARCUGKX) | sa banks v5 | NEEDS-OWNER-DECISION — **high risk**: slug collides with member `absa` (ABSAZAJJ → `absa-agent-node` @ bank-absazajj); this is a distinct ABSA-Uganda node needing its own member id or a rename |
| 2 | citibank-uganda-agent-node | bank-citiugka (CITIUGKA) | sa banks v5 | NEEDS-OWNER-DECISION — distinct from member `citibank` (CITIUS33 US) |
| 3 | dfcu-uganda-agent-node | bank-dfcuugka (DFCUUGKA) | sa banks v5 | NEEDS-OWNER-DECISION |
| 4 | equity-uganda-agent-node | bank-eqblugka (EQBLUGKA) | sa banks v5 | NEEDS-OWNER-DECISION |
| 5 | stanbic-uganda-agent-node | bank-sbicugkx (SBICUGKX) | sa banks v5 | NEEDS-OWNER-DECISION |
| 6 | bank-of-uganda-agent-node | bank-ugbaugka (UGBAUGKA) | sa banks v5 | NEEDS-OWNER-DECISION |
| 7 | eml-mutual-agent-node | bank-emlmzajj (EMLMZAJJ) | sa banks v5 | NEEDS-OWNER-DECISION |
| 8 | sbsw-agent-node | bank-sbswszmb (SBSWSZMB) | sa banks v5 | NEEDS-OWNER-DECISION — Standard Bank Eswatini |
| 9 | standardchartered-agent-node | bank-scblzajj (SCBLZAJJ) | sa banks v5 | NEEDS-OWNER-DECISION |
| 10 | stanlib-agent-node | bank-slibzajj (SLIBZAJJ) | sa banks v5 | NEEDS-OWNER-DECISION |
| 11 | charles-schwab-ny-agent-node | bank-cschus6s (CSCHUS6S) | sa banks v5 | NEEDS-OWNER-DECISION — onboarded 2026-11-09 for charles-schwab-ny-ledger-sync |
| 12 | bdo-agent-node | bank-bnorphmm (BNORPHMM, SEA) | sea banks v2 | NEEDS-OWNER-DECISION — BDO Unibank |

Note: a parallel W6 effort is admitting the *regional* unregistered desks
(`cluster-canadacentral.banks.json` v2 added `td-bank-agent-node`,
`cluster-westeurope.banks.json` modified, and new untracked manifests
`cluster-{australiasoutheast,eastasia,japanwest,uaenorth}.banks.json` exist in
the working tree). Those are outside the DESK-RECON 12 and were not touched by
this pass.

## §2 — The 11 BIC drifts (registry `bic` vs deployed `bank-<bic>` namespace)

Authority rule applied: the deployed/live-verified BIC wins where it is
corroborated by the BIC directory (`config/accounts/correspondents/`),
`config/edge-routing/` corridor configs, `config/corridors/corridor-account-stubs.yaml`,
`config/supernodes/supernode-registry.v1.yaml`, bank profiles
(`config/banks/*.yaml`, `config/accounts/*.yaml`), or live-inventory docs
(`docs/mqsga/regional-fleet-inventory.json`,
`docs/omegafinal/ACTUAL-STATE-DISCOVERY-2026-10-02.md`). The stale side was
always `member-bank-roots.json` (its values had propagated into
`services/bank-core-gateway/gateway/institutions.json` `tenantVaultId`s —
services/ is out of scope, flagged below).

| Member | Was (registry) | Now (authoritative) | Authoritative evidence | Action |
|---|---|---|---|---|
| african-bank | AFRIZA21 | **AFRCZAJJ** | BIC dir `africa_south.json` (AFRICAN BANK LIMITED); `nginx-edge-african-bank-sa.conf`; corridor stubs; supernode `SN-BANK-ZA-AFRICANBANK`; live ns `bank-afrczajj` | FIXED |
| discovery | DISCZAJ2 | **DISCZAJJ** | BIC dir (DISCOVERY BANK LIMITED); `nginx-edge-discovery-sa.conf`; live ns `bank-disczajj`; ACTUAL-STATE-DISCOVERY | FIXED |
| grindrod | GRIDZAJ1 | **GRIDZAJJ** | BIC dir (GRINDROD BANK LIMITED); `nginx-edge-grindrod-sa.conf`; corridor stubs; live ns | FIXED |
| ithala | ITHAZAJJ | **ITHLZAJJ** | `nginx-edge-ithala-sa.conf`; corridor stubs (Ithala Development Finance Corporation); live ns `bank-ithlzajj` | FIXED |
| modhumoti | MODHBDDH vs ns `bank-modbddh` | **MODHBDDH — no drift** | BIC dir `asia_south.json` (MODHUMOTI BANK PLC); `RB-MODHUMOTI-OBU-KORE-FC-ONBOARD-001` requires `swiftCode: exactly "MODHBDDH"`; `RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001` creditorBic MODHBDDH; manifest baseline records `KORENET_BANK_BIC=MODHBDDH` | RESOLVED — registry was already correct; the "drift" was the namespace slug `bank-modbddh` (missing H), a live-verified typo. Rename is an owner action; annotated on `modhumoti-agent-node` |
| postbank | SBZAZAJP | **POSCZAJJ** | SBZAZAJP is a Standard-Bank-series code (DESK-RECON flag confirmed — no corroboration anywhere); live ns `bank-posczajj` in regional-fleet-inventory + ACTUAL-STATE-DISCOVERY; deployment `postbank-agent-node` | FIXED |
| sarb | SRBPZAJP | **SARBZAJP** | BIC dir `africa_south.json` (SOUTH AFRICAN RESERVE BANK); live ns `bank-sarbzajp` | FIXED |
| sasfin | SASFZAJ1 | **SASFZAJJ** | BIC dir (SASFIN BANK LIMITED); `nginx-edge-sasfin-sa.conf`; corridor stubs; live ns | FIXED |
| tymebank | TYMEZAJ1 | **CBZAZAJJ** | BIC dir (TYME BANK LIMITED); `config/banks/tyme-bank.yaml` + `config/accounts/tyme-bank.yaml` swiftCode CBZAZAJJ; supernode `SN-BANK-ZA-TYMEBANK`; `nginx-edge-tymebank-sa.conf`; live ns `bank-cbzazajj` | FIXED |
| ubank | UBANZAJ1 | **UBANZAJJ** | `nginx-edge-ubank-sa.conf`; corridor stubs (uBank Limited); live ns `bank-ubanzajj` | FIXED |
| zerobank | ZERBZAJJ | **ZERMZAJJ** | BIC dir (BANK ZERO MUTUAL BANK); `config/banks/bank-zero.yaml` swiftCode ZERMZAJJ; supernode `SN-BANK-ZA-BANKZERO`; manifest baseline already records "BIC-corrected (ZERMZAJJ)"; live ns `bank-zermzajj` | FIXED |

For each FIXED member both `bic` and the BIC-derived `pairingId`
(`BAP-<BIC>-KORE-…`) were updated together; none of the old pairingIds are
referenced outside `member-bank-roots.json` (verified by grep over
`config/`, `docs/`, runbooks, and pairing manifests — the 5 signed manifests
cover only standardbank, bangladesh-bank, bank-of-ceylon-london,
dev-bank-maldives, global-bank-commerce).

## §3 — Items left NEEDS-OWNER-DECISION (authority genuinely ambiguous)

| Item | Conflict | Why not fixed |
|---|---|---|
| **barclays** (found by W4, not in the original 11) | Registry `BUKBGB22` vs deployed `bank-barcgb22` / `config/accounts/barclays.yaml` swiftCode `BARCGB22` / `config/banks/barclays.yaml` `BARCGB22` | Both are real Barclays BICs and **runbook evidence supports the registry side**: `RB-PAIRING-COMPLETION-KORE-001` creates `BAP-BUKBGB22-KORE-ESC-USD-001` for escrow `ESC-BARC-001-20260418` (BUKBGB22) with trust anchor `TA-BUKBGB22-…`; `RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001` uses `debtorBic: BUKBGB22`. Deployed side agrees with account profiles. Owner must decide which BIC the member/desk officially binds; ukwest manifest already documents the drift. No change made. |
| **fnb ↔ rmb shared BIC FIRNZAJJ** | Members `fnb` and `rmb` both carry FIRNZAJJ; `rmb-agent-node` @ `bank-firnzajj` while the fnb desk trio lives in `korenet` ns | FIRNZAJJ is the FirstRand group BIC and **both** `config/accounts/fnb.yaml` and `config/accounts/rmb.yaml` record it — the registry value is likely correct for both; the ambiguity is desk↔member binding, not the BIC. Annotated on `rmb-agent-node` and `fnb-agent-node`. Owner to confirm mapping. |
| **modhumoti namespace slug** | Live ns `bank-modbddh` vs BIC `MODHBDDH` | BIC itself consistent (see §2); renaming a live namespace is an owner/cluster action. Annotated. |

## §4 — Follow-ups for the parent agent / owner

1. `services/bank-core-gateway/gateway/institutions.json` still carries the
   stale BIC-derived `tenantVaultId`s for all 10 fixed members (e.g.
   `AFRIZA21-TENANT`, `TYMEZAJ1-TENANT`). It is under `services/` — outside
   this task's config/docs scope — and appears generated/mirrored from the
   member registry; it should be regenerated or corrected by whoever owns
   that surface.
2. `member-bank-roots.json` `generatedFrom: "usettl.json members
   (signed-manifest only)"` still cites a nonexistent `usettl.json` and claims
   `signed-manifest` evidence for all 49 members while only 5 manifests exist
   on disk (DESK-RECON §4.6) — documentary-roster issue unchanged, owner call.
3. The 12 NEEDS-OWNER-DECISION desks still need an admit-or-retire decision;
   the annotations now make the pending state explicit in desired state.
4. Concurrent W6 working-tree changes exist (regional desk admissions, new
   manifests, other W6-*.md reports) — not part of this reconciliation.

## Verification

- `config/usettl/member-bank-roots.json` re-parsed: valid JSON, 49 members.
- All four edited manifests re-parsed: valid JSON.
- `git diff` on edited files shows only the intended field/note changes
  (plus the restored absa-uganda note merge); no replica counts, images,
  namespaces, or `Required` flags modified.
- No commits made.
