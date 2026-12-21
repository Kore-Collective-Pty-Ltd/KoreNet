using Microsoft.Extensions.Configuration;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Logging.Abstractions;
using Sentinel.OmniView.Console.Models;
using Sentinel.OmniView.Console.Services;
using Xunit;

namespace Sentinel.OmniView.Console.Tests;

public sealed class SuperNodeCommandCenterServiceTests : IDisposable
{
    private readonly string _dir = Directory.CreateTempSubdirectory("supernode-cc-").FullName;

    public void Dispose() => Directory.Delete(_dir, recursive: true);

    private static JsonObject ValidSnapshot() => new()
    {
        ["schema"] = SuperNodeCommandCenterSnapshot.ExpectedSchema,
        ["mode"] = "READ_ONLY",
        ["source"] = new JsonObject { ["registrySha256"] = "abc123", ["registry"] = "config/supernodes/supernode-registry.v1.yaml" },
        ["controls"] = new JsonObject { ["mutatingControls"] = new JsonArray(), ["approvalsRecordedInConsole"] = false },
        ["summary"] = new JsonObject { ["nodes"] = 1, ["byCertification"] = new JsonObject { ["NOT_CERTIFIED"] = 1 } },
        ["omegaTopology"] = new JsonObject { ["schema"] = OmegaTopology.ExpectedSchema },
        ["nodes"] = new JsonArray
        {
            new JsonObject
            {
                ["id"] = "SN-AI-GENERAL-BENJII-EXTERNAL",
                ["certification"] = "NOT_CERTIFIED",
                ["externalIdentity"] = new JsonObject { ["verified"] = false, ["level"] = 0 },
                ["blockers"] = new JsonArray { new JsonObject { ["owner"] = "Bryan", ["requirement"] = "agent ID" } },
                ["dimensions"] = new JsonObject { ["Identity"] = "FAIL", ["Omega"] = "FAIL" },
            },
        },
    };

    private SuperNodeCommandCenterService ServiceFor(string? json)
    {
        var path = Path.Combine(_dir, "snapshot.json");
        if (json is not null)
        {
            File.WriteAllText(path, json);
        }
        return new SuperNodeCommandCenterService(path, NullLogger<SuperNodeCommandCenterService>.Instance);
    }

    [Fact]
    public void LoadsValidSnapshot()
    {
        var result = ServiceFor(ValidSnapshot().ToJsonString()).Load();

        Assert.True(result.Available);
        var node = Assert.Single(result.Snapshot!.Nodes);
        Assert.Equal("NOT_CERTIFIED", node.Certification);
        Assert.False(node.ExternalIdentity!.Verified);
        Assert.Equal("Bryan", Assert.Single(node.Blockers).Owner);
    }

    [Fact]
    public void MissingSnapshotFailsClosed()
    {
        var result = ServiceFor(null).Load();

        Assert.False(result.Available);
        Assert.Null(result.Snapshot);
        Assert.Contains("not found", result.Error);
    }

    [Fact]
    public void MalformedSnapshotFailsClosed()
    {
        var result = ServiceFor("{ not json").Load();

        Assert.False(result.Available);
        Assert.Contains("could not be read", result.Error);
    }

    [Theory]
    [InlineData("schema")]
    [InlineData("mode")]
    [InlineData("mutatingControls")]
    [InlineData("approvalsRecordedInConsole")]
    [InlineData("nodeCount")]
    [InlineData("registrySha256")]
    [InlineData("nullControls")]
    [InlineData("nullSource")]
    [InlineData("nullSummary")]
    [InlineData("nullNodes")]
    [InlineData("nullNode")]
    [InlineData("topologySchema")]
    public void RejectsSnapshotsThatAreNotTrustworthyReadOnlyViews(string defect)
    {
        var snapshot = ValidSnapshot();
        switch (defect)
        {
            case "schema": snapshot["schema"] = "korenet.supernode-command-center/v0"; break;
            case "mode": snapshot["mode"] = "READ_WRITE"; break;
            case "mutatingControls": snapshot["controls"]!["mutatingControls"] = new JsonArray("approve"); break;
            case "approvalsRecordedInConsole": snapshot["controls"]!["approvalsRecordedInConsole"] = true; break;
            case "nodeCount": snapshot["summary"]!["nodes"] = 2; break;
            case "registrySha256": snapshot["source"]!["registrySha256"] = ""; break;
            case "nullControls": snapshot["controls"] = null; break;
            case "nullSource": snapshot["source"] = null; break;
            case "nullSummary": snapshot["summary"] = null; break;
            case "nullNodes": snapshot["nodes"] = null; break;
            case "nullNode": snapshot["nodes"] = new JsonArray((JsonNode?)null); snapshot["summary"]!["nodes"] = 1; break;
            case "topologySchema": snapshot["omegaTopology"]!["schema"] = "korenet.omega-topology/v0"; break;
        }

        var result = ServiceFor(snapshot.ToJsonString()).Load();

        Assert.False(result.Available);
        Assert.NotNull(result.Error);
    }

    [Fact]
    public void ReloadsWhenSnapshotChanges()
    {
        var service = ServiceFor("{ not json");
        Assert.False(service.Load().Available);

        var path = Path.Combine(_dir, "snapshot.json");
        File.WriteAllText(path, ValidSnapshot().ToJsonString());
        File.SetLastWriteTimeUtc(path, DateTime.UtcNow.AddMinutes(1));

        Assert.True(service.Load().Available);
    }

