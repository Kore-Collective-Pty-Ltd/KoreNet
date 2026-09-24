# Investec EUR 100B NCD in favour of Kore Collective — GBCC Handover

This pack wires the end-to-end NCD issuance instruction flow for:

> Move EUR 100,000,000,000 onto Investec Bank Limited's balance sheet
> in return for a Negotiable Certificate of Deposit in favour of
> Kore Collective (Pty) Ltd at **5.00% fixed coupon, 5-year tenor,
> immediately puttable or callable by the Holder**.

It is **dry-run by default and fail-closed**. Nothing in this PR moves
funds, books an entry, or contacts the NCD Issuance Orchestrator Logic
App unless GBCC explicitly opens the gate.

## Record identifiers

| Field           | Value                                                                |
| --------------- | -------------------------------------------------------------------- |
| Record ID       | `KORE-NCD-INVESTEC-100B-EUR`                                         |
| Issuer          | Investec Bank Limited (SWIFT `INVLZAJJ`, branch `580105`)            |
| Holder          | Kore Collective (Pty) Ltd · 2020/118214/07                            |
| Instrument      | Negotiable Certificate of Deposit (coupon-bearing)                    |
| Currency        | EUR                                                                  |
| Principal       | 100,000,000,000                                                      |
| Coupon          | 5.00% p.a., annually in arrears, ACT/365                             |
| Tenor           | 5 years (1,825 days)                                                 |
| Holder rights   | Immediately puttable **and** callable (100%)                          |
| Governing law   | Republic of South Africa                                             |
| ISIN mode       | DEDICATED · registrations: Clearstream, Euroclear                    |
| Funding rail    | SWIFT MT202 COV · source restricted to Client local treasury         |

## Files

| Path                                                                                                                                | What it is                                                          |
| ----------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| [`config/investec-100b-eur-kore-collective.yaml`](../config/investec-100b-eur-kore-collective.yaml)                                  | Canonical term-sheet record (human + machine readable).             |
| [`examples/payloads/example-investec-100b-eur-kore-collective.json`](../examples/payloads/example-investec-100b-eur-kore-collective.json) | Logic App instruction payload template.                             |
| [`examples/krpt/trigger-investec-100b-eur-kore-collective.json`](../examples/krpt/trigger-investec-100b-eur-kore-collective.json)    | KRPT trigger wrapper (two-person approval + GBCC gate).             |
| [`scripts/execute_investec_100b_eur_ncd_issuance_kore_collective.py`](../scripts/execute_investec_100b_eur_ncd_issuance_kore_collective.py) | Guarded orchestrator (dry-run by default, GBCC-gated for live).     |

## GBCC gate

The orchestrator will only dispatch live instructions to the Logic App
when **both** of the following are true in the runtime environment:

1. `INVESTEC_100B_EUR_NCD_ISSUANCE_KORE_COLLECTIVE_LIVE` is set to a
   truthy value (`1`, `true`, `yes`).
2. `GBCC_ISSUANCE_AUTHORIZATION_TOKEN` is set to a non-empty token
   issued by GBCC operational authority for record id
   `KORE-NCD-INVESTEC-100B-EUR`.

Either missing → the script writes a dry-run evidence pack and exits
with code `2` (gate closed) or `0` (explicit dry-run).

In addition the Logic App itself still enforces:

- Sentinel two-person approval (`approvals.required: true`,
  `mode: TWO_PERSON`).
- LICK HMAC signing on the outbound envelope
  (`KORE_LICK_HMAC_KEY` / `LICK_HMAC_SECRET`).
- Policy-side `forbidIssuerPrefunding: true` and
  `sourceRestriction: CLIENT_LOCAL_TREASURY_ONLY`.

## GBCC activation runbook

Pre-flight (outside the script):

1. Confirm Investec counterparty acceptance of the 100B EUR NCD
   placement (written confirmation referencing record id
   `KORE-NCD-INVESTEC-100B-EUR`).
2. Confirm Kore Collective signatory authorization (minimum
   two-person, per `policy.yaml`).
3. Confirm client-side EUR treasury account is funded and KYC/AML on
   file matches `KYC_AML_ON_FILE_STANDARD_CLEARANCE_ONLY`.
4. Confirm Euroclear custody participant account for Kore Collective
   (fill `PRIMARY_BENEFICIARY_ACCOUNT_OR_CUSTODY` at activation time).

Execution:

```bash
# 1. GBCC opens the flag and issues the authorization token.
export INVESTEC_100B_EUR_NCD_ISSUANCE_KORE_COLLECTIVE_LIVE=true
export GBCC_ISSUANCE_AUTHORIZATION_TOKEN="<token issued by GBCC>"

# 2. Operator exports the usual KoreNet production credentials.
export KORE_LICK_HMAC_KEY="$(az keyvault secret show \
    --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY \
    --query value -o tsv)"
export JWT_BEARER="<KoreNet prod JWT>"

# 3. Optional: override the Logic App endpoint if not using
#    config/production.json.
# export NCD_ISSUANCE_LOGIC_APP_ENDPOINT="https://.../invoke?..."

# 4. Dispatch.
python NCD_Issuance_Orchestrator_Pack/scripts/\
execute_investec_100b_eur_ncd_issuance_kore_collective.py --live
```

