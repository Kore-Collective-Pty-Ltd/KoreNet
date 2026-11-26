# W6-DESK-MANIFESTS — Node Desk coverage gap closure (wave 6)

> **SUPERSEDED 2026-11-26.** "Namespace does not exist" / NEEDS-OWNER-DECISION
> conclusions below were falsified by the 2026-11-25 deployments documented in
> `config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml` — all 75 registry members now
> have a live ready desk (0 member gap). Retained for historical reference only.

Scope: the 13 USETTL members left NEEDS-OWNER-DECISION after wave-4
(`W4-DESK-TARGETS.md`) and the ~24 unregistered live bank desks flagged in
`CONSOLIDATED-GAPS.md` / `W4-DESK-TARGETS.md` §"Additional unregistered
desks". All cluster access was read-only `kubectl get` on the ten
`aks-korenet-banks-*` contexts plus `akskoreneet`; no live state was
modified. Only `config/desired-state/*.json` files were added/edited plus
this report. No git commit made.

Live re-verification date: **2026-11-24** (same day as wave-4; namespaces
and deployments re-enumerated, not assumed).

---

## 1. The 13 spec-less members — re-examination result: ALL 13 remain NEEDS-OWNER-DECISION

Evidence re-checked for every member (none yielded a deployable spec —
cluster + `bank-<bic>` namespace + deployment name/image):

