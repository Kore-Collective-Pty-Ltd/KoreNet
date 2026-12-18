# DESK-RECON — Node Desk membership reconciliation (both directions)

> **SUPERSEDED 2026-11-26.** The member↔desk mapping below is stale. Per runbook
> `config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml` and the DSM manifests, the
> registry now has **75 members** and **all 75 have a live ready desk
> (0 member gap)** across 92 agent-node Deployments in 10 `cluster-*.banks.json`
> manifests (+ `fnb-agent-node` in `korenet` ns); 16 desks remain unregistered.
> Retained below for historical reference only.

Read-only audit. No files modified. Generated from the desired-state corpus,
USETTL registries, pairing manifests and the SuperNode registry.

## Sources used

| Source | Path | Role |
|---|---|---|
| Desired-state manifests (5) | `config/desired-state/global.core.json`, `cluster-akskoreneet.korenet.json`, `cluster-sa-southafricanorth.korenet.json`, `cluster-sa-southafricanorth.banks.json` (v5, 50 components), `cluster-sea-southeastasia.banks.json` (v2, 3 components) | Desk declarations = `<slug>-agent-node` Deployments in `bank-<bic>` namespaces (role `bank-agent-node`) |
| USETTL member registry | `config/usettl/member-bank-roots.json` | 49 members (`bankNodeId`, BIC, membership FOUNDING/ADMITTED, pairingId, routes, evidence) |
| USETTL runtime registry | `config/usettl/pairing-manifests/` (+ byte-identical mirror `Tools/mcp-sovereign-gateway-server/config/usettl/pairing-manifests/`) | **Only 5 signed pairing manifests** — this is what the node-desk module actually loads (`Tools/mcp-sovereign-gateway-server/src/index.ts:724`, `NODE_DESK_REGISTRY_DIR`) |
| Pairing manifests | `config/usettl/pairing-manifests/{standardbank,bangladesh-bank,bank-of-ceylon-london,dev-bank-maldives,global-bank-commerce}.json` | Declare `edgeNodeId: agent-<bankNodeId>`, KSSCP trust-anchor/mandate/delegation/cert ids, allowed ops/scopes |
| SuperNode registry | `config/supernodes/supernode-registry.v1.yaml` | 32 federation nodes; 13 ZA + citibank bank nodes with BICs that sometimes differ from member-bank-roots |
| Universal node runtime | `config/fleet/universal-node-runtime.omegafinal.yaml` | Endpoint/profile contract only — no member/desk data |
| Prior inventory | `docs/omega-master-directive/fleet/NODE-DESK-INVENTORY.md` + `node-desk-inventory.json` | Confirms 32 bank-scope desks, 21 members with desk, 28 without, 12 unassigned desks |

## Definitions

- **Desk** = a deployed `<slug>-agent-node` singleton Deployment in a
  `bank-<bic-lowercase>` namespace inside a `Scope: "Bank"` desired-state
  manifest. Count: **32** (29 in `cluster-sa-southafricanorth.banks.json`,
  3 in `cluster-sea-southeastasia.banks.json`). Each may carry an optional
  `korenet-edge`/`korenet-edge-bank-server`/`korenet-edge-gateway` trio
  (present in 7 namespaces: absazajj, bidbzajj, cablzajj, firnzajj,
  iveszajj, nedszajj, sbzazajj).
- **Member** = a `bankNodeId` row in `member-bank-roots.json`. Count: **49**
  (6 FOUNDING + 43 ADMITTED). Runtime-admitted members = **5** (manifest files
  on disk); the other 44 are documentary-only despite the file's
  `signed-manifest` evidence claim.
- One additional agent-node-shaped Deployment exists outside bank scope:
  `fnb-agent-node` (+ `fnb-bank-node`, `fnb-qa-harness`,
  `fnb-ledger-sync-worker`) in namespace `korenet` in
  `cluster-sa-southafricanorth.korenet.json` (v4) — treated as the fnb desk.

## Counts

| Metric | Count |
|---|---|
| USETTL registry members | 49 |
| Members with a runtime pairing manifest on disk | 5 |
| Bank-scope desks (agent-node Deployments) | 32 |
| Members with an approved/deployed desk target | 21 (20 bank-scope + fnb in `korenet` ns) |
| Members with **no** desk/approved target | **28** |
| Desks with **no** registry member | **12** |
| Members whose desk BIC ≠ registry BIC (drift) | 11 (+1 shared-BIC collision fnb/rmb) |

