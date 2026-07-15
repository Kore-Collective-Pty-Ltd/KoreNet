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
        };

        public static SovereignEndpoint? Find(string key)
            => Endpoints.FirstOrDefault(e => string.Equals(e.Key, key, StringComparison.OrdinalIgnoreCase));

        public static IEnumerable<SovereignEndpoint> OfKind(SovereignSurfaceKind kind)
            => Endpoints.Where(e => e.Kind == kind);
    }
}
