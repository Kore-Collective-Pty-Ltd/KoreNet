# MCP Server Compromise Playbook

## Compromised MCP Server / Tool Surface Response

### Overview

Response when an MCP server — the tool surface agents act through — is suspected compromised,
rogue, or serving malicious tool descriptions/results.

### Activation Criteria

- Anomalous tool behavior: unexpected writes, scope expansion, suspicious results
- An MCP server not in `mcp-hub.json` attempting registration or tool calls
- Supply-chain alert on an MCP dependency

### Procedure

1. Disable the server's tools fleet-wide via mcp-hub — the fastest cutoff is at the hub
2. Capture the tool surface before changes: exposed tools, schemas, observed responses
3. Assess the window: what calls were executed through the suspect server since last-good
4. Determine write-tier exposure: WriteGated servers have PNR preflight audit trails — pull them
5. Rotate credentials the server held; audit every resource it could reach
6. Restore only from a verified build; pin version; verify tools match expected schema
7. Post-incident: whether the compromise enabled any state-changing actions requiring unwind

### Hard Rules

- A compromised MCP server is treated as having executed everything its tier allowed
- WriteGated compromise: every gated action in the window is re-validated against intent
- Never "trust but verify" a live suspect server — disable first, investigate after