    private sealed class RecordingErrorPublisher : IInfrastructureErrorPublisher
    {
        public List<InfrastructureError> Published { get; } = new();

        public Task PublishAsync(InfrastructureError error, CancellationToken ct = default)
        {
            Published.Add(error);
            return Task.CompletedTask;
        }
    }

    [Theory]
    [InlineData(null, "SUPERNODE_SNAPSHOT_MISSING")]
    [InlineData("{ not json", "SUPERNODE_SNAPSHOT_UNREADABLE")]
    [InlineData("{\"schema\": \"other\"}", "SUPERNODE_SNAPSHOT_INVALID")]
    public void RoutesSnapshotFailuresToInfrastructureErrors(string? json, string expectedCode)
    {
        var path = Path.Combine(_dir, "snapshot.json");
        if (json is not null)
        {
            File.WriteAllText(path, json);
        }
        var errors = new RecordingErrorPublisher();
        var service = new SuperNodeCommandCenterService(path, NullLogger<SuperNodeCommandCenterService>.Instance, errors);

        var result = service.Load("corr-123");

        Assert.False(result.Available);
        var routed = Assert.Single(errors.Published);
        Assert.Equal(expectedCode, routed.Code);
        Assert.Equal("HIGH", routed.Severity);
        Assert.Equal("corr-123", routed.CorrelationId);
        Assert.Equal(result.Error, routed.Message);
    }

    [Fact]
    public void RoutesEachFailureReasonOnceUntilRecovered()
    {
        var path = Path.Combine(_dir, "snapshot.json");
        var errors = new RecordingErrorPublisher();
        var service = new SuperNodeCommandCenterService(path, NullLogger<SuperNodeCommandCenterService>.Instance, errors);

        service.Load();
        service.Load();
        Assert.Single(errors.Published);
        Assert.False(string.IsNullOrWhiteSpace(errors.Published[0].CorrelationId));

        File.WriteAllText(path, ValidSnapshot().ToJsonString());
        Assert.True(service.Load().Available);
        File.Delete(path);
        service.Load();

        Assert.Equal(2, errors.Published.Count);
    }

    [Theory]
    [InlineData("ConnectionStrings:ServiceBus")]
    [InlineData("AzureServiceBus:ConnectionString")]
    [InlineData("ServiceBus:ConnectionString")]
    public void ResolvesServiceBusConnectionFromHelmInjectedKeys(string key)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { [key] = "Endpoint=sb://example/" })
            .Build();

        Assert.Equal("Endpoint=sb://example/", ServiceBusInfrastructureErrorPublisher.ResolveConnectionString(configuration));
    }

    [Fact]
    public void InfrastructureErrorEnvelopeMatchesRoutingContract()
    {
        var error = new InfrastructureError(
            "SUPERNODE_SNAPSHOT_MISSING", "missing", "HIGH", "corr-1",
            new Dictionary<string, string> { ["component"] = "supernode-command-center" });

        var envelope = JsonNode.Parse(ServiceBusInfrastructureErrorPublisher.Serialize(error, DateTimeOffset.UnixEpoch))!;

        Assert.Equal("corr-1", (string?)envelope["correlationId"]);
        Assert.Equal("HIGH", (string?)envelope["severity"]);
        Assert.Equal("korenet-infrastructure-errors", (string?)envelope["topic"]);
        Assert.Equal("Sentinel.OmniView.Console", (string?)envelope["source"]);
        Assert.Equal("SUPERNODE_SNAPSHOT_MISSING", (string?)envelope["error"]!["code"]);
        Assert.Equal("infrastructure", (string?)envelope["error"]!["category"]);
        Assert.Equal("supernode-command-center", (string?)envelope["context"]!["component"]);
        Assert.NotNull(envelope["timestamp"]);
    }

    [Fact]
    public void GeneratedSnapshotFromRegistryLoadsWhenPresent()
    {
        var generated = Path.Combine(AppContext.BaseDirectory, SuperNodeCommandCenterService.DefaultRelativePath);
        if (!File.Exists(generated))
        {
            return;
        }

        var result = new SuperNodeCommandCenterService(generated, NullLogger<SuperNodeCommandCenterService>.Instance).Load();

        Assert.True(result.Available, result.Error);
        Assert.All(result.Snapshot!.Nodes, n => Assert.NotEqual("CERTIFIED", n.Certification));
        Assert.All(result.Snapshot.Approvals, a => Assert.NotEqual("APPROVED", a.State));
        var topology = result.Snapshot.OmegaTopology;
        Assert.NotNull(topology);
        Assert.Equal(OmegaTopology.ExpectedSchema, topology!.Schema);
        Assert.Equal(3, topology.SuperPlanes.Count(p => p.Id is "SUPER01" or "SUPER02" or "SUPER03"));
        Assert.False(topology.SettlementConnectors.Rails.Quant.Enabled);
        Assert.Equal("NONE", topology.SettlementConnectors.Rails.Quant.ExecutionAuthority);
        Assert.True(topology.Kutg.CanonicalIdentity.AliasCount >= 21);
        Assert.True(topology.Kutg.Finality.InternalEvidenceNeverFinal);
    }
}
