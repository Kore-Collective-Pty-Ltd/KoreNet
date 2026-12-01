# railsync.bank_agent_node ↔ Deployed Node Reconciliation

**Run:** WS1.4 — fleet registry reconciliation
**Method:** `railsync.bank_agent_node` (KoreNetProd, Azure SQL) vs live AKS deployments
(`edge-<slug>-<region>`, `<slug>-agent-node`, `<slug>-ledger-sync-worker`, `<slug>-bank-agent-node`)
**Verdict:** Significant drift — registry covers only ~19% of the deployed bank fleet.

## Summary

| Class | Count | Meaning |
|---|---|---|
| Matched (registry ↔ deployed) | 12 banks / 49 rows | Delivery scope resolvable end-to-end |
| Registered, not deployed (name match) | 2 | Registry rows with no pods (goldmansachs/GSLTUS33, capitec-biz/CABLZAJJ-sub) |
| Slug-convention mismatch | 2 | Deployed under a different name than registry (`africanbank` vs `african-bank`, `bankzero` vs `zerobank`) |
| Deployed, not registered | 53 slugs | Live agent/edge/sync pods with **no registry row** — invisible to delivery scoping |

**Fleet-wide flag:** every registry row has `production_enabled = 0`. No bank rail is
production-gated — the canary leg to SBZAZAJJ must flip its rows' `production_enabled`
after shadow verification, not before.

## Matched (delivery path resolvable)

`ABSAZAJJ absa` · `BIDBZAJJ bidvest` · `CABLZAJJ capitec` · `CITIUS33 citibank` ·
`FIRNZAJJ fnb` · `IVESZAJJ investec` · `ITHLZAJJ ithala` · `NEDSZAJJ nedbank` ·
`RMBSZAJJ rmb` · `SARBZAJP sarb` · `SBZAZAJJ standardbank` · `TYMEZAJJ tymebank`

## Registered but not deployed

| Registry slug | BIC | Note |
|---|---|---|
| `goldmansachs` | GSLTUS33 | 3 registry nodes (edge/bankface/rail), zero pods |
| `capitec-biz` | CABLZAJJ | Sub-entity rows, no `*-biz` pods; covered by capitec nodes? |

## Slug-convention mismatches (deployed under different name)

| Registry slug | Deployed slug | BIC | Fix |
|---|---|---|---|
| `africanbank` | `african-bank` | AFRCZAJJ | Alias registry node_ids or rename deployment convention |
| `bankzero` | `zerobank` | ZERBZAJJ | Same — plus zerobank has only a sync-worker, no edge/agent |

## Deployed but not registered (53)

abn-amro, absa-uganda, african-bank*, anz, bank-of-america, bank-of-china,
bank-of-uganda, barclays, bdo, bny-mellon, canada†, cbza†, citibank-uganda,
commonwealth-bank, deutsche-bank, dfcu-uganda, discovery, emirates-nbd,
eml-mutual, equity-uganda, fnb-bank†, grindrod, hsbc-hong-kong, hsbc-uk, ing,
jpm†, jpmorgan, lloyds, mercantile, metrobank, mizuho, mufg, postbank,
rabobank, rbc, sasfin, sbsa†, smbc, stanbic-uganda, standardchartered,
stanlib, td-bank, truist, uae†, ubank, ubs, usa†, usintl†, wells-fargo,
westpac, wise†, zerobank*, zkb†

\* slug-variant of a registered BIC &nbsp; † partial footprint (no agent+edge pair)

## Impact on Universal Settlement delivery

`UniversalSettlementRailProvider.FindBankAgentAsync` resolves delivery scope from
`railsync.bank_agent_node` by BIC. Any creditor bank outside the 15 registered BICs
fails closed with `DELIVERY_PENDING` (by design — no phantom delivery). Expanding
KoreNow coverage therefore requires registry rows for the intended BIC set, which
is a governed provisioning action through `rails-provisioning` — **not** direct
SQL inserts.

## Remediation (queued to WS7)

1. Register missing BICs for deployed banks via `rails-provisioning` runbook
   (registry rows: `edge.<slug>`, `bankface.<slug>`, `korenet.bank-rail.<slug>`).
2. Normalise slug conventions (`africanbank`/`african-bank`, `bankzero`/`zerobank`)
   or add slug aliases in the lookup.
3. Deploy pods for `goldmansachs` + `capitec-biz` or retire their registry rows.
4. Onboard SDSBSZMB (Swazi Bank) + SBSWSZMB (activate empty `bank-sbswszmb`
   namespace) — both absent from registry and pods.
5. Flip `production_enabled` per bank only after per-bank shadow verification.
