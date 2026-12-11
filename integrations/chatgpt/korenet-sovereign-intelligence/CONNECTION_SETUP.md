# Connection setup — 0.17.0

The Sovereign plugin now uses https://mcp-sovereign.korenet.cloud/mcp. All formerly edge-routed module aliases also use that gateway. The standalone sovereign-intelligence-oauth duplicate is removed, while OAuth remains on each gateway declaration.

Gateway Entra app: b145aae8-d696-45db-b2f3-edb06cf75c32. Resource: https://mcp-sovereign.korenet.cloud. Scopes: https://mcp-sovereign.korenet.cloud/KoreNet.Read and https://mcp-sovereign.korenet.cloud/KoreNet.Write, with openid/profile. This configuration differs from the retired edge's app and user_impersonation scope. Client secret is entered only through supported secure host setup. Existing edge tokens/connection registrations must not be assumed valid for the gateway.

The gateway metadata and health endpoints returned HTTP 200 in an earlier read-only check. The latest initialization attempts from this execution environment timed out. Successful user login and tools/list are not verified. Do not invoke the gateway's registration endpoint merely as a probe; the inspected implementation can return preprovisioned client credentials and modify redirect registrations.

Node Desk, Payroll, Sovereign Bridge and MCP Hub remain explicit gateway module aliases because distinct public service endpoints for them were not verified. A label is not a separate route.

GO LIVE, runbook execution, sovereign signing, memory, presence, knowledge graph and GBCC now have their own source-configured HTTPS URLs. Their direct OAuth/bearer/mTLS requirements and reachability remain unverified. No auth:none setting, credential, certificate or fabricated scope is added for those services. Configure and authenticate each according to its actual service contract before invocation.

Microsoft Work IQ keeps its own endpoint and advertised scope. No KoreNet credentials are copied to Microsoft.

A native settings Connect button is managed by the host; declarations alone do not create one. Supported host registration and user sign-in remain required.

The new master-sovereign-intelligence skill consolidates recovered Omega/Global General Benjii requirements and the current task. It is newly authored workflow guidance, not a recovered verbatim historical prompt. Agent/persona skills must use verified registry identifiers and correlated request/reply transport, not impersonation.
