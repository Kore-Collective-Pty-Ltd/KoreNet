# Node Desk Inventory - USETTL Member Bank Desks

**Generated:** 2026-11-25 (observation time 2026-11-25T18:38Z UTC)
**Directive-required inventory** of every bank agent-node desk declared in the Desired State Manifest (DSM) corpus, reconciled against the USETTL member registry.

> **Registry version notice:** the task brief cites 49 USETTL members. At generation time `config/usettl/member-bank-roots.json` contains **75 members** - the file was modified in the working tree during this session (uncommitted; mtime 2026-11-25 ~20:45 local) with corrected BICs and ~26 added members. This inventory reconciles against the **current working-tree registry (75 members)** and flags every consequence. Earlier manifest `Baseline`/`note` text still references the pre-correction registry.

## Sources

- `config/usettl/member-bank-roots.json` - member registry (`generatedFrom: usettl.json members (signed-manifest only)`); **75 members** at observation time.
- `config/desired-state/cluster-*.json` - DSM manifests; desks declared as `*-agent-node` Deployments in `bank-<bic>` namespaces (plus `fnb-agent-node` in the `korenet` namespace).
- `config/scale-control/instructions/` - durable human scale-down instructions (`sdi-*`); checked for active overrides.
- Manifest `Amendments` arrays - record the 13 desks added in the first 2026-11-25 wave (`Devin-DSM-member-coverage` + `Devin-RTN-global-desks`); the full wave-1..3 deployment totalled **33 desks** across 10 regional clusters per `config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml` (see Post-wave update).

## Legend / reading rules

- **Approved target** = `MinReplicas` (the floor the DSM asserts). **Effective target** = approved target adjusted only by an in-force authenticated human scale-down instruction (`sdi-*`). No `sdi-*` instruction is in force (`config/scale-control/instructions/` contains only `schema.json` and the `SCALE-EXAMPLE-001` placeholder example), so effective = approved on every row.
- **Actual ready capacity = UNVERIFIED** on every row - this inventory was produced from repository manifests only; no cluster access was available at observation time. Ready replica counts must not be inferred from this document.
- **Member bank / BIC**: bound by namespace BIC (`bank-<bic>`) where it matches a registry BIC; where the deployed slug is a stale/typo BIC, bound by desk-name/member-nodeId correspondence and marked **BIC DRIFT**. `registry-bound` vs explicit `korenet.io/membership` metadata: the metadata key exists only on the 13 desks added 2026-11-25 (`ADMITTED`); older desks show `-`.
- **Floor-basis** = `korenet.io/floor-basis` metadata where present; `-` where absent (singleton desks carry only `korenet.io/singleton`: "documented-single-instance-target; uplift requires authorised owner decision").
- **Recovery status** summarises `Baseline.note` / `Baseline.baselineSource` flags (W6-DESK-RECON, NEEDS-OWNER-DECISION, BIC drift/conflict). `-` = no flag recorded in the manifest.
- All 92 desks are `Required: true`; every desk carries `korenet.io/scale-down-requires: authenticated-human-instruction`.

## Desk inventory (92 desks)

