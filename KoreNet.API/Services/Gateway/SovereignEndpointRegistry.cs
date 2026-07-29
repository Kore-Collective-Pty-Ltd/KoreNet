<<<<<<< HEAD
using System;
using System.Collections.Generic;
using System.Linq;

namespace KoreNet.API.Services.Gateway
{
    /// <summary>
    /// Kind of downstream sovereign surface fronted by the gateway. Determines
    /// the proxy verb/shape: control-planes + mesh are read (GET) status/health
    /// surfaces; MCP servers speak JSON-RPC (POST); VectorMesh memory is a
    /// read/write memory surface (POST).
    /// </summary>
    public enum SovereignSurfaceKind
    {
        ControlPlane,
        Mcp,
        Mesh,
        Memory
    }

    /// <summary>
    /// A single downstream endpoint in the sovereign fabric. The base URL is
    /// resolved from an environment variable (in-cluster service DNS / public
    /// mesh host) so nothing is hardcoded to a secret or a single environment.
    /// </summary>
    public sealed class SovereignEndpoint
    {
        public required string Key { get; init; }
        public required SovereignSurfaceKind Kind { get; init; }
        /// <summary>Environment variable holding the base URL for this endpoint.</summary>
        public required string BaseUrlEnvVar { get; init; }
        /// <summary>Fallback base URL used when the env var is unset (in-cluster DNS).</summary>
        public required string DefaultBaseUrl { get; init; }
        /// <summary>Relative path appended for a read/status probe (control-plane / mesh).</summary>
        public string StatusPath { get; init; } = "/health";
        /// <summary>Human description surfaced in the catalog.</summary>
        public string Description { get; init; } = string.Empty;

        public string ResolveBaseUrl()
            => Environment.GetEnvironmentVariable(BaseUrlEnvVar) is { Length: > 0 } v
                ? v.TrimEnd('/')
                : DefaultBaseUrl.TrimEnd('/');
    }