---

## 1. Full member → desk mapping (49 members)

Basis: `BIC` = namespace BIC equals registry BIC; `NAME` = matched by slug
(BIC differs — drift); `MANIFEST` = signed pairing manifest declares an
`edgeNodeId`; `NONE` = no desk and no manifest.

| # | Member (bankNodeId) | BIC | Membership | Desk target | Namespace | Manifest file | Pairing edgeNodeId | Basis / notes |
|---|---|---|---|---|---|---|---|---|
| 1 | abn-amro | ABNANL2A | FOUNDING | — | — | — | — | NONE |
| 2 | barclays | BUKBGB22 | FOUNDING | — | — | — | — | NONE |
| 3 | jpmorgan | CHASUS33 | FOUNDING | — | — | — | — | NONE (JPM services exist in `korenet` ns but no agent-node desk) |
| 4 | metrobank | MBTCPHMM | FOUNDING | metrobank-agent-node | bank-mbtcphmm (SEA) | cluster-sea-southeastasia.banks.json | — | BIC |
| 5 | modhumoti | MODHBDDH | FOUNDING | modhumoti-agent-node | bank-modbddh (SEA) | cluster-sea-southeastasia.banks.json | — | NAME — BIC drift MODHBDDH→MODBDDH |
| 6 | rbc | ROYCCAT2 | FOUNDING | — | — | — | — | NONE |
| 7 | standardbank | SBZAZAJJ | ADMITTED | standardbank-agent-node | bank-sbzazajj | cluster-sa-southafricanorth.banks.json | agent-standardbank | BIC + pairing manifest |
| 8 | bangladesh-bank | BBLBBDDH | ADMITTED | — | — | — | agent-bangladesh-bank | MANIFEST only, no deployed desk |
| 9 | dev-bank-maldives | DMADMVMV | ADMITTED | — | — | — | agent-dev-bank-maldives | MANIFEST only |
| 10 | bank-of-ceylon-london | BCEYGB2L | ADMITTED | — | — | — | agent-bank-of-ceylon-london | MANIFEST only |
| 11 | global-bank-commerce | GBCLAGAG | ADMITTED | — | — | — | agent-global-bank-commerce | MANIFEST only |
| 12 | idbi | IBKLINBB | ADMITTED | — | — | — | — | NONE |
| 13 | absa | ABSAZAJJ | ADMITTED | absa-agent-node | bank-absazajj | cluster-sa-southafricanorth.banks.json | — | BIC; edge trio present |
| 14 | african-bank | AFRIZA21 | ADMITTED | african-bank-agent-node | bank-afrczajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift AFRIZA21→AFRCZAJJ |
| 15 | bidvest | BIDBZAJJ | ADMITTED | bidvest-agent-node | bank-bidbzajj | cluster-sa-southafricanorth.banks.json | — | BIC; edge trio |
| 16 | capitec | CABLZAJJ | ADMITTED | capitec-agent-node | bank-cablzajj | cluster-sa-southafricanorth.banks.json | — | BIC; edge trio |
| 17 | discovery | DISCZAJ2 | ADMITTED | discovery-agent-node | bank-disczajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift DISCZAJ2→DISCZAJJ |
| 18 | fnb | FIRNZAJJ | ADMITTED | fnb-agent-node (+fnb-bank-node) | korenet (region manifest) | cluster-sa-southafricanorth.korenet.json | — | REGION — shares BIC FIRNZAJJ with rmb; bank-firnzajj ns hosts rmb node + edge trio |
| 19 | grindrod | GRIDZAJ1 | ADMITTED | grindrod-agent-node | bank-gridzajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift GRIDZAJ1→GRIDZAJJ |
| 20 | investec | IVESZAJJ | ADMITTED | investec-agent-node | bank-iveszajj | cluster-sa-southafricanorth.banks.json | — | BIC; edge trio |
| 21 | ithala | ITHAZAJJ | ADMITTED | ithala-agent-node | bank-ithlzajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift ITHAZAJJ→ITHLZAJJ |
| 22 | mercantile | LISAZAJJ | ADMITTED | mercantile-agent-node | bank-lisazajj | cluster-sa-southafricanorth.banks.json | — | BIC |
| 23 | nedbank | NEDSZAJJ | ADMITTED | nedbank-agent-node | bank-nedszajj | cluster-sa-southafricanorth.banks.json | — | BIC; edge trio |
| 24 | postbank | SBZAZAJP | ADMITTED | postbank-agent-node | bank-posczajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift SBZAZAJP→POSCZAJJ (registry BIC looks like a Standard Bank code) |
| 25 | rmb | FIRNZAJJ | ADMITTED | rmb-agent-node | bank-firnzajj | cluster-sa-southafricanorth.banks.json | — | BIC — but FIRNZAJJ is shared with fnb (collision, see §4) |
| 26 | sarb | SRBPZAJP | ADMITTED | sarb-agent-node | bank-sarbzajp | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift SRBPZAJP→SARBZAJP |
| 27 | sasfin | SASFZAJ1 | ADMITTED | sasfin-agent-node | bank-sasfzajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift SASFZAJ1→SASFZAJJ |
| 28 | tymebank | TYMEZAJ1 | ADMITTED | tymebank-agent-node | bank-cbzazajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift TYMEZAJ1→CBZAZAJJ |
| 29 | ubank | UBANZAJ1 | ADMITTED | ubank-agent-node | bank-ubanzajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift UBANZAJ1→UBANZAJJ |
| 30 | zerobank | ZERBZAJJ | ADMITTED | zerobank-agent-node | bank-zermzajj | cluster-sa-southafricanorth.banks.json | — | NAME — BIC drift ZERBZAJJ→ZERMZAJJ |
| 31 | hsbc | MIDLGB22 | ADMITTED | — | — | — | — | NONE |
| 32 | hsbc-uk | HBUKGB4B | ADMITTED | — | — | — | — | NONE (distinct BIC from hsbc) |
| 33 | citibank | CITIUS33 | ADMITTED | — | — | — | — | NONE — distinct from citibank-uganda desk (§3) |
| 34 | bank-of-america | BOFAUS3N | ADMITTED | — | — | — | — | NONE |
| 35 | bny-mellon | IRVTUS3N | ADMITTED | — | — | — | — | NONE |
| 36 | truist | TRUSUS33 | ADMITTED | — | — | — | — | NONE |
| 37 | us-bancorp | USBKUS44 | ADMITTED | — | — | — | — | NONE |
| 38 | wells-fargo | WFBIUS6S | ADMITTED | — | — | — | — | NONE |
| 39 | hamilton-reserve | HAMRKN22 | ADMITTED | — | — | — | — | NONE |
| 40 | deutsche-bank | DEUTDEDB | ADMITTED | — | — | — | — | NONE |
| 41 | deutsche-bank-deutdeff | DEUTDEFF | ADMITTED | — | — | — | — | NONE (second Deutsche node, distinct BIC) |
| 42 | ing | INGBNL2A | ADMITTED | — | — | — | — | NONE |
| 43 | lgt | LGTBLI22 | ADMITTED | — | — | — | — | NONE |
| 44 | lloyds-uk | LOYDGB2L | ADMITTED | — | — | — | — | NONE |
| 45 | rabobank | RABONL2U | ADMITTED | — | — | — | — | NONE |
| 46 | zurich-cantonal-bank | ZKBKCHZZ | ADMITTED | — | — | — | — | NONE |
| 47 | bni | BNINIDJA | ADMITTED | — | — | — | — | NONE |
| 48 | bochk | BKCHHKHH | ADMITTED | — | — | — | — | NONE |
| 49 | macquarie | MACQAU2S | ADMITTED | — | — | — | — | NONE |

