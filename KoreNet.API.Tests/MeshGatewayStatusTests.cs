using System.Reflection;
using KoreNet.API.Controllers;
using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Gateway;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Incident #9589: GET /api/v1/mesh/status must be served from the local fleet
/// registry + heartbeat store. The previous implementation proxied to the
/// "fleet-topology" gateway surface (default http://127.0.0.1, no port) whose
/// downstream demands ServiceCaller auth the gateway never sends — every call
/// fail-closed to HTTP 502 and agents.discover returned "Sovereign gateway
/// HTTP 502". The snapshot must return the same projection as
/// /api/v1/fleet/agents without any network hop.
/// </summary>
public sealed class MeshGatewayStatusTests
{
    private sealed class StubFleetRegistry : IFleetRegistry
    {
        public IReadOnlyList<FleetAgentEntry> Agents { get; } = new List<FleetAgentEntry>
        {
            new("agent-1", "agent-one", "Agent One", new[] { "topic.err" }, new[] { "topic.dom" }),
            new("agent-2", "agent-two", "Agent Two", Array.Empty<string>(), Array.Empty<string>())
            {
                Status = "inactive"
            },
        };
    }

    private sealed class StubHeartbeatStore : IFleetHeartbeatStore
    {
        private readonly DateTime _beat = new(2026, 12, 26, 12, 0, 0, DateTimeKind.Utc);

        public void Record(string agentId, string? source = null, int errorCount = 0, float load = 0f) { }

        public bool TryGet(string agentId, out AgentHeartbeatState state)
        {
            if (agentId == "agent-1")
            {
                state = new AgentHeartbeatState { LastHeartbeat = _beat, Source = "test" };
                return true;
            }
            state = null!;
            return false;
        }

        public IReadOnlyDictionary<string, AgentHeartbeatState> Snapshot() =>
            new Dictionary<string, AgentHeartbeatState>();
    }

    private static MeshGatewayController BuildController()
    {
        var controller = new MeshGatewayController(
            new StubFleetRegistry(),
            new StubHeartbeatStore(),
            NullLogger<MeshGatewayController>.Instance)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() }
        };
        return controller;
    }

    [Fact]
    public void Status_ReturnsActiveAgentsWithHeartbeats_WithoutGatewayProxy()
    {
        var result = BuildController().Status();

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = System.Text.Json.JsonSerializer.SerializeToElement(ok.Value);
        Assert.True(payload.GetProperty("totalCount").GetInt32() == 2);
        Assert.True(payload.GetProperty("activeCount").GetInt32() == 1);

        var agents = payload.GetProperty("agents");
        Assert.Equal(1, agents.GetArrayLength());
        var agent = agents[0];
        Assert.Equal("agent-1", agent.GetProperty("agentId").GetString());
        Assert.Equal("agent-one", agent.GetProperty("shortName").GetString());
        Assert.Equal("2026-12-26T12:00:00Z", agent.GetProperty("lastHeartbeat").GetString());
    }

    [Fact]
    public void Status_DoesNotDependOnSovereignGatewayService()
    {
        // MeshGatewayController must not proxy through ISovereignGatewayService:
        // the fleet-topology surface is unauthenticated-transport-broken (502).
        var ctor = typeof(MeshGatewayController).GetConstructors().Single();
        Assert.DoesNotContain(
            ctor.GetParameters(),
            p => p.ParameterType == typeof(ISovereignGatewayService));
    }
}
