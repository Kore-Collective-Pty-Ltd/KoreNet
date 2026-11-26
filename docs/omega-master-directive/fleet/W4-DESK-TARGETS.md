# W4-DESK-TARGETS — desk target remediation for the 28 desk-less USETTL members

> **SUPERSEDED 2026-11-26.** The "NEEDS-OWNER-DECISION" conclusions below were
> falsified by the 2026-11-25 desk deployments documented in
> `config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml` — all 75 registry members now
> have a live ready desk (0 member gap). Retained for historical reference only.

Follow-up to `DESK-RECON.md` / `NODE-DESK-INVENTORY.md`. Read-only kubectl was
used to verify live deployment names/images; no cluster state was modified.
Only `config/desired-state/*.json` files were added/edited. No git commit made.

## Method

For each of the 28 members with no approved desk target, evidence was checked
in order: (1) signed pairing manifest (`config/usettl/pairing-manifests/`),
(2) `member-bank-roots.json` fields, (3) `config/accounts/<slug>.yaml`
(`edgeNodeId: edge-<slug>-<region>` — an edge-proxy identifier in `korenet` ns,
**not** a bank agent-node desk spec), (4) live `bank-<bic>` namespaces across
all ten `aks-korenet-banks-*` clusters via read-only kubectl, cross-checked
against `docs/mqsga/regional-fleet-inventory.json`.

**Result: 15 members had live-verified deployed desks that simply lacked
desired-state coverage → desk entries added. 13 had no derivable deployment
spec → NEEDS-OWNER-DECISION (no topology invented).**

## Members added (15)

All are single-member agent-node desks, `MinReplicas=MaxReplicas=1`,
`Required=true`, carrying the standard annotations
(`korenet.io/scale-down-requires`, `korenet.io/singleton`,
`korenet.io/approved-replicas: "1"`), `Baseline.role=bank-agent-node`,
`edgeDeployment=absent`, `observedImage=bank-agent-node:1.1.7` — each verified
live at 1/1 on 2026-11-24.

Four new manifests created (no existing manifest covered these clusters):

| Manifest (new file) | Cluster (ScopeKey) | Components added |
|---|---|---|
| `config/desired-state/cluster-eastus.banks.json` | `aks-korenet-banks-eastus` | 6 |
| `config/desired-state/cluster-canadacentral.banks.json` | `aks-korenet-banks-canadacentral` | 1 |
| `config/desired-state/cluster-ukwest.banks.json` | `aks-korenet-banks-ukwest` | 3 |
| `config/desired-state/cluster-westeurope.banks.json` | `aks-korenet-banks-westeurope` | 5 |

| Member | BIC (registry) | Deployment (verified live) | Namespace | Manifest | Notes |
|---|---|---|---|---|---|
| abn-amro (FOUNDING) | ABNANL2A | abn-amro-agent-node | bank-abnanl2a | westeurope | — |
| jpmorgan (FOUNDING) | CHASUS33 | jpmorgan-agent-node | bank-chasus33 | eastus | — |
| rbc (FOUNDING) | ROYCCAT2 | rbc-agent-node | bank-royccat2 | canadacentral | — |
| barclays (FOUNDING) | BUKBGB22 | barclays-agent-node | bank-barcgb22 | ukwest | **BIC drift**: deployed BARCGB22 ≠ registry BUKBGB22 (account profile agrees with deployed) — owner decision |
| hsbc-uk | HBUKGB4B | hsbc-uk-agent-node | bank-hbukgb4b | ukwest | distinct from member hsbc (MIDLGB22, no node) |
| lloyds-uk | LOYDGB2L | lloyds-agent-node | bank-loydgb2l | ukwest | deployed name is `lloyds-agent-node`, recorded as observed |
| citibank | CITIUS33 | citibank-ny-agent-node | bank-citius33 | eastus | deployed name `citibank-ny-*`; distinct from citibank-uganda desk |
| bank-of-america | BOFAUS3N | bank-of-america-agent-node | bank-bofaus3n | eastus | — |
| bny-mellon | IRVTUS3N | bny-mellon-agent-node | bank-irvtus3n | eastus | — |
| truist | TRUSUS33 | truist-agent-node | bank-trusus33 | eastus | — |
| wells-fargo | WFBIUS6S | wells-fargo-agent-node | bank-wfbius6s | eastus | — |
| deutsche-bank-deutdeff | DEUTDEFF | deutsche-bank-agent-node | bank-deutdeff | westeurope | name predates member split; bound by BIC DEUTDEFF — see needs-decision for `deutsche-bank` |
| ing | INGBNL2A | ing-agent-node | bank-ingbnl2a | westeurope | — |
| rabobank | RABONL2U | rabobank-agent-node | bank-rabonl2u | westeurope | — |
| zurich-cantonal-bank | ZKBKCHZZ | zurich-kantonalbank-agent-node | bank-zkbkchzz | westeurope | deployed name `zurich-kantonalbank-*` recorded as observed |