---

## 2. Members with NO desk / approved target (28)

Exact list (bankNodeId — BIC — membership):

- FOUNDING without desk: **abn-amro** (ABNANL2A), **barclays** (BUKBGB22), **jpmorgan** (CHASUS33), **rbc** (ROYCCAT2)
- ADMITTED without desk: **idbi** (IBKLINBB), **hsbc** (MIDLGB22), **hsbc-uk** (HBUKGB4B), **citibank** (CITIUS33), **bank-of-america** (BOFAUS3N), **bny-mellon** (IRVTUS3N), **truist** (TRUSUS33), **us-bancorp** (USBKUS44), **wells-fargo** (WFBIUS6S), **hamilton-reserve** (HAMRKN22), **deutsche-bank** (DEUTDEDB), **deutsche-bank-deutdeff** (DEUTDEFF), **ing** (INGBNL2A), **lgt** (LGTBLI22), **lloyds-uk** (LOYDGB2L), **rabobank** (RABONL2U), **zurich-cantonal-bank** (ZKBKCHZZ), **bni** (BNINIDJA), **bochk** (BKCHHKHH), **macquarie** (MACQAU2S)
- ADMITTED with manifest-only target (no deployed desk): **bangladesh-bank**, **dev-bank-maldives**, **bank-of-ceylon-london**, **global-bank-commerce** — their signed manifests name `edgeNodeId: agent-<id>` but no `bank-<bic>` namespace/agent-node exists in desired state.