| Evidence source | Result for the 13 |
|---|---|
| Live `bank-*` namespaces, all 10 `aks-korenet-banks-*` clusters (re-listed 2026-11-24) | No `bank-midlgb22`, `bank-usbkus44`, `bank-hamrkn22`, `bank-deutdedb`, `bank-lgtbli22`, `bank-bninidja`, `bank-bkchhkhh`, `bank-macqau2s`, `bank-bblbbddh`, `bank-dmadmvmv`, `bank-bceygb2l`, `bank-gbclagag`, `bank-ibklinbb` namespace exists anywhere |
| `config/usettl/pairing-manifests/` (5 JSON) + `site/usettl/banks/*/01_PAIRING_MANIFEST.pdf` (all 13 have PDF pairing manifests — extracted via pdftotext) | Every manifest declares only `edgeNodeId: agent-<slug>` + KSSCP ids — **no cluster, namespace, deployment name, or image**. edgeNodeId is a runtime-registry identifier, not a deployable spec |
| `config/accounts/<slug>.yaml` | Only `deutsche-bank.yaml` exists (and it records `swiftCode: DEUTDEFF` — the *other* member's BIC; profile/member conflation already flagged). The other 12 have no account profile |
| `config/fleet/service-inventory.option3.yaml` | No entries for any of the 13 |
| `deploy/k8s/`, helm charts, `deploy/staging/prod-ns-korenet.yaml` | No deployment spec for any of the 13 |
| `.github/agents/*bank*` | Only csob-sk / efg-lu / sgbd-bh bank agents exist — none for the 13 |
| `member-bank-roots.json` | BIC/jurisdiction/pairingId only — not a placement spec |
| **NEW this wave: korenet-ns edge-node fleet on `akskoreneet`** (see §4) | 77 `<slug>-agent-node` deployments (`bank-agent-node:1.4.0-forward-resilience`, `KORENET_EDGE_NODE_ID=agent-<slug>`) — the edge tier the pairing manifests' `edgeNodeId` refers to. **None of the 13 has a matching edge node** — except `deutsche-bank-agent-node`, whose env `KORENET_BANK_BIC=DEUTDEFF` binds it to member `deutsche-bank-deutdeff`, not `deutsche-bank` (DEUTDEDB). Same collision as the bank-deutdeff desk |

Per-member missing field (unchanged from W4, now triple-verified):

| Member | BIC | Exact missing field |
|---|---|---|
| hsbc | MIDLGB22 | target cluster + `bank-midlgb22` ns + deployment spec; no account profile (`hsbc.yaml` absent — only hsbc-uk/hsbc-germany); no korenet-ns `agent-hsbc` edge node (hsbc-hong-kong + hsbc-uk exist, distinct) |
| idbi | IBKLINBB | full onboarding spec — no profile, no site pack, no manifest, no namespace, no edge node |
| us-bancorp | USBKUS44 | target cluster decision (eastus hosts 6 member desks, not this) + deployment spec |
| hamilton-reserve | HAMRKN22 | full onboarding spec |
| deutsche-bank | DEUTDEDB | owner must decide: own `bank-deutdedb` node vs re-scope the DEUTDEFF-bound `deutsche-bank-agent-node` (both the bank-deutdeff desk AND the korenet-ns edge node carry that name with BIC DEUTDEFF) |
| lgt | LGTBLI22 | full onboarding spec |
| bni | BNINIDJA | full onboarding spec |
| bochk | BKCHHKHH | target cluster (eastasia hosts bank-of-china BKCHCNBJ + hsbc-hk HSBCHKHH — neither is BOCHK) + deployment spec |
| macquarie | MACQAU2S | target cluster (australiasoutheast hosts ANZ/CBA/Westpac only) + deployment spec |
| bangladesh-bank | BBLBBDDH | deployment spec (manifest-only `edgeNodeId: agent-bangladesh-bank`; no `agent-bangladesh-bank` edge node deployed either) |
| dev-bank-maldives | DMADMVMV | same — no edge node deployed |
| bank-of-ceylon-london | BCEYGB2L | same |
| global-bank-commerce | GBCLAGAG | same |

**No topology was invented. All 13 stay NEEDS-OWNER-DECISION.**

## 2. Unregistered live desks — admit-or-retire executed

W4's "~24" resolves on live re-verification to **23 live agent-node
deployments** plus **9 empty namespace shells**. Wave-6 action:

### Admitted — 11 desks declared in desired state (all verified live 1/1 `bank-agent-node:1.1.7`, no korenet-edge trio)

| Desk | Namespace (BIC) | Bank / evidence | Manifest |
|---|---|---|---|
| td-bank-agent-node | bank-tdomcatt (TDOMCATT) | Toronto-Dominion Bank — `config/accounts/td-bank.yaml` (TDOMCATTTOR), correspondent-index americas_north-1 | `cluster-canadacentral.banks.json` v1→v2 |
| ubs-agent-node | bank-ubswchzh (UBSWCHZH) | UBS Group AG — documentary USETTL founder (`site/usettl/banks/ubs`, `ubs-ubswchzh`), `config/accounts/ubs.yaml`, correspondent-index europe_west-4 | `cluster-westeurope.banks.json` v1→v2 |
| bank-of-china-agent-node | bank-bkchcnbj (BKCHCNBJ) | Bank of China Limited — `config/accounts/bank-of-china.yaml`, correspondent-index asia_east-2 | **new** `cluster-eastasia.banks.json` |
| hsbc-hong-kong-agent-node | bank-hsbchkhh (HSBCHKHH) | HSBC Hong Kong — correspondent-index asia_east-2; distinct from members hsbc/hsbc-uk | same |
| mufg-agent-node | bank-botkjpjt (BOTKJPJT) | MUFG Bank, Ltd. — `config/accounts/mufg.yaml`, correspondent-index asia_east-2 | **new** `cluster-japanwest.banks.json` |
| mizuho-agent-node | bank-mhcbjpjt (MHCBJPJT) | Mizuho Financial Group — `config/accounts/mizuho.yaml`, correspondent-index asia_east-1 | same |
| smbc-agent-node | bank-smbcjpjt (SMBCJPJT) | Sumitomo Mitsui Banking Corporation — correspondent-index asia_east-1 | same |
| anz-agent-node | bank-anzbau3m (ANZBAU3M) | ANZ — `config/accounts/anz.yaml`, correspondent-index oceania | **new** `cluster-australiasoutheast.banks.json` |
| commonwealth-bank-agent-node | bank-ctbaau2s (CTBAAU2S) | Commonwealth Bank of Australia — `config/accounts/commonwealth.yaml`, correspondent-index oceania | same |
| westpac-agent-node | bank-wpacau2s (WPACAU2S) | Westpac Banking Corporation — correspondent-index oceania | same |
| emirates-nbd-agent-node | bank-ebilaead (EBILAEAD) | Emirates NBD Bank — `config/accounts/emirates-nbd.yaml`, correspondent-index middle_east-1. **W4 mislabel corrected**: deployment name + BIC are Emirates NBD, not "Emirates Islamic" (emirates-islamic is a separate bank with its own korenet-ns node and `deploy/k8s/emirates-islamic-integration`) | **new** `cluster-uaenorth.banks.json` |

Each entry follows the exact wave-4 pattern: `MinReplicas=MaxReplicas=1`,
`Required=true`, the three standard annotations
(`korenet.io/scale-down-requires: authenticated-human-instruction`,
`korenet.io/singleton`, `korenet.io/approved-replicas: "1"`),
`Baseline.role=bank-agent-node`, `edgeDeployment=absent`,
`observedImage=bank-agent-node:1.1.7`, and a `baselineSource` citing the
live-inventory evidence + explicit "NO USETTL member — membership remains
an owner decision". USETTL membership for all 11 remains an owner
decision — admitting the *desk* does not admit the *member*.

Already declared before wave-6 (unchanged): the 11 unregistered SA desks
in `cluster-sa-southafricanorth.banks.json` (uganda×6, eml-mutual, sbsw,
standardchartered, stanlib, charles-schwab-ny) and `bdo-agent-node` in
`cluster-sea-southeastasia.banks.json`.

### Retired / empty — 9 namespace shells, zero workloads (documented, not declared)

Verified via `kubectl get deploy,sts,rs,po,svc,cm,cronjob` — each
namespace contains only `kube-root-ca.crt` (~185d old) and nothing else:

- `bank-trwigb22` (Triodos, ukwest) — empty shell
- `bank-bnghnl2g`, `bank-bunqnl2a`, `bank-flornl2a`, `bank-fvlbnl22`,
  `bank-nwabnl2g`, `bank-snsbnl2a`, `bank-trionl2u` (westeurope) — empty
  shells
- `bank-cekoskbx` (westeurope) — **not a desk**: holds only a suspended
  `csob-sk-statement-collector` CronJob (69d, `Suspend=True`) +
  `csob-sk-network-contract` ConfigMap — a CSOB SK rail artifact

W4 counted these as "live desks"; they are namespace residue. Recorded in
the westeurope/ukwest manifest `Baseline.source` + ukwest `Amendments`.
Namespace deletion is an owner action — nothing was deleted.

### Ambiguous → NEEDS-OWNER-DECISION

- **`fnb-agent-node` @ `bank-firnzajj`** (live 1/1, `bank-agent-node:1.1.7`):
  member fnb's approved desk is the `korenet`-ns trio; this second live
  deployment shares the rmb namespace. Possible leftover/duplicate —
  declaring it would create a second fnb target. Left undeclared, flagged
  for owner.
- USETTL membership for all 11 admitted desks (above).

## 3. New finding — korenet-ns edge-node fleet on akskoreneet (uncovered surface)

`kubectl -n korenet get deploy` on `akskoreneet`: **723 deployments**,
of which **77 are `<slug>-agent-node`** on `bank-agent-node:1.4.0-forward-resilience`
(1/1 each) carrying `KORENET_EDGE_NODE_ID=agent-<slug>`,
`KORENET_EDGE_REGION`, `KORENET_BANK_BIC`, `KORENET_BANK_NAME` and a
mounted `KORENET_PAIRING_MANIFEST` — i.e. the edge-node tier the
pairing manifests' `edgeNodeId: agent-<bankNodeId>` vocabulary refers to.

**No desired-state manifest covers this surface**:
`cluster-akskoreneet.korenet.json` (ScopeKey `akskoreneet`) asserts only
8 components in `default` ns; the `korenet` ns on akskoreneet has no
manifest at all (the 237-component `cluster-sa-southafricanorth.korenet.json`
covers `korenet` ns on the *banks* cluster, not akskoreneet).

The 77 include member-bound nodes (abn-amro, barclays, jpmorgan, rbc,
hsbc-uk, lloyds, ing, rabobank, zurich-kantonalbank, citibank-ny,
bank-of-america, bny-mellon, truist, wells-fargo, td-bank…) **and**
non-member banks (mashreq, mcb-mauritius, national-bank-canada, cibc,
clearstream, euroclear, rbz, fnb-botswana, fnb-namibia, bai-angola,
bim-mozambique, bml-maldives, ecobank-togo, stanbic-zambia, sgbd, csob-sk,
efg, emirates-islamic…). Determining the correct manifest scope
(Region vs Bank), Required flags and member binding for ~77 nodes is a
descope decision — flagged NEEDS-OWNER-DECISION rather than mass-admitted.
This fleet may also be the intended home for the 4 manifest-only members'
`edgeNodeId`s — none of `agent-bangladesh-bank`, `agent-dev-bank-maldives`,
`agent-bank-of-ceylon-london`, `agent-global-bank-commerce` is deployed
today, so those members still lack even an edge node.

## 4. Counts

| Metric | Before (post-W4) | After (W6) |
|---|---|---|
| USETTL members with approved desk target | 36/49 | **36/49** (unchanged — the 11 admits are non-members) |
| Members NEEDS-OWNER-DECISION | 13 | **13** (all re-verified, evidence documented §1) |
| Bank-scope `bank-agent-node` components in desired state | 47 (+1 fnb korenet-ns) | **58** (+11) across 10 manifests |
| Desired-state manifests | 9 | **13** (4 new regional banks manifests) |
| Unregistered live bank-<bic> desks declared | 12 (11 SA + bdo) | **23** (all live ones now declared) |
| Unregistered namespace shells documented | — | 9 (8 empty + cekoskbx CSOB artifact) |
| Live bank-<bic> agent-node deployments covered | 46/47* | **58/59** (*the 59th = fnb-agent-node@bank-firnzajj duplicate, flagged) |

## Files changed

- `config/desired-state/cluster-canadacentral.banks.json` — v1→v2, +td-bank-agent-node
- `config/desired-state/cluster-westeurope.banks.json` — v1→v2, +ubs-agent-node, baseline re-verified
- `config/desired-state/cluster-ukwest.banks.json` — v1→v2, amendment: bank-trwigb22 verified empty
- `config/desired-state/cluster-eastasia.banks.json` — NEW (2 desks)
- `config/desired-state/cluster-japanwest.banks.json` — NEW (3 desks)
- `config/desired-state/cluster-australiasoutheast.banks.json` — NEW (3 desks)
- `config/desired-state/cluster-uaenorth.banks.json` — NEW (1 desk)
- `docs/omega-master-directive/fleet/W6-DESK-MANIFESTS.md` — this report

## Verification

- `python -c json.load` over all 13 `config/desired-state/*.json` — **13/13 OK**
- `python Scripts/verify_scale_targets.py --files <6 touched manifests>` —
  0 replica knobs in touched files; the single reported violation is the
  **pre-existing unrelated** `config/runbooks/rb-payroll-vault-prefund-multi-001.yaml`
  `dryRunByDefault=True` (same as wave-4; untouched)
- Live re-check 2026-11-24: every admitted component's Deployment name,
  namespace, image (`bank-agent-node:1.1.7`) and 1/1 state confirmed via
  read-only `kubectl --context aks-korenet-banks-<region> get deploy`;
  every "empty shell" namespace confirmed workload-free via
  `get deploy,sts,rs,po,svc,cm,cronjob`

## Owner decisions required (unchanged + new)

1. The 13 spec-less members — need a declared deployment spec (cluster +
   namespace + deployment/image) or an explicit retirement decision.
2. USETTL membership for the 11 newly declared non-member desks.
3. Retire or repurpose the 9 empty `bank-*` namespace shells.
4. `fnb-agent-node` @ `bank-firnzajj` — duplicate of the member's
   korenet-ns desk; keep, re-scope, or retire.
5. **NEW**: the 77-node `korenet`-ns edge fleet on `akskoreneet`
   (`bank-agent-node:1.4.0-forward-resilience`) has no desired-state
   coverage at all — needs a manifest scope decision and member-binding
   pass (also the likely future home of the 4 manifest-only members'
   `edgeNodeId`s).
6. Standing: 12 desk↔member mismatches, 11 BIC drifts + fnb/rmb shared
   BIC, barclays BUKBGB22↔BARCGB22 drift — untouched per instructions.