(15 rows total.)

## NEEDS-OWNER-DECISION (13)

No deployed `bank-<bic>` namespace exists on any `aks-korenet-banks-*`
cluster (verified live 2026-11-24 across eastus, canadacentral, eastasia,
australiasoutheast, japanwest, southafricanorth, southeastasia, uaenorth,
ukwest, westeurope) and no pairing manifest exists. Missing field in every
case: **a deployment spec — target cluster + `bank-<bic>` namespace +
deployment name/image**. Member registry gives only BIC/jurisdiction/pairingId;
that is not sufficient to place a desk without inventing topology.

| Member | BIC | Juris. | Exact missing field / blocker |
|---|---|---|---|
| hsbc | MIDLGB22 | GB | No `bank-midlgb22` namespace on any bank cluster; no pairing manifest; account profile absent (`hsbc.yaml` missing — only `hsbc-uk.yaml`, `hsbc-germany.yaml`). Needs owner: target cluster + onboarding evidence. |
| idbi | IBKLINBB | IN | No namespace, no manifest, no account profile. Needs owner: full onboarding spec. |
| us-bancorp | USBKUS44 | US | No `bank-usbkus44` on eastus or elsewhere; no manifest/profile. Needs owner: target cluster decision (eastus has 6 member desks but not this one). |
| hamilton-reserve | HAMRKN22 | KN | No namespace/manifest/profile. Needs owner: full onboarding spec. |
| deutsche-bank | DEUTDEDB | DE | No `bank-deutdedb` namespace. **Collision risk**: live `deutsche-bank-agent-node` @ `bank-deutdeff` was bound to member `deutsche-bank-deutdeff` (DEUTDEFF) by BIC; `config/accounts/deutsche-bank.yaml` records `swiftCode: DEUTDEFF`, suggesting profile/member conflation. Owner must decide whether DEUTDEDB gets its own node or the DEUTDEFF node is re-scoped. |
| lgt | LGTBLI22 | LI | No namespace/manifest/profile. Needs owner: full onboarding spec. |
| bni | BNINIDJA | ID | No namespace/manifest/profile. Needs owner: full onboarding spec. |
| bochk | BKCHHKHH | HK | No `bank-bkchhkhh`; eastasia hosts `bank-hsbchkhh` (HSBC HK) and `bank-bkchcnbj` (Bank of China) — neither is BOCHK. Needs owner: target cluster + onboarding spec. |
| macquarie | MACQAU2S | AU | No `bank-macqau2s`; australiasoutheast hosts ANZ/CBA/Westpac only. Needs owner: target cluster + onboarding spec. |
| bangladesh-bank | BBLBBDDH | BD | Signed pairing manifest declares `edgeNodeId: agent-bangladesh-bank` only — **no cluster, namespace, deployment name, or image**. No `bank-bblbbddh` namespace live. Missing: deployment spec. edgeNodeId is a runtime-registry identifier consumed in-memory by the node-desk module, not a deployable spec. |
| dev-bank-maldives | DMADMVMV | MV | Same — manifest-only `edgeNodeId: agent-dev-bank-maldives`; missing deployment spec. |
| bank-of-ceylon-london | BCEYGB2L | GB | Same — manifest-only `edgeNodeId: agent-bank-of-ceylon-london`; missing deployment spec. |
| global-bank-commerce | GBCLAGAG | AG | Same — manifest-only `edgeNodeId: agent-global-bank-commerce`; missing deployment spec. |

