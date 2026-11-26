# DASH-TRUTH — Payment-Truth Reporting Surface Audit

Date: 2026-11-24  
Scope: canonical `services/`, `korenet_infrastructure/`, root POP/evidence-pack generators, Teams/Graph posters, read APIs, exports, certificates and PDF generators. Vendored duplicates under `.wt-pr2/`, `.wt-unified-build/`, `_acr-ctx/`, `kapi-ctx*/` were not separately audited; canonical `services/shared/` copies are the reference.

## Truth contract being audited

`services/shared/payment_truth.py` defines the five independent evidence classes:

- `TRANSPORT_ACK` — `services/shared/payment_truth.py:189-196`
- `RAIL_SETTLEMENT` — `services/shared/payment_truth.py:189-196`
- `DESTINATION_POSTING` — `services/shared/payment_truth.py:189-196`
- `BENEFICIARY_CREDIT` — `services/shared/payment_truth.py:189-196`
- `END_TO_END` — `services/shared/payment_truth.py:189-196`

The same module states that classes never imply one another, `BENEFICIARY_CREDIT` requires authenticated evidence matching payment id + amount + currency, `END_TO_END` requires recorded beneficiary-credit evidence or instructed-vault terminal delivery plus destination-posting evidence, and `beneficiary_credited()` is true only for a verified `BENEFICIARY_CREDIT` fact (`services/shared/payment_truth.py:13-21`, `235-241`, `307-316`, `352-391`, `445-447`). `BeneficiaryDestinationGuard` classifies observed terminal outcomes and can emit `beneficiary_credited` only from observed delivery evidence (`services/shared/payment_truth.py:453-456`, `528-620`).

Audit rule used here: a surface FAILS if it can present beneficiary credit / completed / settled / final as established from internal ledger credit, vault posting, escrow posting, transport ACK, rail finality, canned data, or unauthenticated event payloads. A surface is PARTIAL when it passes through upstream status honestly but does not distinguish the five evidence classes or can still propagate ambiguous success language. A surface PASSes when it is fail-closed, separates evidence classes, or explicitly refuses to convert internal state into beneficiary credit.

## Headline findings

1. **No audited reporting surface labels status using the five `EvidenceClass` values.** The closest conforming implementations are `services/payment-confirmation-fabric` (dimensioned confirmation report) and `services/koresettle` / `services/korepay` (`outcomeFacts` separating transport / rail / posting / credit). Most dashboards either render raw upstream `status` strings or use the repo's `truth_panel.unverified_panel` fail-closed pattern.
2. **Two operational dashboards still contain fabricated success states**: `services/command-dashboard/app.py` and `services/superadmin-dashboard/app.py`. Their write endpoints have been stubbed fail-closed, but the UI still displays canned "Live" settled/released/completed rows.
3. **Customer-portal reconciliation can manufacture full bank credit**: `services/customer-portal/settlement_reconciliation.py` defaults missing `beneficiary_bank_credit` to the settled amount and labels the result `FULL_BANK_CREDIT`.
4. **NCD final-pack PDF generation unconditionally asserts payment execution and SWIFT GPI credit confirmation** in generated documents, even though external custody registrations are guarded.
5. **The 2026-11-22 ABN AMRO POP generator says "SETTLED + SEPA ACCOUNT CREDITED"** based on KoreNet.Posting vault postings while disclaiming that it is not an ABN AMRO core-banking / SEPA scheme credit confirmation.
6. **`generate_comprehensive_settlement_evidence_packs.py` is a hard fail**: it hardcodes payment identifiers, timestamps, SWIFT confirmations, blockchain hashes, compliance clearances and beneficiary-credit claims without live evidence.
7. **Positive patterns exist**: `truth_panel` unverified panels, `koresettle` outcome facts, `korepay` durable-decision facts, `payment-confirmation-fabric` evidence-class dimensioning, `banking-portal` pass-through reads, `sentinel-krpt-api` escalation PDFs that explicitly document missing ACKs, and `services/shared/live_settlements.py` fail-closed empty payloads.

## Per-surface verdicts

