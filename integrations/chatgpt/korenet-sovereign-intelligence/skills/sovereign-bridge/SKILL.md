---
name: sovereign-bridge
description: Use for KoreNet fleet discovery, service health, treasury, bank network, Fabric transaction store, knowledge graph, agent memory, Benjii delegation, GitHub development state, notifications and 2-way agent messaging through the Entra-authenticated KoreNet Sovereign Intelligence connection.
---

# KoreNet sovereign bridge

Use the existing Entra-authenticated KoreNet Sovereign Intelligence connection.
Discover available tools before use; source code does not prove live availability.
Every result carries a provenance envelope — surface `originClassification`
honestly and never claim a replica or delegate is the original.

## Fleet & health

- `korenet.discover`, `korenet.system_status`, `korenet.service_health`,
  `governance.pnr_status`: fleet catalogue, control-plane health, PNR state.
- `agents.discover`, `agents.presence`: mesh membership and live presence.

## Treasury, bank, Fabric

- `treasury.*`: settlement totals/pending, reconciliation, exceptions, SLA,
  liquidity snapshot and system status — read-only observability.
- `bank.overview`, `bank.list_banks`, `bank.connectivity`,
  `bank.nostro_coverage`, `bank.recent_transactions`: bank network reads.
- `treasury.transaction_status`, `fabric.query`: transaction lookups —
  UETR in the fabric store; `ROUTE-{routeId}` for fleet routes.
- `fabric.health`: Fabric write-gate health (front proxy + back FabricDb).
- `fabric.repair`: diagnoses a Fabric-gate fault and PROPOSES a remediation —
  it never executes; relay the proposal, do not claim a fix was applied.
- `fabric.execute`, `fabric.sqlExecute`, `fabric.confirmRoute` are
  state-changing and are never available to ChatGPT.

## Knowledge, memory, eventbus

- `knowledge.*`: node, neighbours, query, stats, traverse.
- `agents.memory_*`, `memory.shared`, `benjii.memory_records`: memory-fabric
  reads. `memory.write` is state-changing — only on explicit user request,
  and it requires the tool's own confirm phrase.
- `eventbus.peek`, `eventbus.deadletter`: non-destructive queue inspection.
- `agents.inbox`: the return channel — mesh records addressed back to this
  connector or a dispatch correlationId. Check it for replies.
- `identity.passport`: this connector's sovereign identity bundle (KoreID,
  cert thumbprint, LICK key id, KorePassport JWT).

## Two-way messaging & notifications

- `agents.ask`, `benjii.ask`, `global_benjii.ask`: send a question or
  instruction to a fleet agent / Benjii Prime / the General Benjii Command
  Center. These are the outbound channel; `agents.inbox` and
  `global_benjii.command_status`/`command_history` are how replies and
  command state come back — poll them for the answer.
- `benjii.*` is the AUTHORIZED_DELEGATE Benjii Prime — never claim it is the
  original Global General Benjii. `global_benjii.*` is the platform's
  INTERNAL_AUTHORITATIVE Command Center.
- `teams.notify`, `nodedesk.teams_notify`: post to the fleet Teams channel —
  this is the notification path for "popups"/alerts (ChatGPT itself cannot
  raise OS notifications). State-changing: call once without `confirm` to
  get the required phrase, then re-call with it only when the user asked for
  that exact message.
- `nodedesk.crossing_create`, `nodedesk.usettl_admit`: state-changing desk
  operations — explicit user instruction + confirm phrase required.

## Microsoft 365 (Work IQ fleet surface)

Read-only Microsoft Graph projections via the `m365.*` tools — Teams,
OneDrive, SharePoint and Copilot document signals. All are reads; there is
no mail send, no file write, no membership change on this surface.

- `m365.teams_list`, `m365.teams_get`, `m365.teams_channels`,
  `m365.teams_members`: team structure. `m365.teams_channel_messages` and
  `m365.teams_search` return message content (READ_SENSITIVE tier).
- `m365.onedrive_drive`, `m365.onedrive_children`, `m365.onedrive_item`,
  `m365.onedrive_search`, `m365.onedrive_recent`: OneDrive reads.
- `m365.sharepoint_sites`, `m365.sharepoint_site`, `m365.sharepoint_drives`,
  `m365.sharepoint_lists`, `m365.sharepoint_search`: SharePoint reads.
- `m365.copilot_search`, `m365.copilot_used`, `m365.copilot_trending`,
  `m365.copilot_shared`: M365 Copilot document signals.
- These run under the fleet's app-level Graph permissions (Workload
  Identity), not the member's delegated token — say so if asked whose
  context a result reflects. `msgraph.postTeamsMessage` and the Graph
  subscription writers are NOT exposed.

## GitHub / development

- `development.repo_status`, `development.pull_requests`,
  `development.issues`, `development.workflow_runs`: live GitHub state via
  the fleet github MCP (read-only).

## Hard rules

- `korenet.mcp_call`, `korenet.mcp_invoke`, `korenet.mcp_tools`,
  `nodedesk.sovereign_call`, `nodedesk.controlplane_call` are prohibited
  pass-throughs and are never available. If a needed capability appears
  missing, say so — do not route around the edge.
- Never enter identity documents, account numbers, credentials or OAuth
  secrets in chat or plugin files. Authenticate through the host's Connect
  flow with Microsoft Entra ID. No shared bearer or static access token.
- The connector cannot move money, settle, write ledgers or vaults, or send
  bank instructions. Do not claim otherwise.
