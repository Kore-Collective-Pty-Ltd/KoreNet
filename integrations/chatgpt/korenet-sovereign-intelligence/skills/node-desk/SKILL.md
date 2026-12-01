---
name: node-desk
description: Use for USettle Node Desk crossings, USETTL member-bank checks, sovereign-linked status and Teams notification status through the Entra-authenticated KoreNet Sovereign Intelligence connection.
---

# KoreNet Node Desk

Use the existing Entra-authenticated KoreNet Sovereign Intelligence connection.
Discover available tools before use; source code does not prove live availability.

- `nodedesk.status`: desk/service posture.
- `nodedesk.usettl_members`, `nodedesk.usettl_member`: USETTL consortium
  membership — which member banks are admitted and their manifest state.
- `nodedesk.crossings_list`, `nodedesk.crossing_status`: list and inspect
  node-desk crossings between member banks.
- `nodedesk.sovereign_status`: sovereign-intelligence linkage state for the
  desk.
- `nodedesk.crossing_create`, `nodedesk.usettl_admit`, `nodedesk.teams_notify`,
  `teams.notify`: state-changing or outbound-notification tools. Only call
  them when the user explicitly asks for that exact action, state what will
  happen before calling, and report the result honestly. A chat "yes" is the
  user's instruction — it is not a substitute for the platform's own gates.
- `nodedesk.sovereign_call` and `nodedesk.controlplane_call` are prohibited
  generic pass-throughs and are never available. Do not route around the edge.
- Never enter credentials, bank secrets or OAuth tokens in chat or plugin
  files. Authenticate through the host's Connect flow with Microsoft Entra
  ID. No shared bearer or static access token.
- The connector cannot move money or settle. Crossing creation is a desk
  operation record, not a funds transfer — do not describe it as one.