**Edge-node desk pattern check (the 4 manifest-only members):** no
`agent-<bankNodeId>` Deployment pattern exists in desired state or live — the
only edge pattern is the `korenet-edge`/`korenet-edge-bank-server`/
`korenet-edge-gateway` trio (korenet-edge chart 7.7.8, 2/2 each, present in
only the 7 SA namespaces). The `edge-<slug>-<region>` identifiers in
`config/accounts/*.yaml` are nginx proxies in the `korenet` namespace
(`deploy/staging/prod-ns-korenet.yaml`), not member desks. Nothing derivable
→ all 4 remain NEEDS-OWNER-DECISION pending a declared deployment spec.

## Untouched owner-decision items (documented, not modified)

- **12 unregistered desks** (deployed `bank-*` agent-nodes with no USETTL
  member): unchanged per DESK-RECON §3.
- **11 known BIC drifts + fnb/rmb shared-BIC collision**: unchanged.
- **New drift found by this pass**: member `barclays` registry BUKBGB22 vs
  deployed `bank-barcgb22` — now codified in the ukwest manifest with the
  drift documented in `Baseline.baselineSource`; registry correction is an
  owner decision.
- **Additional unregistered desks discovered on regional clusters** (same
  category as the 12, previously uncounted because DESK-RECON only audited
  the two manifests): `bank-tdomcatt` (TD, canadacentral), `bank-trwigb22`
  (Triodos, ukwest), `bank-cekoskbx` (CSOB SK), `bank-ubswchzh` (UBS —
  documentary founder only), `bank-bnghnl2g`, `bank-bunqnl2a`,
  `bank-flornl2a`, `bank-fvlbnl22`, `bank-nwabnl2g`, `bank-snsbnl2a`,
  `bank-trionl2u` (westeurope), `bank-bkchcnbj`, `bank-hsbchkhh` (eastasia),
  `bank-anzbau3m`, `bank-ctbaau2s`, `bank-wpacau2s` (australiasoutheast),
  `bank-botkjpjt`, `bank-mhcbjpjt`, `bank-smbcjpjt` (japanwest),
  `bank-ebilaead` (Emirates Islamic — documentary founder, uaenorth).
  None declared in desired state; admit-or-retire is an owner decision.
- Naming caveats recorded as-observed (not "fixed" — renaming live
  deployments is an owner action): `citibank-ny-agent-node`,
  `lloyds-agent-node`, `zurich-kantonalbank-agent-node`,
  `deutsche-bank-agent-node` serving member `deutsche-bank-deutdeff`.

## Verification

- `python -c json.load` over all `config/desired-state/*.json` — **9/9 OK**
  (5 pre-existing + 4 new).
- `python Scripts/verify_scale_targets.py --files <4 new manifests>` —
  replica-knob scan: 0 knobs (DSM `MinReplicas`/`MaxReplicas` keys are
  capitalized and not k8s manifest knobs); the single reported violation is
  **pre-existing and unrelated**:
  `config/runbooks/rb-payroll-vault-prefund-multi-001.yaml`
  (`dryRunByDefault=True`), untouched by this change.
- Live re-check: every added component's Deployment name, namespace, image
  (`bank-agent-node:1.1.7`) and 1/1 replica state confirmed via read-only
  `kubectl --context aks-korenet-banks-<region> get deploy` on 2026-11-24.

## Counts

| Metric | Before | After |
|---|---|---|
| USETTL members with approved desk target | 21 | **36** (21 + 15 codified) |
| Members with no desk/approved target | 28 | **13** (all NEEDS-OWNER-DECISION) |
| Bank-scope desired-state desk components | 32 (+1 fnb region node) | **47** (+15) across 6 manifests |
| Desired-state manifests | 5 | **9** |