| Surface | Verdict | Finding |
|---|---:|---|
| `services/shared/payment_truth.py` | PASS | Canonical evidence-class contract; beneficiary credit and end-to-end are fail-closed and authenticated (`:189-196`, `:235-241`, `:307-391`, `:445-447`). |
| `services/shared/live_settlements.py` | PASS | Fetches live `/settlements`; on failure returns empty payload with `UPSTREAM_UNAVAILABLE`, no fabricated fallback (`:22-48`). |
| `services/shared/truth_panel.py` / `unverified_panel` convention | PASS | Repo fail-closed pattern used by compliant dashboards; header badges can show `UNVERIFIED` instead of implied truth. |
| `services/command-dashboard/app.py` | FAIL | Canned "Live" transaction and escrow tables assert Settled / Released / Confirmed with no evidence class (`:1060-1099`, `:691-701`). JS renders transaction `status`, `settlement`, `uetr`, `lick_signature` fields from write responses (`:1101-1118`) even though writes are stubbed. |
| `services/superadmin-dashboard/app.py` | FAIL | Hardcoded "Live Activity Feed" claims settlement batch completion, MT103 processing, compliance scans and vault states (`:377-388`); write endpoints are stubbed but UI still presents success states. |
| `services/bank-dashboard/app.py` + `wealth_pg.py` | PARTIAL | Reads real SQL Server rows and honestly flags missing bank ACKs (`wealth_pg.py:258-297`), but `/api/wealth/payments` returns raw `status` / `visibility_state` / `settlement_date` (`wealth_pg.py:300-315`) and JS aggregates `status==='Completed'` as "completed" (`app.py:584-590`). No EvidenceClass distinction. |
| `services/customer-portal/settlement_reconciliation.py` | FAIL | `beneficiary_bank_credit` defaults to `settled` when absent, producing `FULL_BANK_CREDIT` and `available_m1=settled` (`:13-45`). This can state beneficiary bank credit without bank evidence. |
| `services/customer-portal/app.py` | PARTIAL | Fetches live settlements with local registry fallback and renders `settlement.status` directly (`:238-267`, `:726-740`); payment creation endpoints return only `status:"initiated"` (`:1497-1579`). Hardcoded KPI strip claims 100% compliance / AAA proof of reserve (`:720-723`) though not payment-truth specific. |
| `services/verification-portal/app.py` + `services/shared/live_settlements.py` | PARTIAL | Settlement details/verify use live `/settlements` payload (`app.py:2202-2230`, `:2301-2333`; `live_settlements.py:22-66`), but hardcoded stats claim fixed verification counts (`app.py:2206-2211`) and `/api/verify/settlement` returns `valid:true` from internal registry match rather than beneficiary-credit evidence. Write/verification endpoints are stubbed (`:2275-2298`, `:2336-2490`). |
| `services/elite-bank/app.py` | PARTIAL | `/settlements` proxies KoreNet API and renders raw `status` / `settled_at` (`:1093-1118`, `:1302-1317`, `:1459-1473`). KPI counts label upstream `status=='settled'` as "Settled" without evidence class (`:1094-1097`). |
| `services/settlements-dashboard/app.py` | PASS | Uses `truth_panel.unverified_panel` pattern; page header explicitly shows `UNVERIFIED` (`:329-330`). No fabricated settlement completion found. |
| `services/ledger-dashboard/app.py` | PASS | Strict board payload validation; requires shadow mode and rejects `movementExecuted` (`:81-94` per prior audit). Read-only shadow ledger, no beneficiary-credit claim. |
| `services/vault-dashboard/app.py` | PASS | Renders live sources with per-source HTTP status; fail-closed, no fabricated vault balances or settlement states. |
| `services/swift-dashboard/app.py` | PASS | Panels use `unverified_panel`; UETR page is passthrough to banking-portal API raw JSON. No settlement-finality claim beyond upstream payload. |
| `services/koresettle/app.py` | PASS | `_outcome_facts` explicitly separates transport / rail / posting / credit and states internal settlement is never beneficiary credit (`:256-272`). Settle/finalize require durable decisions (`:171-186`, `:599-634`). Service does not move money (`:1-7`). |
| `services/korepay/domain.py` + `app.py` | PARTIAL | Durable decisions are required before `mark_settled` (`domain.py:144-222`, `:592-628`) and `outcomeFacts` separates credit as `EVIDENCED` only when decision evidence exists (`domain.py:225-253`, `:729`). However evidence is a decision field, not the shared authenticated `BENEFICIARY_CREDIT` fact match; `/settled` still records internal `SETTLED` state (`app.py:359-369`). |
| `services/payment-confirmation-fabric/pcf/*` | PASS | Strongest audited surface: beneficiary credit confirmed only from statement credit entries, end-to-end requires source debit + nostro match + beneficiary credit confirmed + reconciliation (`engine.py:208-261`); convergence treats internal flags as insufficient (`convergence.py:981-1019`, `1242-1256`). Tests assert bank ack / settled internal state cannot imply beneficiary credit (`tests/test_engine.py:51-75`, `tests/test_finality_vector.py:145-153`). |
| `services/shared/apex_elite_control_plane.py` | PARTIAL | `PaymentsControlPlane.get_payment_status_summary()` proxies live `/api/v1/payments/summary` (`:1439`); bank rail connector status defaults to `UNVERIFIED` and is labeled `operator_declared_not_probed` (`:840-844`, `:903-929`). But `TeamsChannel.send_adaptive_card` posts caller-built cards verbatim (`:295-345`) and SignalR subscriptions render `settlement.completed` / `payment.status` payloads without evidence-class enforcement (`:3165` area). |
| `services/shared/korenet_observability.py` | PASS | Logging/health/metrics only; health explicitly asserts nothing about upstreams or settlement state (`:399-403` per prior audit). Not a payment-status truth surface. |
| `teams/notify.py` | PARTIAL | Teams Adaptive Card renderer sends arbitrary `facts` verbatim (`:113-152`) and reports only webhook delivery status (`:154-185`). No payment-truth enforcement; callers must supply truthful facts. |
| `korenet_infrastructure/sovereign/teams_graph_integration.py` | PARTIAL | Builds/sends Adaptive Cards from caller `card_data` (`:491-584`), routes settlement / PayShap / payment-error topics (`:305-334`), logs `message` and `card_data` (`:568-573`). No evidence-class gate before posting payment status. |
| `korenet_infrastructure/governance/teams_approval_integration.py` | PASS | Governance approval cards only; not a payment-status truth surface. Approval YES/NO is authority flow, not beneficiary credit evidence (`:433-460`, `:565-624`, `:638-710`). |
| `services/banking-portal/graph_client.py` | PARTIAL | Graph client posts arbitrary Teams message/html and mail (`:132-200`); transport is authenticated but content is caller-controlled. No payment-truth validation. |
| `services/banking-portal/app.py` | PASS | Payment page and POST proxy to KoreNet API and return request id / approval band, not settled/credited (`:2777-2865`); payment options explicitly set `financialExecution:false` (`:3548-3568`). |
| `services/external_integrations/webhooks/webhook_handler.py` | PARTIAL | Webhook signatures fail closed by default (`:216-291`) and events are queued (`:172-214`), but provider handlers are mostly stubs returning `*_processed` (`:474-510`) and there is no mapping to the five evidence classes before downstream use. |
| `services/ncd-portal/ncd_final_pack_pdf.py` | FAIL | Generates unconditional `SETTLED - PAYMENT EXECUTED` (`:1143`), `DELIVERED - ACK RECEIVED` / `ACSC - CREDIT CONFIRMED` (`:1238-1250`), and custodial `SPENDABLE` / `SETTLED — T+0` (`:657-680`) without checking payment-truth evidence. External CSD certificates are guarded (`:460-468`, `:944-968`), but payment proof is not. |
| `services/ncd-portal/app.py` | PARTIAL | Governed registration fields are protected from direct operator writes (`:7509-7540`) and CRM payment history proxies live API (`:10482-10514`), but portal PDF output can still contain the unconditional claims above. |
| `services/sentinel-krpt-api/.../PdfGenerator.cs` | PASS | Escalation PDFs document missing ACKs honestly (`:113-118`, `:165-170`), mark regulatory pack as DRAFT / not submitted (`:300-308`, `:331-337`), and do not claim beneficiary credit. |
| `generate_pops_20261121_node_desk.py` | PARTIAL | Explicitly labels member-ledger settlement vs pending bank-side rail and says document is not a bank core-banking credit confirmation (`:46-58`, `:82-88`, `:110-117`), but still titles documents "PROOF OF PAYMENT" and prints `SETTLED (final - desk does not reopen)` (`:121-219`). |
| `generate_pops_20261122_abn_amro_sepa.py` | FAIL | Prints `SETTLED + SEPA ACCOUNT CREDITED` and green status for both payments (`:77-85`, `:119-126`) while the pending note only disclaims ABN AMRO core-banking / SEPA scheme confirmation (`:82-84`, `:123-125`). The credit evidence is KoreNet.Posting vault postings, not authenticated beneficiary-bank credit. |
| `generate_pops_20261124_sa_bank_evidence.py` | PARTIAL | Improved status classes: `BANK_DISPATCHED`, `LEDGER_SETTLED`, `ACCOUNT_VAULT` (`:10-14`) and pending notes requiring `CREDIT_EVIDENCE` (`:72-75`, `:111-114`, `:148-151`, `:182-185`, `:222-225`). Still says "beneficiary account vault credited" for internal vault postings (`:73`, `:112`, `:183`, `:223`, `:261`) but does not claim confirmed bank funds. |
| `generate_evidence_pack_20261123_abn_amro.py` | PARTIAL | Labels EVD-05/06 "Beneficiary credit evidence" (`:17-20`) from KoreNet.Posting vault history/balance/verify-chain (`:326-371`) while disclaiming it is not external SEPA scheme confirmation (`:365-370`). Risk: document title overstates beneficiary credit; evidence is destination-posting/vault evidence at best. |
| `generate_comprehensive_settlement_evidence_packs.py` | FAIL | Hardcoded payment IDs, UETRs, timestamps (`:30-64`); fabricated settlement path statuses `COMPLETED` / `DELIVERED` (`:69-121`); random-looking blockchain hashes (`:105-111`); claims MT900 credit confirmation and account credited (`:124-185`); asserts no suspicious activity and full compliance (`:188-230`); emits Beijing/HKMA submission metadata (`:234-283`). No live evidence or evidence-class checks. |
| `korenet_infrastructure/services/evidence_pack_service.py` | PARTIAL | Executes payroll/deal/employment pack generators and returns `status:"COMPLETED"` for generation operations (`:81-143`, `:146-213`, `:216-245`). That status refers to pack generation, not payment settlement, but consumers must not read it as payment truth. |
| `korenet_infrastructure/services/payment_notification_hub.py` | PARTIAL | Sends arbitrary subject/body via templates and marks `NotificationStatus.SENT` without transport proof (`:73-81`); notification delivery status is not payment evidence. |
| `korenet_infrastructure/services/notification_templates.py` | PARTIAL | Template rendering substitutes caller variables and marks rendered notifications `SENT` (`:165-195`); no guard against payment-success language. |
| `korenet_infrastructure/services/payment_status_webhook.py` | PARTIAL | Records status changes including `SETTLED` with caller-supplied fields and marks `notified` when subscribers exist (`:13-21`, `:45-51`); no evidence class or beneficiary-credit authentication. |
| `korenet_infrastructure/services/payment_receipt_generator.py` | PARTIAL | Receipt records accept arbitrary `status` and beneficiary fields (`:9-25`, `:32-35`); default `GENERATED`, but no evidence-class validation before export. |
| `korenet_infrastructure/services/payment_remittance_advice_generator.py` | PARTIAL | Posts caller payload to `/remittance/advice/generate` and stores returned `status`/`advice_id` (`:57-71`, `:73-106`); trusts upstream response without evidence-class mapping. |
| `korenet_infrastructure/services/payment_statement_generator.py` | PARTIAL | Statement rows accept arbitrary totals/status (`:9-21`, `:28-31`); no link to beneficiary-credit evidence. |