Exit codes:

| Code | Meaning                                                                 |
| ---- | ----------------------------------------------------------------------- |
| 0    | Dry-run wrote evidence successfully, or live dispatch returned 2xx.     |
| 2    | `--live` requested but GBCC flag/token missing → no dispatch.           |
| 3    | Local policy validation failed before gate evaluation.                  |
| 4    | Live dispatch attempted and Logic App returned non-2xx (or raised).     |
| 5    | `--live` with GBCC gate open but `KORE_LICK_HMAC_KEY`/`LICK_HMAC_SECRET` missing. |

## Evidence

Every invocation writes to
`$KORENET_EVIDENCE_ROOT/investec_100b_eur_ncd_kore_collective_<ts>/`
(defaults to `$HOME/korenet_evidence/...`):

- `manifest.json` — mode, gate decision, correlation id, response,
  and the `eventBus` fan-out outcome (per topic).
- `payload.json` — the Logic App instruction payload actually used.
- `krpt_trigger.json` — the KRPT trigger wrapper.

## Event bus fan-out + Teams + Linear ticketing

Every state transition (`DRY_RUN`, `GATE_CLOSED`, `POLICY_FAIL`,
`LICK_SECRET_MISSING`, `LIVE`, `LIVE_FAILED`) is published to the
korenet Azure Service Bus topics so GBCC, Ops, and Treasury Ops all
see the signal in one place. Publishing is **fail-soft** — a bus
failure does not change the orchestrator's exit code; its outcome is
recorded in `manifest.json` under `eventBus.deliveries`.

| Topic                  | Audience     | Teams channel |
| ---------------------- | ------------ | ------------- |
| `gbcc-events`          | GBCC         | GBCC          |
| `settlement-events`    | Treasury Ops | TreasuryOps   |
| `control-plane-events` | Ops          | Ops           |

The MS Teams bot (`MSTeamsNotification.Module`) subscribes to those
topics and renders an Adaptive Card per event via
`NcdIssuanceCardBuilder`. Each card carries three `Action.Submit`
buttons:

- **Log call with GBCC** → creates a Linear issue in the GBCC-Ops
  team with the correlation id and evidence pack path.
- **Log call with Ops** → Linear issue in the Ops team.
- **Log call with Treasury Ops** → Linear issue in the Treasury-Ops
  team.

Each click routes through `ILinearTicketService.CreateNcdIssuanceTicketAsync`
(`Common.Fabric/Tickets/LinearTicketService.cs`), which uses the bot
identity held in `LINEAR_KORENET_TICKET_BOT_API_KEY` and resolves the
Linear team id from `Linear:TeamIds:{audience}` (falling back to
`Linear:TeamIds:Default`). The korenet Linear workspace currently has a
single team, so all three audiences converge on the same team; issues
are disambiguated by an audience label resolved from
`Linear:LabelIds:{audience}` (`GBCC-Ops`, `Ops`, `Treasury-Ops`). The
Linear issue URL is posted as a reply in the originating Teams thread
so the channel remains the single pane of glass.

Updates come back the other way via
`KoreNet.API/Controllers/LinearWebhookController.cs`: Linear signs
callbacks with `LINEAR_WEBHOOK_SIGNING_SECRET` (HMAC-SHA256); verified
payloads are translated into a Teams reply on the original thread
(e.g. "Issue KORE-123 updated: status now In Progress").

Required configuration for the ticketing layer:

| Env / config                              | Purpose                                                       |
| ----------------------------------------- | ------------------------------------------------------------- |
| `LINEAR_KORENET_TICKET_BOT_API_KEY`       | Linear API key for the korenet ticket bot identity.           |
| `LINEAR_WEBHOOK_SIGNING_SECRET`           | HMAC secret used to authenticate Linear's webhook callbacks.  |
| `Linear:TeamIds:gbcc` (app config)        | Linear team UUID for the GBCC-Ops queue.                      |
| `Linear:TeamIds:ops` (app config)         | Linear team UUID for the Ops queue.                           |
| `Linear:TeamIds:treasury-ops` (app config)| Linear team UUID for the Treasury-Ops queue.                  |
| `MSTEAMS_TREASURY_OPS_WEBHOOK`            | Teams webhook for the Treasury Ops channel.                   |
| `AZURE_SERVICEBUS_CONNECTION_STRING` or `KORENET_SERVICEBUS_CONNECTION_STRING` | Service Bus credentials for topic publishing. |
| `KORENET_EVENT_BUS_DISABLED=1` (optional) | Hard kill-switch for bus publishing (air-gapped rehearsal).   |

## Safety boundary

Consistent with the parent
[`NCD_Issuance_Orchestrator_Pack/README.md`](../README.md):

> This system generates instruction packs and audit artifacts only.
> It does NOT execute bank transfers, force releases, or bypass any
> bank controls. All actual fund movements require separate
> authorization through proper banking channels.

The 100B EUR counterparty leg is booked by Investec treasury on their
own rails under their own signing authorities, in response to the
instruction pack delivered by the Logic App. Nothing in this repo
signs for Investec.