    /// <summary>
    /// The authoritative, allow-listed registry of sovereign endpoints the
    /// gateway is permitted to proxy to. Deny-by-default: a caller may only
    /// reach a key present here. Sourced to mirror config/fleet + .vscode/mcp.json
    /// and the sovereign control-plane topology; URLs are env-overridable.
    /// </summary>
    public static class SovereignEndpointRegistry
    {
        public static readonly IReadOnlyList<SovereignEndpoint> Endpoints = new List<SovereignEndpoint>
        {
            // ── Control planes ───────────────────────────────────────────────
            new() { Key = "benjii-controlplane", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "BENJII_CONTROLPLANE_URL",
                    DefaultBaseUrl = "http://benjii-controlplane.default.svc.cluster.local",
                    StatusPath = "/health", Description = "Benjii Prime control-plane host (governed orchestration)." },
            new() { Key = "mcp-control-plane", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "MCP_CONTROL_PLANE_URL",
                    DefaultBaseUrl = "https://mcp-control-plane.korenet.cloud",
                    StatusPath = "/health", Description = "MCP control-plane server (service health + recovery runbooks)." },
            new() { Key = "apex-elite", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "APEX_ELITE_URL",
                    DefaultBaseUrl = "http://apex-elite.default.svc.cluster.local",
                    StatusPath = "/api/apex-elite/topology", Description = "Apex Elite master control plane (portal/ecosystem topology)." },

            // ── Sovereign control-plane services (read posture only) ─────────
            new() { Key = "pnr", Kind = SovereignSurfaceKind.ControlPlane, BaseUrlEnvVar = "PNR_PREFLIGHT_URL",
                    DefaultBaseUrl = "http://koreops-pnr.default.svc.cluster.local",
                    StatusPath = "/api/v1/pnr/go-live/status", Description = "PNR go-live arming state (read-only preflight)." },
            new() { Key = "sentinel", Kind = SovereignSurfaceKind.ControlPlane, BaseUrlEnvVar = "SENTINEL_URL",
                    DefaultBaseUrl = "http://sentinel.default.svc.cluster.local", StatusPath = "/health",
                    Description = "Sentinel security control plane (posture read)." },
            new() { Key = "koreoracle", Kind = SovereignSurfaceKind.ControlPlane, BaseUrlEnvVar = "KOREORACLE_URL",
                    DefaultBaseUrl = "https://koreoracle.korenet.cloud", StatusPath = "/health",
                    Description = "KoreOracle price/market/provenance control plane (read)." },

            // ── MCP fleet (JSON-RPC over HTTP) ───────────────────────────────
            new() { Key = "korenet",     Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_KORENET_URL",     DefaultBaseUrl = "https://mcp-korenet.korenet.cloud/mcp",     Description = "KoreNet observability MCP." },
            new() { Key = "eventbus",    Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_EVENTBUS_URL",    DefaultBaseUrl = "https://mcp-eventbus.korenet.cloud/mcp",    Description = "EventBus MCP (peek/receive/publish)." },
            new() { Key = "graph",       Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_GRAPH_URL",       DefaultBaseUrl = "https://mcp-graph.korenet.cloud/mcp",       Description = "Microsoft Graph MCP (Teams messaging)." },
            new() { Key = "runbook",     Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_RUNBOOK_URL",     DefaultBaseUrl = "https://mcp-runbook-executor.korenet.cloud/mcp", Description = "Runbook executor MCP (gated)." },
            new() { Key = "payments",    Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_PAYMENTS_URL",    DefaultBaseUrl = "https://mcp-payments.korenet.cloud/mcp",    Description = "Payments observability MCP (read)." },
            new() { Key = "settlement",  Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_SETTLEMENT_URL",  DefaultBaseUrl = "https://mcp-settlement.korenet.cloud/mcp",  Description = "Settlement observability MCP (read)." },
            new() { Key = "ull",         Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_ULL_URL",         DefaultBaseUrl = "https://mcp-ull.korenet.cloud/mcp",         Description = "ULL liquidity MCP (read)." },
            new() { Key = "koreoracle-mcp", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_KOREORACLE_URL", DefaultBaseUrl = "https://mcp-koreoracle.korenet.cloud/mcp", Description = "KoreOracle MCP (price/market/provenance read)." },
            new() { Key = "atomic-settlement", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_ATOMIC_SETTLEMENT_URL", DefaultBaseUrl = "https://mcp-atomic-settlement.korenet.cloud/mcp", Description = "Atomic settlement MCP (read)." },
            new() { Key = "escrow-smart-contracts", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_ESCROW_URL", DefaultBaseUrl = "https://mcp-escrow-smart-contracts.korenet.cloud/mcp", Description = "Escrow smart-contracts MCP (read)." },
            new() { Key = "control-plane", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_CONTROL_PLANE_RPC_URL", DefaultBaseUrl = "https://mcp-control-plane.korenet.cloud/mcp", Description = "Control-plane MCP (service health)." },
            new() { Key = "github",      Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_GITHUB_URL",      DefaultBaseUrl = "https://mcp-github.korenet.cloud/mcp",      Description = "GitHub MCP (repo/PR/actions read)." },
            new() { Key = "fabric-proxy", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_FABRIC_PROXY_URL", DefaultBaseUrl = "https://mcp-fabric-proxy.korenet.cloud/mcp", Description = "Fabric-proxy MCP (governed writes)." },
            new() { Key = "postgres",    Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_POSTGRES_URL",    DefaultBaseUrl = "https://mcp-postgres.korenet.cloud/mcp",    Description = "Postgres MCP (read-only SELECT)." },
            new() { Key = "devin",       Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_DEVIN_URL",       DefaultBaseUrl = "https://mcp-devin.korenet.cloud/mcp",       Description = "Devin automation MCP (gated session)." },

            // ── Mesh (fleet topology + heartbeats served by this API) ────────
            new() { Key = "fleet-topology", Kind = SovereignSurfaceKind.Mesh, BaseUrlEnvVar = "MESH_TOPOLOGY_URL",
                    DefaultBaseUrl = "http://127.0.0.1", StatusPath = "/api/v1/fleet/agents",
                    Description = "Fleet topology + agent registry (mesh membership)." },

            // ── VectorMesh unified memory (via Benjii Prime backend) ─────────
            new() { Key = "vectormesh", Kind = SovereignSurfaceKind.Memory, BaseUrlEnvVar = "VECTORMESH_GATEWAY_URL",
                    DefaultBaseUrl = "http://benjii-prime.default.svc.cluster.local",
                    StatusPath = "/api/memory/health", Description = "VectorMesh unified durable memory (retrieve/write)." },

            // ── Sovereign gateway peers (read status only; NO execute path) ──
            // Eternal Gateway (treaty registry) + FastPass (settlement fast-path)
            // are exposed to the fleet as read-only control-plane surfaces. The
            // gateway proxies ONLY the liveness/status probe — it never fronts a
            // treaty mutation or a settlement submit/advance/fail (financial
            // execution stays off the declarative-agent surface, per doctrine).
            new() { Key = "eternal-gateway", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "ETERNAL_GATEWAY_URL",
                    DefaultBaseUrl = "http://eternal-gateway.korenet.svc.cluster.local",
                    StatusPath = "/health/live", Description = "Eternal Gateway treaty registry (read status only)." },
            new() { Key = "fastpass", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "FASTPASS_URL",
                    DefaultBaseUrl = "http://fastpass.korenet.svc.cluster.local",
                    StatusPath = "/health/live", Description = "FastPass settlement fast-path (read status only; no execution via gateway)." },

            // KoreSwiftNet gateway (SWIFT FIN/ISO20022 bridge). Exposed to the
            // fleet as a read-only status surface only — the gateway proxies the
            // liveness probe, NEVER the value-bearing /payment, /pain001, /pacs008
            // or the non-value-bearing /status-request transmit path (SWIFT
            // outbound stays off the declarative-agent surface, per doctrine).
            new() { Key = "swiftnet", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "SWIFT_GATEWAY_URL",
                    DefaultBaseUrl = "http://swift-gateway.default.svc.cluster.local:8080",
                    StatusPath = "/api/SwiftNet/health", Description = "KoreSwiftNet SWIFT gateway (read status only; no transmit via gateway)." },

            // ── Sovereign operations / governance control planes (read only) ─
            // KoreOps (ops orchestration), GBCC (governance / arm control plane),
            // Watchdog (MCP-fleet uptime + registry) and KORS (go-live readiness)
            // are fronted as read-only liveness/status surfaces. The gateway NEVER
            // proxies an arm, go-live trigger, restart or any state-change — those
            // stay behind the runbook-executor confirmation phrase + PNR preflight.
            new() { Key = "koreops", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "KOREOPS_URL",
                    DefaultBaseUrl = "http://korenet-koreops.default.svc.cluster.local",
                    StatusPath = "/health", Description = "KoreOps operations control plane (read status only)." },
            new() { Key = "gbcc", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "GBCC_URL",
                    DefaultBaseUrl = "http://gbcc.default.svc.cluster.local:8080",
                    StatusPath = "/health", Description = "GBCC governance / arm control plane (read status only; no arm via gateway)." },
            new() { Key = "watchdog", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "WATCHDOG_URL",
                    DefaultBaseUrl = "http://watchdog.default.svc.cluster.local",
                    StatusPath = "/health", Description = "Watchdog MCP-fleet uptime + registry (read status only)." },
            new() { Key = "kors", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "KORS_URL",
                    DefaultBaseUrl = "http://kors-golive.default.svc.cluster.local:8080",
                    StatusPath = "/health", Description = "KORS go-live readiness control plane (read status only; no go-live via gateway)." },
        };

        public static SovereignEndpoint? Find(string key)
            => Endpoints.FirstOrDefault(e => string.Equals(e.Key, key, StringComparison.OrdinalIgnoreCase));

        public static IEnumerable<SovereignEndpoint> OfKind(SovereignSurfaceKind kind)
            => Endpoints.Where(e => e.Kind == kind);
    }
}
=======
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace KoreNet.API.Services.Gateway
{
    /// <summary>
    /// Kind of downstream sovereign surface fronted by the gateway. Determines
    /// the proxy verb/shape: control-planes + mesh are read (GET) status/health
    /// surfaces; MCP servers speak JSON-RPC (POST); VectorMesh memory is a
    /// read/write memory surface (POST).
    /// </summary>
    public enum SovereignSurfaceKind
    {
        ControlPlane,
        Mcp,
        Mesh,
        Memory
    }

    /// <summary>
    /// Scope tier for a hub endpoint (scope model "b"): <c>Read</c> surfaces are
    /// visible fleet-wide (any agent may load/invoke); <c>WriteGated</c> surfaces
    /// require an explicit grant and remain behind the state-change gate
    /// (confirmation phrase + PNR preflight; writes route via fabric-proxy).
    /// </summary>
    public enum MeshTier
    {
        Read,
        WriteGated
    }

    /// <summary>
    /// A single downstream endpoint in the sovereign fabric. The base URL is
    /// resolved from an environment variable (in-cluster service DNS / public
    /// mesh host) so nothing is hardcoded to a secret or a single environment.
    /// </summary>
    public sealed class SovereignEndpoint
    {
        public required string Key { get; init; }
        public required SovereignSurfaceKind Kind { get; init; }
        /// <summary>Environment variable holding the base URL for this endpoint.</summary>
        public required string BaseUrlEnvVar { get; init; }
        /// <summary>Fallback base URL used when the env var is unset (in-cluster DNS).</summary>
        public required string DefaultBaseUrl { get; init; }
        /// <summary>Relative path appended for a read/status probe (control-plane / mesh).</summary>
        public string StatusPath { get; init; } = "/health";
        /// <summary>Human description surfaced in the catalog.</summary>
        public string Description { get; init; } = string.Empty;
        /// <summary>Scope tier (model "b"): Read = fleet-wide visible; WriteGated = explicit grant + state-change gate.</summary>
        public MeshTier Tier { get; init; } = MeshTier.Read;
        /// <summary>Whether a live endpoint is actually deployed. Non-deployed entries are documented in the
        /// single hub registry but EXCLUDED from the served catalog (never advertise a dead server).</summary>
        public bool Deployed { get; init; } = true;

        public string ResolveBaseUrl()
            => Environment.GetEnvironmentVariable(BaseUrlEnvVar) is { Length: > 0 } v
                ? v.TrimEnd('/')
                : DefaultBaseUrl.TrimEnd('/');
    }

    /// <summary>
    /// The authoritative, allow-listed registry of sovereign endpoints the
    /// gateway is permitted to proxy to. Deny-by-default: a caller may only
    /// reach a key present here. Sourced to mirror config/fleet + .vscode/mcp.json
    /// and the sovereign control-plane topology; URLs are env-overridable.
    /// </summary>
    public static class SovereignEndpointRegistry
    {
        /// <summary>
        /// Built-in default registry — the fail-safe fallback used verbatim when the
        /// single-source-of-truth hub file (config/fleet/mcp-hub.json) is absent or
        /// invalid. Behaviour is IDENTICAL to before when no hub file is present.
        /// </summary>
        private static readonly IReadOnlyList<SovereignEndpoint> BuiltIn = new List<SovereignEndpoint>
        {
            // ── Control planes ───────────────────────────────────────────────
            new() { Key = "benjii-controlplane", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "BENJII_CONTROLPLANE_URL",
                    DefaultBaseUrl = "http://benjii-controlplane.default.svc.cluster.local",
                    StatusPath = "/health", Description = "Benjii Prime control-plane host (governed orchestration)." },
            new() { Key = "mcp-control-plane", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "MCP_CONTROL_PLANE_URL",
                    DefaultBaseUrl = "https://mcp-control-plane.korenet.cloud",
                    StatusPath = "/health", Description = "MCP control-plane server (service health + recovery runbooks)." },
            new() { Key = "apex-elite", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "APEX_ELITE_URL",
                    DefaultBaseUrl = "http://apex-elite.default.svc.cluster.local",
                    StatusPath = "/api/apex-elite/topology", Description = "Apex Elite master control plane (portal/ecosystem topology)." },

            // ── Sovereign control-plane services (read posture only) ─────────
            new() { Key = "pnr", Kind = SovereignSurfaceKind.ControlPlane, BaseUrlEnvVar = "PNR_PREFLIGHT_URL",
                    DefaultBaseUrl = "http://koreops-pnr.default.svc.cluster.local",
                    StatusPath = "/api/v1/pnr/go-live/status", Description = "PNR go-live arming state (read-only preflight)." },
            new() { Key = "sentinel", Kind = SovereignSurfaceKind.ControlPlane, BaseUrlEnvVar = "SENTINEL_URL",
                    DefaultBaseUrl = "http://sentinel.default.svc.cluster.local", StatusPath = "/health",
                    Description = "Sentinel security control plane (posture read)." },
            new() { Key = "koreoracle", Kind = SovereignSurfaceKind.ControlPlane, BaseUrlEnvVar = "KOREORACLE_URL",
                    DefaultBaseUrl = "https://koreoracle.korenet.cloud", StatusPath = "/health",
                    Description = "KoreOracle price/market/provenance control plane (read)." },

            // ── MCP fleet (JSON-RPC over HTTP) ───────────────────────────────
            new() { Key = "korenet",     Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_KORENET_URL",     DefaultBaseUrl = "https://mcp-korenet.korenet.cloud/mcp",     Description = "KoreNet observability MCP." },
            new() { Key = "eventbus",    Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_EVENTBUS_URL",    DefaultBaseUrl = "https://mcp-eventbus.korenet.cloud/mcp",    Description = "EventBus MCP (peek/receive/publish)." },
            new() { Key = "graph",       Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_GRAPH_URL",       DefaultBaseUrl = "https://mcp-graph.korenet.cloud/mcp",       Description = "Microsoft Graph MCP (Teams messaging)." },
            new() { Key = "runbook",     Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_RUNBOOK_URL",     DefaultBaseUrl = "https://mcp-runbook-executor.korenet.cloud/mcp", Description = "Runbook executor MCP (gated)." },
            new() { Key = "payments",    Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_PAYMENTS_URL",    DefaultBaseUrl = "https://mcp-payments.korenet.cloud/mcp",    Description = "Payments observability MCP (read)." },
            new() { Key = "settlement",  Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_SETTLEMENT_URL",  DefaultBaseUrl = "https://mcp-settlement.korenet.cloud/mcp",  Description = "Settlement observability MCP (read)." },
            new() { Key = "ull",         Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_ULL_URL",         DefaultBaseUrl = "https://mcp-ull.korenet.cloud/mcp",         Description = "ULL liquidity MCP (read)." },
            new() { Key = "koreoracle-mcp", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_KOREORACLE_URL", DefaultBaseUrl = "https://mcp-koreoracle.korenet.cloud/mcp", Description = "KoreOracle MCP (price/market/provenance read)." },
            new() { Key = "atomic-settlement", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_ATOMIC_SETTLEMENT_URL", DefaultBaseUrl = "https://mcp-atomic-settlement.korenet.cloud/mcp", Description = "Atomic settlement MCP (read)." },
            new() { Key = "escrow-smart-contracts", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_ESCROW_URL", DefaultBaseUrl = "https://mcp-escrow-smart-contracts.korenet.cloud/mcp", Description = "Escrow smart-contracts MCP (read)." },
            new() { Key = "control-plane", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_CONTROL_PLANE_RPC_URL", DefaultBaseUrl = "https://mcp-control-plane.korenet.cloud/mcp", Description = "Control-plane MCP (service health)." },
            new() { Key = "github",      Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_GITHUB_URL",      DefaultBaseUrl = "https://mcp-github.korenet.cloud/mcp",      Description = "GitHub MCP (repo/PR/actions read)." },
            new() { Key = "fabric-proxy", Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_FABRIC_PROXY_URL", DefaultBaseUrl = "https://mcp-fabric-proxy.korenet.cloud/mcp", Description = "Fabric-proxy MCP (governed writes)." },
            new() { Key = "postgres",    Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_POSTGRES_URL",    DefaultBaseUrl = "https://mcp-postgres.korenet.cloud/mcp",    Description = "Postgres MCP (read-only SELECT)." },
            new() { Key = "devin",       Kind = SovereignSurfaceKind.Mcp, BaseUrlEnvVar = "MCP_DEVIN_URL",       DefaultBaseUrl = "https://mcp-devin.korenet.cloud/mcp",       Description = "Devin automation MCP (gated session)." },

            // ── Mesh (fleet topology + heartbeats served by this API) ────────
            new() { Key = "fleet-topology", Kind = SovereignSurfaceKind.Mesh, BaseUrlEnvVar = "MESH_TOPOLOGY_URL",
                    DefaultBaseUrl = "http://127.0.0.1", StatusPath = "/api/v1/fleet/agents",
                    Description = "Fleet topology + agent registry (mesh membership)." },

            // ── VectorMesh unified memory (via Benjii Prime backend) ─────────
            new() { Key = "vectormesh", Kind = SovereignSurfaceKind.Memory, BaseUrlEnvVar = "VECTORMESH_GATEWAY_URL",
                    DefaultBaseUrl = "http://benjii-prime.default.svc.cluster.local",
                    StatusPath = "/api/memory/health", Description = "VectorMesh unified durable memory (retrieve/write)." },

            // ── Sovereign gateway peers (read status only; NO execute path) ──
            // Eternal Gateway (treaty registry) + FastPass (settlement fast-path)
            // are exposed to the fleet as read-only control-plane surfaces. The
            // gateway proxies ONLY the liveness/status probe — it never fronts a
            // treaty mutation or a settlement submit/advance/fail (financial
            // execution stays off the declarative-agent surface, per doctrine).
            new() { Key = "eternal-gateway", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "ETERNAL_GATEWAY_URL",
                    DefaultBaseUrl = "http://eternal-gateway.korenet.svc.cluster.local",
                    StatusPath = "/health/live", Description = "Eternal Gateway treaty registry (read status only)." },
            new() { Key = "fastpass", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "FASTPASS_URL",
                    DefaultBaseUrl = "http://fastpass.korenet.svc.cluster.local",
                    StatusPath = "/health/live", Description = "FastPass settlement fast-path (read status only; no execution via gateway)." },

            // KoreSwiftNet gateway (SWIFT FIN/ISO20022 bridge). Exposed to the
            // fleet as a read-only status surface only - the gateway proxies the
            // liveness probe, NEVER the value-bearing /payment, /pain001, /pacs008
            // or the non-value-bearing /status-request transmit path (SWIFT
            // outbound stays off the declarative-agent surface, per doctrine).
            new() { Key = "swiftnet", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "SWIFT_GATEWAY_URL",
                    DefaultBaseUrl = "http://swift-gateway.default.svc.cluster.local:8080",
                    StatusPath = "/api/SwiftNet/health", Description = "KoreSwiftNet SWIFT gateway (read status only; no transmit via gateway)." },

            // Sovereign operations / governance control planes (read only):
            // KoreOps (ops orchestration), GBCC (governance / arm control plane),
            // Watchdog (MCP-fleet uptime + registry) and KORS (go-live readiness)
            // are fronted as read-only liveness/status surfaces. The gateway NEVER
            // proxies an arm, go-live trigger, restart or any state-change - those
            // stay behind the runbook-executor confirmation phrase + PNR preflight.
            new() { Key = "koreops", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "KOREOPS_URL",
                    DefaultBaseUrl = "http://korenet-koreops.default.svc.cluster.local",
                    StatusPath = "/health", Description = "KoreOps operations control plane (read status only)." },
            new() { Key = "gbcc", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "GBCC_URL",
                    DefaultBaseUrl = "http://gbcc.default.svc.cluster.local:8080",
                    StatusPath = "/health", Description = "GBCC governance / arm control plane (read status only; no arm via gateway)." },
            new() { Key = "watchdog", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "WATCHDOG_URL",
                    DefaultBaseUrl = "http://watchdog.default.svc.cluster.local",
                    StatusPath = "/health", Description = "Watchdog MCP-fleet uptime + registry (read status only)." },
            new() { Key = "kors", Kind = SovereignSurfaceKind.ControlPlane,
                    BaseUrlEnvVar = "KORS_URL",
                    DefaultBaseUrl = "http://kors-golive.default.svc.cluster.local:8080",
                    StatusPath = "/health", Description = "KORS go-live readiness control plane (read status only; no go-live via gateway)." },
        };

        // ── Single source of truth: config/fleet/mcp-hub.json (fail-safe) ────
        // Resolved ONCE. If the hub file is present + valid it is authoritative
        // (non-deployed entries excluded from the served catalog); otherwise the
        // built-in list is used verbatim. Never throws — any fault falls back to
        // BuiltIn so the gateway can never be broken by a bad/absent hub file.
        private static readonly Lazy<IReadOnlyList<SovereignEndpoint>> _resolved = new(BuildRegistry);

        /// <summary>
        /// The authoritative, allow-listed served catalog (deny-by-default). Backed
        /// by the single hub registry file when valid, else the built-in fallback.
        /// </summary>
        public static IReadOnlyList<SovereignEndpoint> Endpoints => _resolved.Value;

        private static readonly JsonSerializerOptions HubJsonOpts = new() { PropertyNameCaseInsensitive = true };

        private static IReadOnlyList<SovereignEndpoint> BuildRegistry()
        {
            try
            {
                var path = ResolveHubPath();
                if (path is null) return BuiltIn;
                var doc = JsonSerializer.Deserialize<HubFile>(File.ReadAllText(path), HubJsonOpts);
                var entries = doc?.Servers;
                if (entries is null || entries.Count < 8) return BuiltIn; // sanity: never nuke the catalog on a truncated file

                var mapped = new List<SovereignEndpoint>();
                foreach (var s in entries)
                {
                    if (string.IsNullOrWhiteSpace(s.Key) || string.IsNullOrWhiteSpace(s.DefaultBaseUrl)) continue;
                    if (!Enum.TryParse<SovereignSurfaceKind>(s.Kind, ignoreCase: true, out var kind)) continue;
                    if (!s.Deployed) continue; // documented in the hub file, but never advertised until deployed
                    mapped.Add(new SovereignEndpoint
                    {
                        Key = s.Key!,
                        Kind = kind,
                        BaseUrlEnvVar = s.BaseUrlEnvVar ?? string.Empty,
                        DefaultBaseUrl = s.DefaultBaseUrl!,
                        StatusPath = string.IsNullOrWhiteSpace(s.StatusPath) ? "/health" : s.StatusPath!,
                        Description = s.Description ?? string.Empty,
                        Tier = string.Equals(s.Tier, "WriteGated", StringComparison.OrdinalIgnoreCase) ? MeshTier.WriteGated : MeshTier.Read,
                        Deployed = true,
                    });
                }
                return mapped.Count >= 8 ? mapped : BuiltIn;
            }
            catch
            {
                // Fail-safe: any parse/IO fault -> built-in registry, gateway unaffected.
                return BuiltIn;
            }
        }

        private static string? ResolveHubPath()
        {
            var env = Environment.GetEnvironmentVariable("MCP_HUB_REGISTRY");
            if (!string.IsNullOrWhiteSpace(env) && File.Exists(env)) return env;
            foreach (var candidate in new[]
            {
                Path.Combine(AppContext.BaseDirectory, "config", "fleet", "mcp-hub.json"),
                Path.Combine(Directory.GetCurrentDirectory(), "config", "fleet", "mcp-hub.json"),
                "/app/config/fleet/mcp-hub.json",
            })
            {
                if (File.Exists(candidate)) return candidate;
            }
            return null;
        }

        private sealed class HubFile { public List<HubEntry>? Servers { get; set; } }

        private sealed class HubEntry
        {
            public string? Key { get; set; }
            public string? Kind { get; set; }
            public string? BaseUrlEnvVar { get; set; }
            public string? DefaultBaseUrl { get; set; }
            public string? StatusPath { get; set; }
            public string? Description { get; set; }
            public string? Tier { get; set; }
            public bool Deployed { get; set; } = true;
        }

        public static SovereignEndpoint? Find(string key)
            => Endpoints.FirstOrDefault(e => string.Equals(e.Key, key, StringComparison.OrdinalIgnoreCase));

        public static IEnumerable<SovereignEndpoint> OfKind(SovereignSurfaceKind kind)
            => Endpoints.Where(e => e.Kind == kind);
    }
}
>>>>>>> origin/main