Note: `member-bank-roots.json` declares a `pairingId` (BAP-…) for all 49,
but only 5 pairing manifests exist on disk — for the other 44 the pairingId
is documentary, not an approved deployment target.

## 3. Desks with members NOT in the registry (12)

| Desk | Namespace (BIC) | Manifest | Assessment |
|---|---|---|---|
| absa-uganda-agent-node | bank-barcugkx (BARCUGKX) | sa banks v5 | Uganda node; **name collides with member `absa`** — see §4 |
| citibank-uganda-agent-node | bank-citiugka (CITIUGKA) | sa banks v5 | Uganda Citi node; distinct from member citibank (CITIUS33, US) |
| dfcu-uganda-agent-node | bank-dfcuugka (DFCUUGKA) | sa banks v5 | No member |
| equity-uganda-agent-node | bank-eqblugka (EQBLUGKA) | sa banks v5 | No member |
| stanbic-uganda-agent-node | bank-sbicugkx (SBICUGKX) | sa banks v5 | No member |
| bank-of-uganda-agent-node | bank-ugbaugka (UGBAUGKA) | sa banks v5 | No member |
| eml-mutual-agent-node | bank-emlmzajj (EMLMZAJJ) | sa banks v5 | No member |
| sbsw-agent-node | bank-sbswszmb (SBSWSZMB) | sa banks v5 | Standard Bank Eswatini; no member |
| standardchartered-agent-node | bank-scblzajj (SCBLZAJJ) | sa banks v5 | No member |
| stanlib-agent-node | bank-slibzajj (SLIBZAJJ) | sa banks v5 | No member |
| charles-schwab-ny-agent-node | bank-cschus6s (CSCHUS6S) | sa banks v5 | Onboarded 2026-11-09; no member |
| bdo-agent-node | bank-bnorphmm (BNORPHMM, SEA) | sea banks v2 | No member |

Also deployed but outside the desk definition: `observer-node` (both region
manifests), `edge-*` nginx proxies in `korenet` ns, and the `fnb-*` korenet-ns
trio (mapped to member fnb rather than counted as a 33rd bank desk).

## 4. Naming mismatches

1. **`absa` member vs `absa-uganda` desk (the flagged case).**
   Member `absa` = ABSAZAJJ (ZA) → desk `absa-agent-node` @ `bank-absazajj`.
   Desk `absa-uganda-agent-node` @ `bank-barcugkx` (BARCUGKX) is a *different*
   node whose slug embeds "absa" but has **no** member `absa-uganda` in the
   registry. Any name-prefix matching (or the pairing-manifest
   `agent-<bankNodeId>` convention) would mis-bind them. BARCUGKX ≠ ABSAZAJJ.
2. **Two edge-node naming conventions, never reconciled:**
   deployment = `<slug>-agent-node` (e.g. `standardbank-agent-node`);
   pairing manifest `edgeNodeId` = `agent-<bankNodeId>` (e.g.
   `agent-standardbank`). Same logical edge, two different identifiers.
3. **Shared BIC collision:** members `fnb` and `rmb` both carry FIRNZAJJ.
   The `bank-firnzajj` namespace hosts `rmb-agent-node` + the edge trio;
   the fnb desk lives in `korenet` ns. BIC-based reconciliation is ambiguous.
