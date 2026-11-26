# Node Desk — Technical Handbook

## Tool surface (nodedesk.*)
| Tool | Mutates | Gate |
|---|---|---|
| status / usettl_members / usettl_member | no | — |
| usettl_admit | registry | `CONFIRM USETTL ADMISSION: <bankNodeId>` |
| crossing_create | crossings | `CONFIRM NODE DESK CROSSING: <reference>` |
| crossing_status / crossings_list | no | — |
| sovereign_status / sovereign_call | delegate | sovereign session |
| controlplane_call | delegate | control-plane token |
| teams_notify | outbound | Teams webhook |

## HTTP transport
`POST /mcp` — JSON-RPC tools/call. `POST /tools/<name>` — direct args.
`GET /health` — liveness.

## Message types
PAYMENT, SETTLEMENT, LEDGER, RECONCILIATION, TREASURY, OPS, TECHNICAL,
SECURITY, GOVERNANCE, COMPLIANCE.

## Rails
swift-mx, pacs008, rtn, gpi, sepa, internal.

## Env
SOVEREIGN_MCP_URL/_AUTH_TOKEN, CONTROL_PLANE_MCP_URL/_TOKEN,
TEAMS_WEBHOOK_URL, NODE_DESK_HTTP_PORT, NODE_DESK_DATA.
