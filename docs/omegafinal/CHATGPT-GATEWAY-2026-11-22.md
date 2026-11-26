# ChatGPT integration gateway — status (OMEGA777 Workstream F, Part VII)

Date: 2026-11-22. Node: `SN-AI-CHATGPT` — status `NOT_FOUND`, `NOT_CERTIFIED`.

**ChatGPT is not connected.** No OpenAI workspace, ChatGPT app or connector
registration exists, and nothing below was exercised from ChatGPT.

## What is built (repository only, not yet deployed)

| Part VII requirement | Implementation | State |
|---|---|---|
| Authenticated MCP gateway | `services/mcp-entra-edge` (Entra OAuth JWT) in front of `Tools/mcp-sovereign-gateway-server` | Built; edge 0.2.2 is live, 0.3.0 (policy) not deployed |
| Explicit authorisation, read/workflow/financial separation | `services/mcp-entra-edge/chatgpt-tool-policy.v1.yaml`, enforced by `chatgpt_policy.py` | Built and tested; only the `READ` tier is exposed |
| Fail-closed configuration | Missing/invalid policy → `/mcp` 503, `/readyz` 503; unclassified tools denied | Tested |
| Confirmation for consequential actions | No consequential tool is exposed; workflow tier closed | N/A until a workflow tier is opened |
| Source attribution for General Benjii | Gateway provenance envelope; `global_benjii.ask` closed (identity unverified) | Unchanged upstream behaviour |
| Installation package for a workspace admin | `integrations/chatgpt/korenet-sovereign-intelligence/` | Written; never installed |
| Audit / correlation | `chatgpt.policy.decision` audit events with `correlationId`, forwarded upstream | Tested |

The edge also fixes token validation: 0.2.2 passed `audience=None` to PyJWT,
which rejects any token carrying an `aud` claim, so the documented audience
check never ran. 0.3.0 checks the audience explicitly.

## ChatGPT certification (Part XXI)

| Dimension | Result | Evidence needed |
|---|---|---|
| Identity | FAIL | OpenAI workspace + connector registration |
| Authentication | NOT_EVIDENCED | Real ChatGPT OAuth sign-in against the Entra app |
| Federation | FAIL | `FEDERATION_HANDSHAKE`: ChatGPT `tools/list` through the edge |
| Tool scope | PASS (repo) | Policy tests; deployed 0.3.0 `/readyz` |
| Memory | FAIL (closed by design) | Owner memory grant (Part VI) |
| Financial execution | NONE (prohibited) | — |
| Omega certification | NOT_CERTIFIED | All blockers below cleared |

## Blockers

| Owner | Requirement |
|---|---|
| Bryan (owner) | Decide on the integration; create the OpenAI workspace and register the ChatGPT connector against `https://mcp-sovereign-entra.korenet.cloud/mcp` |
| Entra admin | Add ChatGPT's redirect URI to Entra app `40509499-…` and grant `user_impersonation`; Entra has no dynamic client registration — whether ChatGPT accepts a pre-registered client is NOT VERIFIED |
| Platform engineering | Build/push `mcp/entra-edge:0.3.0` and roll out in an owner-approved window |
| Bryan (owner) | Decide on the closed tiers (transaction data, memory, federation queries, workflow initiation) |
| General Benjii federation workstream | Verified external identity before `FEDERATION_QUERY` can open |