## Counts

- Surfaces assessed: **38**
- PASS: **13**
- PARTIAL: **19**
- FAIL: **6**

FAIL surfaces: `command-dashboard`, `superadmin-dashboard`, `customer-portal/settlement_reconciliation.py`, `ncd-portal/ncd_final_pack_pdf.py`, `generate_pops_20261122_abn_amro_sepa.py`, `generate_comprehensive_settlement_evidence_packs.py`.

## Required follow-ups

1. Replace canned dashboard rows with live reads or `truth_panel.unverified_panel`; never label upstream `status=='Completed'` as beneficiary credit without `EvidenceClass.BENEFICIARY_CREDIT`.
2. Fix `settlement_reconciliation.normalize_reconciliation` so missing `beneficiary_bank_credit` is `UNKNOWN` / `PENDING_EVIDENCE`, never defaulted to full settled amount.
3. Gate NCD PDF payment-proof and custodial "SETTLED/SPENDABLE" text behind verified evidence refs; otherwise label as instruction / ledger record only.
4. Rewrite POP/evidence-pack generators to emit the five evidence classes explicitly and reserve "beneficiary credited" / "credit confirmed" for authenticated `BENEFICIARY_CREDIT` facts.
5. Adopt `payment_truth.FactLedger` (or the PCF dimension model) in Teams/Graph posters, webhook handlers, notification templates, receipts, remittance advice and statement exports so transport ACK, rail settlement, destination posting, beneficiary credit and end-to-end cannot collapse into one "settled/completed" label.