4. **BIC drift, member registry vs deployed namespace** (11 members;
   supernode-registry sides with the *deployed* BIC where it lists the bank):

   | Member | Registry BIC | Deployed ns BIC |
   |---|---|---|
   | african-bank | AFRIZA21 | AFRCZAJJ |
   | discovery | DISCZAJ2 | DISCZAJJ |
   | grindrod | GRIDZAJ1 | GRIDZAJJ |
   | ithala | ITHAZAJJ | ITHLZAJJ |
   | modhumoti | MODHBDDH | MODBDDH |
   | postbank | SBZAZAJP | POSCZAJJ |
   | sarb | SRBPZAJP | SARBZAJP |
   | sasfin | SASFZAJ1 | SASFZAJJ |
   | tymebank | TYMEZAJ1 | CBZAZAJJ |
   | ubank | UBANZAJ1 | UBANZAJJ |
   | zerobank | ZERBZAJJ | ZERMZAJJ |

   Suspect registry data errors (not just drift): `postbank` registry BIC
   SBZAZAJP is a Standard-Bank-series BIC; `rmb` registry BIC FIRNZAJJ is
   FNB's BIC.
5. **Slug vs bankNodeId spelling:** `standardbank` (registry/site) vs
   `standard-bank` (site dir `standard-bank` also exists); `bank-of-america`
   (member) vs vault pairing `bank-of-america-treasury-vault-pairing`;
   `hsbc` vs `hsbc-uk`, `deutsche-bank` vs `deutsche-bank-deutdeff` are
   intentional distinct members — but nothing in desired state distinguishes
   which node a desk would serve.
6. **Evidence overstatement (structural):** `member-bank-roots.json`
   `generatedFrom: "usettl.json members (signed-manifest only)"` cites a
   source file (`usettl.json`) that does not exist in the repo; only 5 of 49
   members have an actual signed manifest on disk.

## 5. Per-member approved target (where derivable)

| Member | Approved target | Confidence |
|---|---|---|
| standardbank | `standardbank-agent-node` @ `bank-sbzazajj` + pairing manifest `agent-standardbank` | High — desk + manifest |
| metrobank | `metrobank-agent-node` @ `bank-mbtcphmm` (SEA) | High — desk, FOUNDING |
| modhumoti | `modhumoti-agent-node` @ `bank-modbddh` (SEA) | High — desk, FOUNDING |
| fnb | `fnb-agent-node`/`fnb-bank-node` @ `korenet` ns | Medium — desk outside bank-scope corpus; BIC shared with rmb |
| absa, bidvest, capitec, discovery, grindrod, investec, ithala, mercantile, nedbank, postbank, rmb, sarb, sasfin, tymebank, ubank, zerobank, african-bank | `<slug>-agent-node` @ `bank-<bic>` per §1 | High for desk existence; BIC drift must be resolved before wiring |
| bangladesh-bank, dev-bank-maldives, bank-of-ceylon-london, global-bank-commerce | `edgeNodeId agent-<id>` declared in signed manifest; **no deployed desk** — target incomplete | Medium — manifest only |
| remaining 23 members (abn-amro, barclays, jpmorgan, rbc, idbi, hsbc, hsbc-uk, citibank, bank-of-america, bny-mellon, truist, us-bancorp, wells-fargo, hamilton-reserve, deutsche-bank, deutsche-bank-deutdeff, ing, lgt, lloyds-uk, rabobank, zurich-cantonal-bank, bni, bochk, macquarie) | **None derivable** — no manifest, no desk, no edgeNodeId | None |

## Reconciliation verdict

- **Registry → desired state:** 21/49 members (43%) have a desk; 4 more have
  manifest-declared edge ids but no deployed node; 24 have nothing.
- **Desired state → registry:** 12/32 bank desks (37.5%) are deployed for
  banks with no USETTL membership — a larger unadmitted surface than the
  member gap. The `bank-barcugkx`/`absa-uganda` desk is the highest-risk item
  (name collision with a FOUNDING-adjacent member slug).
- **Runtime truth:** the node-desk module admits only the 5 members with
  manifests on disk; `member-bank-roots.json` is a documentary roster, not
  the runtime registry.
- No single artifact reconciles the four rosters (member-bank-roots 49,
  pairing-manifests 5, desired-state desks 32+1, supernode-registry 32 nodes
  / 14 banks). Recommend: (a) admit or retire the 12 unassigned desks;
  (b) resolve the 11 BIC drifts + fnb/rmb shared BIC; (c) rename or re-key
  `absa-uganda-agent-node`/`bank-barcugkx`; (d) either produce the missing
  `usettl.json` source or downgrade `member-bank-roots.json` evidence claims.
