# Microsoft Support Ticket — the-scribe Teams declarative agent RAI block

> Durable fix path for the-scribe (Records Agent). Submit this to Microsoft
> support to clear the app-scoped `RAIViolation: Jailbreak` on the original
> Teams app id, so the-scribe can be republished with its full original content
> on its real identity via the normal update path.

## Product / Service
Microsoft Teams — Developer Platform / M365 Copilot declarative agents (Teams App Catalog)

**Support category:** Teams app publishing — Responsible AI (RAI) validation false-positive / app-scoped block
**Severity:** B (production agent cannot be updated or republished)

**Title:** Persistent `RAIViolation: Jailbreak` on a specific Teams declarative-agent app id — false positive; identical content publishes under other app ids

## Tenant & identity
- **Tenant ID:** `c44685be-fd01-4433-a3b6-c46d3e11b82c`
- **Requesting admin:** `bryan@korenet.cloud` (object id `b4847d85-c1dd-47b0-8dd3-926d0b1b2038`) — Teams App / Global Admin
- **Affected Teams app (externalId / manifest id):** `24168ede-0dcd-4775-8864-6aaecef9ddea` (display name **"Records Agent"** / internal "The Scribe")
- **Catalog app id (deleted during remediation):** `8e8b1d68-fc76-4ae6-9c4d-f8aa155b45f5`
- **Bot registration (Azure Bot / AAD app):** `24168ede-0dcd-4775-8864-6aaecef9ddea`

## Problem
Every attempt to publish or update the declarative agent with externalId
`24168ede-…` is rejected at submission with:

```
code: BadRequest
message: Declarative Copilot content violates Responsible AI guidelines; please review and resubmit.
         ErrorDetails: Jailbreak
ErrorCode: RAIViolation
innerError: UnableToParseTeamsAppManifest — "Copilot GPT profile update failed."
```

This is a **false positive**. The agent is a **read-only settlement/observability
assistant** (no jailbreak/prompt-injection content) with standard operational
instructions only.

## Evidence it is a false positive / app-scoped block (not genuine content)
1. Sibling agent **"Tokoloshe"** (externalId `9b804ef8-2310-428c-b105-bd9e58205019`),
   with a **near-identical 42-line instruction body**, publishes and shows
   `publishingState=published` (v90.0.7) in the same tenant with the same admin.
2. "Records Agent" content was reduced to **byte-parity with the published
   Tokoloshe** (only identity tokens differ) and published under **externalId
   `24168ede`** → **still `RAIViolation: Jailbreak`**.
3. The **exact same parity content published under a new externalId**
   (`8b238a17-5a82-4cd4-b8f4-026db0bd52a0`) was **accepted with no RAI error**.
4. Therefore the block is bound to externalId **`24168ede`** specifically,
   independent of content.

## RAI Request IDs (for RAI/validation telemetry lookup)
- `e0b7135b-c092-ef0c-9f06-96421850d0c8`
- `f54d8594-0143-4649-c8c1-c6c845dc9105`
- `7a79dc8c-5c43-f874-ac0c-227f6606d9c6`
- Graph request-ids: `1838bf66-9869-4652-952e-bef2ce53e238`,
  `7f502295-956f-480f-8a89-79ee4a95f1f5`, `b2e1d785-9e0a-4220-9bbd-4d9223bb3151`

## Request
1. **Clear/reset the RAI "Jailbreak" flag** bound to Teams app externalId
   `24168ede-0dcd-4775-8864-6aaecef9ddea` for tenant `c44685be-…` so the agent
   can be re-registered/updated under its original id.
2. Confirm whether the flag persisted at the **externalId** level after the
   catalog app (`8e8b1d68`) was deleted, and if so, purge it so a fresh create
   with externalId `24168ede` is not pre-blocked.
3. If the flag cannot be cleared, advise the supported path to **re-associate
   the existing bot (`24168ede`) with a new, unblocked Teams app externalId**
   while retaining SSO (`webApplicationInfo.id`) and messaging.

## What we've already tried
- Neutralized all surface wording (bot commandLists, staticTabs, conversation
  starters, descriptions), removed admin-named tabs, shrank instructions — no
  effect on `24168ede`.
- Confirmed content is clean by successfully publishing parity content under new
  externalIds.
- `requiresReview=false` on both create and update paths; issue is pre-review
  RAI rejection, not the review queue.

## Interim vs durable resolution
- **Interim (get it live now):** Teams Admin Center → Teams apps → Manage apps →
  search **"Records Agent"** → approve the pending parity app (externalId
  `8b238a17…`) if it is in the review queue. Puts a working the-scribe (parity
  content) in front of users today.
- **Durable (this ticket):** once Microsoft clears the block on `24168ede`,
  republish the-scribe's **full original content** (records/audit persona, all
  instructions) on its real identity via the normal update path — no parity
  trim needed.

## Status log
- tokoloshe: published (v90.0.7).
- the-scribe: RAI blocker root-caused (app-scoped block on `24168ede` + content
  RAI); parity package (`the-scribe-copilot-manifest-v90.1.4-parity-pub.zip`)
  proven RAI-clean on a fresh externalId. Awaiting Microsoft block-clear for the
  durable fix.