| # | Desk (Deployment) | Namespace | Cluster manifest (ManifestId / ScopeKey) | Member bank / BIC | Approved target (MinReplicas) | Effective target | Required | Membership | Floor-basis | Observed at (UTC) | Active human override | Recovery status | Ready capacity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | anz-agent-node | bank-anzbau3m | dsm-bank-australiasoutheast-v1 / aks-korenet-banks-australiasoutheast | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 2 | commonwealth-bank-agent-node | bank-ctbaau2s | dsm-bank-australiasoutheast-v1 / aks-korenet-banks-australiasoutheast | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 3 | westpac-agent-node | bank-wpacau2s | dsm-bank-australiasoutheast-v1 / aks-korenet-banks-australiasoutheast | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 4 | macquarie-agent-node | bank-macqau2s | dsm-bank-australiasoutheast-v1 / aks-korenet-banks-australiasoutheast | macquarie (MACQAU2S, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25 | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 5 | rbc-agent-node | bank-royccat2 | dsm-bank-canadacentral-v1 / aks-korenet-banks-canadacentral | rbc (ROYCCAT2, FOUNDING) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 6 | td-bank-agent-node | bank-tdomcatt | dsm-bank-canadacentral-v1 / aks-korenet-banks-canadacentral | td-bank (TDOMUS33 ADMITTED, deployed slug TDOMCATT - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 7 | bank-of-china-agent-node | bank-bkchcnbj | dsm-bank-eastasia-v1 / aks-korenet-banks-eastasia | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 8 | hsbc-hong-kong-agent-node | bank-hsbchkhh | dsm-bank-eastasia-v1 / aks-korenet-banks-eastasia | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 9 | bochk-agent-node | bank-bkchhkhh | dsm-bank-eastasia-v1 / aks-korenet-banks-eastasia | bochk (BKCHHKHH, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25 | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 10 | jpmorgan-agent-node | bank-chasus33 | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | jpmorgan (CHASUS33, FOUNDING) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 11 | citibank-ny-agent-node | bank-citius33 | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | citibank (CITIUS33, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 12 | bank-of-america-agent-node | bank-bofaus3n | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | bank-of-america (BOFAUS3N, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 13 | bny-mellon-agent-node | bank-irvtus3n | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | bny-mellon (IRVTUS3N, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 14 | truist-agent-node | bank-trusus33 | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | truist (TRUSUS33, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 15 | wells-fargo-agent-node | bank-wfbius6s | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | wells-fargo (WFBIUS6S, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 16 | us-bancorp-agent-node | bank-usbkus44 | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | us-bancorp (USBKUS44, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25 | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 17 | global-bank-commerce-agent-node | bank-gbclagag | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | global-bank-commerce (GBCLAGAG, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25; regional placement assumption noted in baseline | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 18 | hamilton-reserve-agent-node | bank-hamrkn22 | dsm-bank-eastus-v1 / aks-korenet-banks-eastus | hamilton-reserve (HAMRKN22, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25; regional placement assumption noted in baseline | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 19 | mufg-agent-node | bank-botkjpjt | dsm-bank-japanwest-v1 / aks-korenet-banks-japanwest | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 20 | mizuho-agent-node | bank-mhcbjpjt | dsm-bank-japanwest-v1 / aks-korenet-banks-japanwest | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 21 | smbc-agent-node | bank-smbcjpjt | dsm-bank-japanwest-v1 / aks-korenet-banks-japanwest | smbc (SMBCJPJT, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 22 | absa-agent-node | bank-absazajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | absa (ABSAZAJJ, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 23 | african-bank-agent-node | bank-afrczajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | african-bank (AFRIZA21 ADMITTED, deployed slug AFRCZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 24 | absa-uganda-agent-node | bank-barcugkx | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | absa-uganda (BARCUGKX, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 25 | bidvest-agent-node | bank-bidbzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | bidvest (BIDBZAJJ, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 26 | capitec-agent-node | bank-cablzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | capitec (CABLZAJJ, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 27 | tymebank-agent-node | bank-cbzazajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | tymebank (TYMEZAJ1 ADMITTED, deployed slug CBZAZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 28 | citibank-uganda-agent-node | bank-citiugka | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 29 | dfcu-uganda-agent-node | bank-dfcuugka | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 30 | discovery-agent-node | bank-disczajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | discovery (DISCZAJ2 ADMITTED, deployed slug DISCZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 31 | eml-mutual-agent-node | bank-emlmzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 32 | equity-uganda-agent-node | bank-eqblugka | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 33 | rmb-agent-node | bank-firnzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | fnb (FIRNZAJJ, ADMITTED), rmb (FIRNZAJJ, ADMITTED) - SHARED BIC | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 34 | grindrod-agent-node | bank-gridzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | grindrod (GRIDZAJ1 ADMITTED, deployed slug GRIDZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 35 | ithala-agent-node | bank-ithlzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | ithala (ITHAZAJJ ADMITTED, deployed slug ITHLZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 36 | investec-agent-node | bank-iveszajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | investec (IVESZAJJ, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 37 | mercantile-agent-node | bank-lisazajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | mercantile (LISAZAJJ, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 38 | nedbank-agent-node | bank-nedszajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | nedbank (NEDSZAJJ, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 39 | postbank-agent-node | bank-posczajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | postbank (SBZAZAJP ADMITTED, deployed slug POSCZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 40 | sarb-agent-node | bank-sarbzajp | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | sarb (SRBPZAJP ADMITTED, deployed slug SARBZAJP - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 41 | sasfin-agent-node | bank-sasfzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | sasfin (SASFZAJ1 ADMITTED, deployed slug SASFZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 42 | stanbic-uganda-agent-node | bank-sbicugkx | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | stanbic-uganda (SBICUGKX, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 43 | sbsw-agent-node | bank-sbswszmb | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 44 | standardbank-agent-node | bank-sbzazajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | standardbank (SBZAZAJJ, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 45 | standardchartered-agent-node | bank-scblzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 46 | stanlib-agent-node | bank-slibzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 47 | ubank-agent-node | bank-ubanzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | ubank (UBANZAJ1 ADMITTED, deployed slug UBANZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 48 | bank-of-uganda-agent-node | bank-ugbaugka | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | bank-of-uganda (UGBAUGKA, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 49 | zerobank-agent-node | bank-zermzajj | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | zerobank (ZERBZAJJ ADMITTED, deployed slug ZERMZAJJ - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - deployed slug vs corrected registry BIC | **UNVERIFIED** |
| 50 | charles-schwab-ny-agent-node | bank-cschus6s | dsm-bank-sa-southafricanorth-v1 / aks-korenet-banks-southafricanorth | charles-schwab (CSCHUS6S, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 51 | fnb-agent-node | korenet | dsm-region-sa-southafricanorth-korenet-v1 / aks-korenet-banks-southafricanorth/korenet | UNRESOLVED - fnb or rmb (shared BIC FIRNZAJJ; NEEDS-OWNER-DECISION) | 2 | 2 | true | - | redundancy-floor-2; MaxReplicas headroom preserved for burst | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 52 | bdo-agent-node | bank-bnorphmm | dsm-bank-sea-southeastasia-v1 / aks-korenet-banks-southeastasia | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | NEEDS-OWNER-DECISION | **UNVERIFIED** |
| 53 | metrobank-agent-node | bank-mbtcphmm | dsm-bank-sea-southeastasia-v1 / aks-korenet-banks-southeastasia | metrobank (MBTCPHMM, FOUNDING) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 54 | modhumoti-agent-node | bank-modbddh | dsm-bank-sea-southeastasia-v1 / aks-korenet-banks-southeastasia | modhumoti (MODHBDDH FOUNDING, deployed slug MODBDDH - BIC DRIFT) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | flagged - namespace typo (owner action) | **UNVERIFIED** |
| 55 | bangladesh-bank-agent-node | bank-bblbbddh | dsm-bank-sea-southeastasia-v1 / aks-korenet-banks-southeastasia | bangladesh-bank (BBLBBDDH, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25 | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 56 | dev-bank-maldives-agent-node | bank-dmadmvmv | dsm-bank-sea-southeastasia-v1 / aks-korenet-banks-southeastasia | dev-bank-maldives (DMADMVMV, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25; regional placement assumption noted in baseline | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 57 | idbi-agent-node | bank-ibklinbb | dsm-bank-sea-southeastasia-v1 / aks-korenet-banks-southeastasia | idbi (IBKLINBB, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25; regional placement assumption noted in baseline | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 58 | bni-agent-node | bank-bninidja | dsm-bank-sea-southeastasia-v1 / aks-korenet-banks-southeastasia | bni (BNINIDJA, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25; BIC conflict noted in baseline | 2026-11-25T18:38Z | none | BIC conflict - owner to confirm member binding | **UNVERIFIED** |
| 59 | emirates-nbd-agent-node | bank-ebilaead | dsm-bank-uaenorth-v1 / aks-korenet-banks-uaenorth | emirates-nbd (EBILAEAD, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 60 | barclays-agent-node | bank-barcgb22 | dsm-bank-ukwest-v1 / aks-korenet-banks-ukwest | barclays (BARCGB22, FOUNDING) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | BIC drift - owner decision | **UNVERIFIED** |
| 61 | hsbc-uk-agent-node | bank-hbukgb4b | dsm-bank-ukwest-v1 / aks-korenet-banks-ukwest | hsbc-uk (HBUKGB4B, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 62 | lloyds-agent-node | bank-loydgb2l | dsm-bank-ukwest-v1 / aks-korenet-banks-ukwest | lloyds-uk (LOYDGB2L, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 63 | hsbc-agent-node | bank-midlgb22 | dsm-bank-ukwest-v1 / aks-korenet-banks-ukwest | hsbc (MIDLGB22, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25 | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 64 | bank-of-ceylon-london-agent-node | bank-bceygb2l | dsm-bank-ukwest-v1 / aks-korenet-banks-ukwest | bank-of-ceylon-london (BCEYGB2L, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25 | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 65 | abn-amro-agent-node | bank-abnanl2a | dsm-bank-westeurope-v1 / aks-korenet-banks-westeurope | abn-amro (ABNANL2A, FOUNDING) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 66 | deutsche-bank-agent-node | bank-deutdeff | dsm-bank-westeurope-v1 / aks-korenet-banks-westeurope | deutsche-bank-deutdeff (DEUTDEFF, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 67 | ing-agent-node | bank-ingbnl2a | dsm-bank-westeurope-v1 / aks-korenet-banks-westeurope | ing (INGBNL2A, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 68 | rabobank-agent-node | bank-rabonl2u | dsm-bank-westeurope-v1 / aks-korenet-banks-westeurope | rabobank (RABONL2U, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 69 | zurich-kantonalbank-agent-node | bank-zkbkchzz | dsm-bank-westeurope-v1 / aks-korenet-banks-westeurope | zurich-cantonal-bank (ZKBKCHZZ, ADMITTED) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 70 | ubs-agent-node | bank-ubswchzh | dsm-bank-westeurope-v1 / aks-korenet-banks-westeurope | - no USETTL member (discovery issue) | 1 | 1 | true | - | - | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 71 | deutsche-bank-deutdedb-agent-node | bank-deutdedb | dsm-bank-westeurope-v1 / aks-korenet-banks-westeurope | deutsche-bank (DEUTDEDB, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25 | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |
| 72 | lgt-agent-node | bank-lgtbli22 | dsm-bank-westeurope-v1 / aks-korenet-banks-westeurope | lgt (LGTBLI22, ADMITTED) | 1 | 1 | true | ADMITTED | single agent node per USETTL member; registry member without prior DSM coverage — added 2026-11-25; regional placement assumption noted in baseline | 2026-11-25T18:38Z | none | - | **UNVERIFIED** |

## Desks declared in DSM with no registry member (discovery issues)

> **RESOLVED 2026-12-07 (owner admission):** all 16 desks now bind to registered members — 15 members admitted to `config/usettl/member-bank-roots.json` (`evidence: owner-admission-2026-12-07`), plus `sbs-eswatini` (SBSWSZMB = SBS Bank Eswatini, formerly Swaziland Building Society — a distinct institution from standard-bank-eswatini SBICSZMX per `RB-ACTIVATE-SBSWSZMB-001`, not the Standard Bank slug first assumed). Registry is now 91 members; every deployed desk resolves to a member. The table below is retained as the dated observation record.

16 desks have no corresponding USETTL member under the current 75-member registry (by BIC or desk-name binding). Per W6-DESK-RECON notes these are live-verified deployed desks awaiting an owner decision: admit a USETTL member or retire the desk; no automatic name-binding.

| Desk | Namespace | Cluster | BIC slug | Flag |
|---|---|---|---|---|
| anz-agent-node | bank-anzbau3m | dsm-bank-australiasoutheast-v1 | ANZBAU3M - ANZ (Australia) | admitted as unregistered desk (manifest amendment) |
| commonwealth-bank-agent-node | bank-ctbaau2s | dsm-bank-australiasoutheast-v1 | CTBAAU2S - Commonwealth Bank (Australia) | admitted as unregistered desk (manifest amendment) |
| westpac-agent-node | bank-wpacau2s | dsm-bank-australiasoutheast-v1 | WPACAU2S - Westpac (Australia) | admitted as unregistered desk (manifest amendment) |
| bank-of-china-agent-node | bank-bkchcnbj | dsm-bank-eastasia-v1 | BKCHCNBJ - Bank of China | admitted as unregistered desk (manifest amendment) |
| hsbc-hong-kong-agent-node | bank-hsbchkhh | dsm-bank-eastasia-v1 | HSBCHKHH - HSBC Hong Kong | admitted as unregistered desk (manifest amendment) |
| mufg-agent-node | bank-botkjpjt | dsm-bank-japanwest-v1 | BOTKJPJT - MUFG (Japan) | admitted as unregistered desk (manifest amendment) |
| mizuho-agent-node | bank-mhcbjpjt | dsm-bank-japanwest-v1 | MHCBJPJT - Mizuho (Japan) | admitted as unregistered desk (manifest amendment) |
| citibank-uganda-agent-node | bank-citiugka | dsm-bank-sa-southafricanorth-v1 | CITIUGKA - Citibank Uganda | NEEDS-OWNER-DECISION |
| dfcu-uganda-agent-node | bank-dfcuugka | dsm-bank-sa-southafricanorth-v1 | DFCUUGKA - DFCU Uganda | NEEDS-OWNER-DECISION |
| eml-mutual-agent-node | bank-emlmzajj | dsm-bank-sa-southafricanorth-v1 | EMLMZAJJ - EML Mutual | NEEDS-OWNER-DECISION |
| equity-uganda-agent-node | bank-eqblugka | dsm-bank-sa-southafricanorth-v1 | EQBLUGKA - Equity Uganda | NEEDS-OWNER-DECISION |
| sbsw-agent-node | bank-sbswszmb | dsm-bank-sa-southafricanorth-v1 | SBSWSZMB - Standard Bank Eswatini (SBSW) | NEEDS-OWNER-DECISION |
| standardchartered-agent-node | bank-scblzajj | dsm-bank-sa-southafricanorth-v1 | SCBLZAJJ - Standard Chartered | NEEDS-OWNER-DECISION |
| stanlib-agent-node | bank-slibzajj | dsm-bank-sa-southafricanorth-v1 | SLIBZAJJ - Stanlib | NEEDS-OWNER-DECISION |
| bdo-agent-node | bank-bnorphmm | dsm-bank-sea-southeastasia-v1 | BNORPHMM - BDO Unibank (Philippines) | NEEDS-OWNER-DECISION |
| ubs-agent-node | bank-ubswchzh | dsm-bank-westeurope-v1 | UBSWCHZH - UBS Group AG | admitted as unregistered desk (manifest amendment) |

`fnb-agent-node` (namespace `korenet`, `dsm-region-sa-southafricanorth-korenet-v1`) is additionally **UNRESOLVED** rather than unregistered: members `fnb` and `rmb` share BIC FIRNZAJJ; owner must confirm which member the desk serves. See BIC conflicts below.

> **RESOLVED 2026-12-07 (owner instruction):** desk-name binding — `fnb-agent-node` serves member `fnb`, `rmb-agent-node` serves member `rmb`. FIRNZAJJ is the real-world FirstRand group BIC shared by both subsidiaries; DSM notes updated accordingly.

## Registry members with no desk

> **Superseded 2026-11-26:** the 19-member gap below was closed by the wave-3 desk deployment (`RB-RTN-GLOBAL-DESKS-001.yaml`); all 75 registry members now have a live ready desk (0 gap). The table is retained as the dated observation record.

Under the current 75-member registry, **19 members had no declared agent-node desk at observation time** (the +13 of 2026-11-25 closed the pre-expansion gap, but the registry itself grew by ~26 members in the same working-tree change; new members have pairing manifests but no desks yet):

| Member | Registry BIC | Membership |
|---|---|---|
| adcb | ADCBAEAA | ADMITTED |
| boj | BOJPJPJT | ADMITTED |
| capital-one | HIBKUS44 | ADMITTED |
| central-bank-eswatini | SWAZSZMB | ADMITTED |
| central-bank-oman | CBOMOMRU | ADMITTED |
| central-bank-uae | CBAUAEAA | ADMITTED |
| clearbank-europe | CLRBNL2A | ADMITTED |
| de-nederlandse-bank | FLORNL2A | ADMITTED |
| deutsche-bundesbank | MARKDEFF | ADMITTED |
| ecb | ECBFDEFF | ADMITTED |
| federal-reserve | FRNYUS33 | ADMITTED |
| first-abu-dhabi | NBADOMAS | ADMITTED |
| goldman-sachs | GSLTUS33 | ADMITTED |
| morgan-stanley | MSBKUS5W | ADMITTED |
| pnc | PNCCUS33 | ADMITTED |
| revolut | REVONL22 | ADMITTED |
| sohar-international | BSOTOMRU | ADMITTED |
| standard-bank-eswatini | SBICSZMX | ADMITTED |
| state-street | SBOSUS33 | ADMITTED |

Flagged bindings (desk exists, member link needs owner decision):

| Member | Registry BIC | Desk situation |
|---|---|---|
| barclays (FOUNDING) | BARCGB22 | RESOLVED by registry correction - registry now records BARCGB22, matching `barclays-agent-node` @ `bank-barcgb22`. (Previously drifted vs BUKBGB22; pairingId still `BAP-BUKBGB22-...` - stale pairing id.) |
| modhumoti (FOUNDING) | MODHBDDH | Desk `modhumoti-agent-node` @ `bank-modbddh` - namespace slug is a live-verified typo (missing H); BIC consistent. Renaming the live namespace is an owner action. |
| fnb (ADMITTED) | FIRNZAJJ | **Unresolved** - shares BIC FIRNZAJJ with member `rmb`. `fnb-agent-node` @ `korenet` ns (2 replicas, floor-basis "redundancy-floor-2") and `rmb-agent-node` @ `bank-firnzajj` (1 replica) both carry NEEDS-OWNER-DECISION notes; owner to confirm desk-to-member mapping. |
| rmb (ADMITTED) | FIRNZAJJ | **Unresolved** - same shared-BIC ambiguity as `fnb` (see above). |
| td-bank (ADMITTED) | TDOMUS33 | Desk `td-bank-agent-node` @ `bank-tdomcatt` (Toronto-Dominion) - name-bound; BIC slug TDOMCATT vs registry TDOMUS33 = BIC drift / possible distinct entity; owner to confirm. |

SA-cluster BIC drift (deployed `bank-*` slugs predate the registry BIC correction; bound by member name, all flagged): african-bank AFRCZAJJ->AFRIZA21, tymebank CBZAZAJJ->TYMEZAJ1, discovery DISCZAJJ->DISCZAJ2, grindrod GRIDZAJJ->GRIDZAJ1, ithala ITHLZAJJ->ITHAZAJJ, postbank POSCZAJJ->SBZAZAJP, sarb SARBZAJP->SRBPZAJP, sasfin SASFZAJJ->SASFZAJ1, ubank UBANZAJJ->UBANZAJ1, zerobank ZERMZAJJ->ZERBZAJJ.

## Reconciliation summary

- **Registry members:** 75 (`member-bank-roots.json`, working tree at observation time).
- **DSM agent-node desks:** 72 Deployments across 11 cluster manifests at observation time (10 `*.banks.json` + `cluster-sa-southafricanorth.korenet.json`); **92 bank-agent-node Deployments after waves 1-3, + `fnb-agent-node` = 93 live desks** (see Post-wave update).
- **Desks bound to registry members:** 56 at observation time (by BIC match or name-binding; 12 carry BIC-drift flags); **all 75 registry members covered by 2026-11-26**.
- **Desks with no registry member:** 16 (discovery issues / admitted unregistered desks) - unchanged by wave-3.
- **Unresolved member binding:** `fnb-agent-node` @ `korenet` covers the fnb/rmb shared-BIC pair ambiguously.
- **Members without any desk:** 19 at observation time - **0 as of 2026-11-26** (wave-3 closed the gap; see Post-wave update). At observation time the list was dominated by members added in the same uncommitted registry expansion (adcb, boj, capital-one, central banks, ecb, federal-reserve, goldman-sachs, morgan-stanley, pnc, revolut, sohar-international, standard-bank-eswatini, state-street, clearbank-europe, de-nederlandse-bank, deutsche-bundesbank, first-abu-dhabi, central-bank-eswatini/-oman/-uae).
- **The 13 desks added 2026-11-25** (per `Amendments` entries `Devin-DSM-member-coverage` + `Devin-RTN-global-desks`, `Required` flipped false->true after live verification): macquarie, bochk, us-bancorp, global-bank-commerce, hamilton-reserve, bangladesh-bank, dev-bank-maldives, idbi, bni, hsbc, bank-of-ceylon-london, deutsche-bank-deutdedb, lgt - each carries `korenet.io/membership: ADMITTED`, `korenet.io/floor-basis: single agent node per USETTL member; registry member without prior DSM coverage - added 2026-11-25`, approved/effective target 1/1.
- **Active human overrides (`sdi-*`):** none in force.

## BIC conflicts noted

1. **fnb / rmb - shared FIRNZAJJ (UNRESOLVED)**: both members record the FirstRand group BIC FIRNZAJJ (`config/accounts/fnb.yaml`, `config/accounts/rmb.yaml`). Two desks exist - `fnb-agent-node` @ `korenet` (2 replicas) and `rmb-agent-node` @ `bank-firnzajj` (1 replica) - and the desk-to-member mapping is NEEDS-OWNER-DECISION on both.
2. **bni - BNINIDJA vs BRINIDJA**: registry member `bni` / pairing `BAP-BNINIDJA-KORE-ID-001` use BNINIDJA (PT Bank Negara Indonesia); BRINIDJA (PT Bank Rakyat Indonesia / BRI) also appears in repo correspondents. Desk `bni-agent-node` @ `bank-bninidja` follows the registry BIC; owner to confirm member binding (baseline flag stands).
3. **barclays - RESOLVED in registry, stale pairingId**: registry BIC is now BARCGB22 matching `bank-barcgb22`; the old registry value BUKBGB22 survives only in pairingId `BAP-BUKBGB22-KORE-ESC-USD-001`.
4. **Registry BIC correction wave (new)**: ~11 deployed SA-cluster desk namespaces carry pre-correction BIC slugs that no longer match the corrected registry BICs (see drift list above); plus `td-bank` TDOMCATT vs TDOMUS33 and `modhumoti` MODBDDH namespace typo. Desks were not renamed; binding is by member identity.
5. **Additional flagged**: `absa-uganda` desk (BARCUGKX) now HAS a registry member (`absa-uganda`, admitted in the same expansion) - its NEEDS-OWNER-DECISION note is stale relative to the new registry; `sbsw` (SBSWSZMB) remains distinct from members `central-bank-eswatini` (SWAZSZMB) and `standard-bank-eswatini` (SBICSZMX).

## Post-wave update (2026-11-26)

Verified state after waves 1-3 of the global desk deployment (`config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml`; deployer `Scripts/deploy_global_rtn_desks.py`):

- **Coverage closed:** all **75** USETTL registry members now have a live ready `bank-agent-node` desk - the member-gap count is **0** (was 19 at observation time).
- **Desk count:** **92** `bank-agent-node` Deployments across the DSM `cluster-*.banks.json` manifests, **+ `fnb-agent-node` in the `korenet` namespace = 93 live desks**. **16 desks remain unregistered** (no USETTL member) - the discovery-issue set above is unchanged and still awaits owner admit/retire decisions.
- **Wave-3 deployment:** **33 desks** were deployed 2026-11-25 by `Scripts/deploy_global_rtn_desks.py` across **10 regional `aks-korenet-banks-*` clusters**; all run `bank-agent-node:1.1.7` except `standard-bank-eswatini` on `1.2.0-bankidfilter` per `RB-ONBOARD-SBICSZMX-001`. **112/112** DSM Deployment components report ready.
- **Capacity action:** wave-3 added an eastus AKS node pool `desks` (Standard_D2s_v6) after `nodepool1` hit the max-pods=30 ceiling.
- **Duplicate-prone members intentionally excluded:** 11 registry-BIC namespaces were created then deleted during wave-3 (competing consumers on the same subscriptions); the deployer deliberately does not redeploy desks for those members pending owner BIC decisions.
- **TD Bank split-consumer (owner decision):** two live desks both consume `td-bank-ledger-sync` - `bank-tdomus33` (eastus, deployed this wave) and `bank-tdomcatt` (canadacentral, pre-existing). The owner decided to **keep both** - an accepted split-consumer posture. Row #6 above now represents one of two live TD desks.
- **Open owner-decision flags carried forward:** ~12 member BIC conflicts (registry vs live env BIC), BNI `BNINIDJA` vs `BRINIDJA`, fnb/rmb shared BIC `FIRNZAJJ`, Eswatini `SBSWSZMB` vs `SBICSZMX` dual identity, and regional placement assumptions recorded in desk `floor-basis` notes.

## Caveats

- No live cluster verification was performed; `Baseline.observedImage` / `baselineSource` fields are citations recorded in the manifests (live inventories of 2026-11-02, 2026-11-09, 2026-11-11, 2026-11-24 and RTN deploy runs of 2026-11-25), not re-verified now.
- The registry and six desired-state manifests have **uncommitted working-tree modifications** dated 2026-11-25; this snapshot reflects the working tree at observation time and may drift further.
- `Required: true` asserts the deployment must exist and satisfy replica bounds under `DesiredStateComparator`; it does not assert current readiness.
- Edge-trio Deployments (`korenet-edge*`) in the same namespaces are out of scope for this desk inventory.
