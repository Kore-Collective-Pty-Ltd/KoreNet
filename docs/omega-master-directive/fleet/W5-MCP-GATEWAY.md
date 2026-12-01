# W5 — MCP Gateway Kind Gate (2026-11-25)

Scope: remediates the residual risk flagged in `W3-MCP-HUB.md` §"Residual
risk" — `McpGatewayController.Invoke` did not restrict `server` to
`kind: "Mcp"`, so a JSON-RPC POST could be aimed at any allow-listed registry
key (ControlPlane / Mesh / Memory). Harmless today (a JSON-RPC POST to a REST
root 404/405s) but a latent footgun if a ControlPlane-kind upstream ever gains
a POST path — benjii-controlplane, korenet-platform and apex-elite all have
live write surfaces upstream (see W3-MCP-HUB verdicts).

## Invoke path (end-to-end)

1. `POST /api/v1/mcp/{server}/invoke` →
   `KoreNet.API/Controllers/SovereignGatewayControllers.cs`
   `McpGatewayController.Invoke` (~L285-297) — Bearer/AgentApiKey auth,
   forwards raw JSON-RPC body.
2. → `ISovereignGatewayService.PostAsync(server, "", body, corrId, ct)` →
   `KoreNet.API/Services/Gateway/SovereignGatewayService.cs`.
3. → `SovereignEndpointRegistry.Find(server)` (deny-by-default allow-list,
   `KoreNet.API/Services/Gateway/SovereignEndpointRegistry.cs`) →
   `HttpClient "SovereignGateway"` POST to `ResolveBaseUrl() + suffix`.
4. Fail-closed: non-2xx/transport fault → `GatewayResult(false, …)` →
   `GatewayHttp.ToResponse` error envelope (never a fabricated OK).

`config/fleet/mcp-hub.json` is the documented hub registry (kind vocabulary:
`Mcp` / `ControlPlane` / `Mesh` / `Memory` — identical to
`SovereignSurfaceKind`). KoreNet.API does **not** load the JSON at runtime;
the live registry is the static `SovereignEndpointRegistry` mirror, so the
gate is enforced against the enum the service actually resolves.

## Change made

`SovereignGatewayService.PostAsync` gained an optional
`SovereignSurfaceKind? requiredKind` parameter. When supplied, an endpoint
whose `Kind` differs is denied **403** with
`denied: endpoint kind '<actual>' is not invocable via this surface
(requires kind '<required>')` — the kind restriction is named in the error.

Call-site wiring (`SovereignGatewayControllers.cs`):

- `McpGatewayController.Invoke` → `requiredKind: SovereignSurfaceKind.Mcp`
  (the tool-call/state-changing surface).
- `MemoryGatewayController.Retrieve/Write` → `requiredKind:
  SovereignSurfaceKind.Memory` (vectormesh stays reachable; kind-pinned for
  symmetry).
- `requiredKind` defaults to `null`, preserving the pre-existing ungated
  contract for any future internal caller that deliberately opts out.
- Read-only status paths are untouched: `ControlPlaneGatewayController.Status`
  and `MeshGatewayController.Status` still serve ControlPlane/Mesh kinds via
  `GetStatusAsync` (GET `{statusPath}` only).

## Caller audit — no legitimate ControlPlane-kind invoke found

- The only caller of `/api/v1/mcp/{server}/invoke` is
  `korenet.mcp_invoke` in `Tools/mcp-sovereign-gateway-server/src/index.ts`
  (~L1185). Its discovery source is `GET /api/v1/mcp`, which lists only
  `kind: Mcp` entries — well-behaved callers can only pick Mcp servers.
- `korenet.mcp_call` / `korenet.mcp_tools` do **not** traverse this path; they
  open direct cluster-local `mcp-{server}` JSON-RPC sessions
  (`fleetMcpUrl(s)`, index.ts ~L422-470). That surface is unchanged and out of
  scope — it never touches `SovereignGatewayService`.
- ControlPlane reads use the separate `/api/v1/controlplane/{plane}/status`
  route — unaffected.
- `chat-gateway` (`services/chat-gateway`) reads `mcp-hub.json` for its own
  tools hub; it does not call the invoke endpoint.

Narrowest correct gate applied: kind restriction lives in the service (the
single sanctioned egress) keyed off the caller-declared surface kind, not a
hard-coded key list — so adding a new Mcp-kind server to the registry needs
no gate change, and a future ControlPlane POST path stays unreachable via
invoke.

## Tests

New: `KoreNet.API.Tests/SovereignGatewayMcpKindGateTests.cs` (7 tests, xunit,
stub `IHttpClientFactory`/`HttpMessageHandler` — same pattern as
`WatchdogControllerTests`):

| Test | Covers |
|---|---|
| `PostAsync_McpKind_InvokeAllowed` | kind:Mcp invoke allowed (200 proxied) |
| `PostAsync_ControlPlaneKind_InvokeRejected403` | ControlPlane invoke → 403 naming both kinds |
| `PostAsync_MeshKind_InvokeRejected403` | Mesh invoke → 403 |
| `PostAsync_MemoryKind_InvokeRejected403` | Memory invoke → 403 |
| `PostAsync_UnknownServer_Rejected403` | unknown key → 403 allow-list deny |
| `PostAsync_NoRequiredKind_PreservesExistingBehavior` | ungated callers unchanged |
| `PostAsync_MemorySurface_StillReachesVectormesh` | memory surface still works |

## Verification

- `dotnet build KoreNet.API.Tests/KoreNet.API.Tests.csproj` → **0 errors**
  (15 pre-existing MSB3277 Azure.Identity/ServiceBus version-conflict
  warnings, unrelated).
- `dotnet test --filter SovereignGatewayMcpKindGateTests` → **7/7 passed**.

## Incidental fix (flag for owner)

The build initially failed on a **pre-existing, unrelated** compile error in
uncommitted work: `Treasury.Module/Services/TreasuryCryptoService.cs`
referenced `execExecutionId` in the `ExecutePaymentIntentAsync` catch block
where it was declared inside the `try` (CS0103). Minimal fix applied so the
tree compiles: hoisted `string? execExecutionId = null;` above the `try`,
changed the in-try declaration to an assignment, and null-guarded the catch's
`MarkIndeterminateAsync` call — mirroring the `intentExecutionId` pattern
already used in `CreatePaymentIntentAsync` in the same file. The author of
that in-flight change should review.

## Files changed

- `KoreNet.API/Services/Gateway/SovereignGatewayService.cs` — `requiredKind`
  param on `PostAsync` + kind deny check.
- `KoreNet.API/Controllers/SovereignGatewayControllers.cs` — invoke passes
  `Mcp`; memory calls pass `Memory`; doc comments.
- `KoreNet.API.Tests/SovereignGatewayMcpKindGateTests.cs` — new (7 tests).
- `Treasury.Module/Services/TreasuryCryptoService.cs` — compile unblock only
  (see above).
- `docs/omega-master-directive/fleet/W5-MCP-GATEWAY.md` — this report.

No git commit made.
