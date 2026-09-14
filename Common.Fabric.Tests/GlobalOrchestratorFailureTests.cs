using System.Net;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests;

public class GlobalOrchestratorFailureTests
{
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task RejectedIntegrationIsNotReportedAsWired(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.ServiceUnavailable);
        var factory = Factory(handler);
        if (topology)
        {
            var result = await Topology(factory).IntegrateTopologyDependenciesAsync();
            Assert.False(result.Success);
            Assert.Equal(0, result.DependenciesWired);
        }
        else
        {
            var result = await Hydration(factory).IntegrateHydrationDependenciesAsync();
            Assert.False(result.Success);
            Assert.Equal(0, result.DependenciesWired);
        }
        Assert.Single(handler.Paths.Where(path => path.EndsWith("/integrate")));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task RejectedStageStopsSequence(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.BadRequest);
        var factory = Factory(handler);
        if (topology)
        {
            var result = await Topology(factory).OrchestrateTopologyAsync();
            Assert.False(result.Success);
            Assert.Equal(0, result.StagesCompleted);
        }
        else
        {
            var result = await Hydration(factory).OrchestrateHydrationAsync();
            Assert.False(result.Success);
            Assert.Equal(0, result.StagesCompleted);
        }
        Assert.Single(handler.Paths.Where(path => path.EndsWith("/orchestrate/stage")));
    }

    [Fact]
    public async Task FailedHydrationSyncDoesNotReportAllSynced()
    {
        var result = await Hydration(Factory(new RecordingHandler(HttpStatusCode.ServiceUnavailable)))
            .SyncHydrationStateAsync();
        Assert.False(result.AllSynced);
        Assert.Equal(0, result.LedgersSynced);
        Assert.Equal(0, result.AccountsSynced);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task IntegrationPropagatesCallerCancellation(bool topology)
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var handler = new RecordingHandler(HttpStatusCode.OK);
        var factory = Factory(handler);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(async () =>
        {
            if (topology) await Topology(factory).IntegrateTopologyDependenciesAsync(cancellation.Token);
            else await Hydration(factory).IntegrateHydrationDependenciesAsync(cancellation.Token);
        });
        Assert.Empty(handler.Paths);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task FailedStagePreservesCompletedCountAndDoesNotAdvance(bool topology)
    {
        var attempts = 0;
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.EndsWith("/orchestrate/stage") && Interlocked.Increment(ref attempts) == 3
                ? HttpStatusCode.Conflict : HttpStatusCode.OK);
        var factory = Factory(handler);
        if (topology)
        {
            var result = await Topology(factory).OrchestrateTopologyAsync();
            Assert.False(result.Success);
            Assert.Equal(2, result.StagesCompleted);
            Assert.Equal(9, result.TotalStages);
            Assert.Equal("MERGE:FAIL", result.StageResults.Last());
        }
        else
        {
            var result = await Hydration(factory).OrchestrateHydrationAsync();
            Assert.False(result.Success);
            Assert.Equal(2, result.StagesCompleted);
            Assert.Equal(9, result.TotalStages);
            Assert.Equal("HYDRATE_ACCOUNTS:FAIL", result.StageResults.Last());
        }
        Assert.Equal(3, attempts);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task FullWorkflowStopsAtIntegrationFailure(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.EndsWith("/integrate") ? HttpStatusCode.Forbidden : HttpStatusCode.OK);
        var factory = Factory(handler);
        await Assert.ThrowsAsync<InvalidOperationException>(async () =>
        {
            if (topology) await Topology(factory).ExecuteFullTopologyOrchestrationAsync();
            else await Hydration(factory).ExecuteFullHydrationOrchestrationAsync();
        });
        Assert.DoesNotContain(handler.Paths, path => path.EndsWith("/health") || path.EndsWith("/orchestrate/stage") || path.Contains("/uv/"));
    }

    [Fact]
    public async Task FullHydrationStopsAtSyncFailure()
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.EndsWith("/sync") ? HttpStatusCode.ServiceUnavailable : HttpStatusCode.OK);
        await Assert.ThrowsAsync<InvalidOperationException>(() => Hydration(Factory(handler)).ExecuteFullHydrationOrchestrationAsync());
        Assert.DoesNotContain(handler.Paths, path => path.EndsWith("/integrate") || path.EndsWith("/health") || path.EndsWith("/orchestrate/stage"));
    }

    [Fact]
    public async Task PartialHydrationSyncIsNotAllSynced()
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path => HttpStatusCode.OK,
            request => request.RequestUri!.Host.Contains("korenet-accounts.") ? HttpStatusCode.ServiceUnavailable : HttpStatusCode.OK);
        var result = await Hydration(Factory(handler)).SyncHydrationStateAsync();
        Assert.False(result.AllSynced);
        Assert.Equal(5, result.LedgersSynced);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task TransportFailureStopsStageSequence(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path => throw new HttpRequestException("Synthetic failure"));
        var factory = Factory(handler);
        await Assert.ThrowsAsync<HttpRequestException>(async () =>
        {
            if (topology) await Topology(factory).OrchestrateTopologyAsync();
            else await Hydration(factory).OrchestrateHydrationAsync();
        });
        Assert.Single(handler.Paths);
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(false, false)]
    public async Task MergeAndSyncPropagateCancellationDuringHttp(bool topology, bool merge)
    {
        using var cancellation = new CancellationTokenSource();
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
        {
            cancellation.Cancel();
            cancellation.Token.ThrowIfCancellationRequested();
            return HttpStatusCode.OK;
        });
        var factory = Factory(handler);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(async () =>
        {
            if (topology && merge) await Topology(factory).MergeTopologyStatesAsync(cancellation.Token);
            else if (topology) await Topology(factory).SyncTopologyAsync(cancellation.Token);
            else if (merge) await Hydration(factory).MergeHydrationSourcesAsync(cancellation.Token);
            else await Hydration(factory).SyncHydrationStateAsync(cancellation.Token);
        });
        Assert.DoesNotContain(handler.Paths, path => path.Contains("/events/"));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task RejectedMergeAuditStopsFullWorkflow(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.EndsWith("/events/publish") ? HttpStatusCode.ServiceUnavailable : HttpStatusCode.OK);
        var factory = Factory(handler);
        await Assert.ThrowsAsync<HttpRequestException>(async () =>
        {
            if (topology) await Topology(factory).ExecuteFullTopologyOrchestrationAsync();
            else await Hydration(factory).ExecuteFullHydrationOrchestrationAsync();
        });
        Assert.Contains(handler.Paths, path => path.EndsWith("/events/publish"));
        Assert.DoesNotContain(handler.Paths, path => path.EndsWith("/sync") || path.EndsWith("/integrate"));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task CancellationDuringMergeAuditPropagates(bool topology)
    {
        using var cancellation = new CancellationTokenSource();
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
        {
            if (path.EndsWith("/events/publish"))
            {
                cancellation.Cancel();
                cancellation.Token.ThrowIfCancellationRequested();
            }
            return HttpStatusCode.OK;
        });
        var factory = Factory(handler);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(async () =>
        {
            if (topology) await Topology(factory).ExecuteFullTopologyOrchestrationAsync(cancellation.Token);
            else await Hydration(factory).ExecuteFullHydrationOrchestrationAsync(cancellation.Token);
        });
        Assert.DoesNotContain(handler.Paths, path => path.EndsWith("/sync"));
    }

    [Fact]
    public async Task RejectedTeamsNotificationIsNotSilentlyIgnored()
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.EndsWith("/health") || path.EndsWith("/teams/notify")
                ? HttpStatusCode.ServiceUnavailable : HttpStatusCode.OK);
        await Assert.ThrowsAsync<HttpRequestException>(() =>
            Hydration(Factory(handler)).CheckPreGenesisReadinessAsync());
        Assert.Single(handler.Paths.Where(path => path.EndsWith("/teams/notify")));
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(false, false)]
    public async Task HealthChecksPropagateCancellation(bool topology, bool beforeRequest)
    {
        using var cancellation = new CancellationTokenSource();
        if (beforeRequest) cancellation.Cancel();
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
        {
            cancellation.Cancel();
            cancellation.Token.ThrowIfCancellationRequested();
            return HttpStatusCode.OK;
        });
        var factory = Factory(handler);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(async () =>
        {
            if (topology) await Topology(factory).CheckTopologyHealthAsync(cancellation.Token);
            else await Hydration(factory).CheckPreGenesisReadinessAsync(cancellation.Token);
        });
        if (beforeRequest) Assert.Empty(handler.Paths);
        Assert.DoesNotContain(handler.Paths, path => path.Contains("/teams/") || path.Contains("/events/"));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task HealthTransportFailureNeverReportsReady(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.EndsWith("/health") ? throw new HttpRequestException("Synthetic failure") : HttpStatusCode.OK);
        var factory = Factory(handler);
        if (topology)
        {
            var result = await Topology(factory).CheckTopologyHealthAsync();
            Assert.False(result.OverallHealthy);
            Assert.Equal(0, result.NodesHealthy);
        }
        else
        {
            var result = await Hydration(factory).CheckPreGenesisReadinessAsync();
            Assert.False(result.OverallReady);
            Assert.False(result.AccountsReady);
            Assert.False(result.LedgersReady);
            Assert.False(result.VaultsReady);
            Assert.False(result.CorridorsReady);
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task FullWorkflowNeverAnnouncesCompletionWhenResultIsIncomplete(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.Contains("/uv/") ? throw new HttpRequestException("Synthetic optional failure") : HttpStatusCode.OK);
        var factory = Factory(handler);
        var success = topology
            ? (await Topology(factory).ExecuteFullTopologyOrchestrationAsync()).Success
            : (await Hydration(factory).ExecuteFullHydrationOrchestrationAsync()).Success;
        Assert.False(success);
        var eventType = topology ? "TOPOLOGY_FULL_ORCHESTRATION_INCOMPLETE" : "HYDRATION_FULL_INCOMPLETE";
        var emitted = handler.Bodies.Select(body => System.Text.Json.JsonDocument.Parse(body)).ToArray();
        try
        {
            var outcome = Assert.Single(emitted.Where(document =>
                document.RootElement.TryGetProperty("eventType", out var value) && value.GetString() == eventType));
            var payload = outcome.RootElement.GetProperty("payload");
            Assert.False(payload.GetProperty("success").GetBoolean());
            Assert.Equal(payload.GetProperty("correlationId").GetString(), payload.GetProperty("orchId").GetString());
            Assert.DoesNotContain(handler.Bodies, body => body.Contains("TOPOLOGY_FULL_ORCHESTRATION_COMPLETE") || body.Contains("HYDRATION_FULL_COMPLETE"));
            if (!topology)
                Assert.Contains(handler.Bodies, body => body.Contains("INCOMPLETE - end-to-end verification outstanding"));
        }
        finally
        {
            foreach (var document in emitted) document.Dispose();
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task FullWorkflowPropagatesCancellationInOptionalWork(bool topology)
    {
        using var cancellation = new CancellationTokenSource();
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
        {
            if (path.Contains("/uv/"))
            {
                cancellation.Cancel();
                cancellation.Token.ThrowIfCancellationRequested();
            }
            return HttpStatusCode.OK;
        });
        var factory = Factory(handler);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(async () =>
        {
            if (topology) await Topology(factory).ExecuteFullTopologyOrchestrationAsync(cancellation.Token);
            else await Hydration(factory).ExecuteFullHydrationOrchestrationAsync(cancellation.Token);
        });
        Assert.DoesNotContain(handler.Bodies, body => body.Contains("TOPOLOGY_FULL_ORCHESTRATION_COMPLETE") || body.Contains("HYDRATION_FULL_COMPLETE"));
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(false, false)]
    public async Task MergeRetriesOnlyUnacknowledgedTargets(bool topology, bool transient)
    {
        var targetField = topology ? "region" : "target";
        var failingTarget = topology ? "ZA_PRIMARY" : "ACCOUNTS_NOSTRO";
        var attempts = new System.Collections.Concurrent.ConcurrentDictionary<string, int>();
        var handler = new RecordingHandler(HttpStatusCode.OK, responseForRequest: request =>
        {
            if (!request.RequestUri!.AbsolutePath.EndsWith("/merge")) return HttpStatusCode.OK;
            using var body = System.Text.Json.JsonDocument.Parse(request.Content!.ReadAsStringAsync().GetAwaiter().GetResult());
            var target = body.RootElement.GetProperty(targetField).GetString()!;
            var attempt = attempts.AddOrUpdate(target, 1, (_, previous) => previous + 1);
            return target == failingTarget && (!transient || attempt == 1)
                ? HttpStatusCode.ServiceUnavailable : HttpStatusCode.OK;
        });
        var factory = Factory(handler);
        if (topology)
        {
            var result = await Topology(factory).MergeTopologyStatesAsync();
            Assert.Equal(transient, result.Success);
            Assert.Equal(attempts.Count - (transient ? 0 : 1), result.NodesDiscovered);
            Assert.Equal(result.NodesDiscovered, result.EdgesResolved);
            Assert.Equal(transient ? 0 : 1, result.Conflicts);
        }
        else
        {
            var result = await Hydration(factory).MergeHydrationSourcesAsync();
            Assert.Equal(transient, result.Success);
            Assert.Equal(attempts.Count, result.SourcesProcessed);
            Assert.Equal(attempts.Count - (transient ? 0 : 1), result.EntitiesHydrated);
            Assert.Equal(transient ? 0 : 1, result.Failures);
        }
        Assert.True(attempts.Count > 1);
        Assert.Equal(transient ? 2 : 3, attempts[failingTarget]);
        Assert.All(attempts.Where(entry => entry.Key != failingTarget), entry => Assert.Equal(1, entry.Value));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task LookupRejectsUnavailableResponseBeforeCorrelation(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.ServiceUnavailable);
        var factory = Factory(handler);
        await Assert.ThrowsAsync<HttpRequestException>(async () =>
        {
            if (topology) await Topology(factory).SearchTopologyByUetrAsync("lookup-test");
            else await Hydration(factory).SearchHydrationByUetrAsync("lookup-test");
        });
        Assert.Single(handler.Paths);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task LookupRejectsEmptySuccessRatherThanFabricatingState(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK);
        var factory = Factory(handler);
        await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(async () =>
        {
            if (topology) await Topology(factory).SearchTopologyByUetrAsync("lookup-test");
            else await Hydration(factory).SearchHydrationByUetrAsync("lookup-test");
        });
        Assert.Single(handler.Paths);
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(false, false)]
    public async Task LookupPreservesValidatedResponseAndEscapesIdentifier(bool topology, bool found)
    {
        const string uetr = "lookup/?value=#test";
        var payload = LookupPayload(topology, found, uetr);
        var handler = new RecordingHandler(HttpStatusCode.OK, responseBody: payload);
        var factory = Factory(handler);
        if (topology)
        {
            var result = await Topology(factory).SearchTopologyByUetrAsync(uetr);
            Assert.Equal(found, result.Found);
            Assert.Equal(found ? "node-a/node-b" : "", result.NodePath);
            Assert.Equal(found ? "corridor-a" : "", result.CorridorId);
            Assert.Equal(uetr, result.Uetr);
            Assert.Equal(2026, result.Timestamp.Year);
        }
        else
        {
            var result = await Hydration(factory).SearchHydrationByUetrAsync(uetr);
            Assert.Equal(found, result.Found);
            Assert.Equal(found ? "PENDING_REVIEW" : "", result.HydrationState);
            Assert.Equal(uetr, result.Uetr);
            Assert.Equal(2026, result.Timestamp.Year);
        }
        Assert.Contains(handler.Paths, path => path.EndsWith(Uri.EscapeDataString(uetr)));
        Assert.Contains(handler.Paths, path => path.EndsWith("/correlate"));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task LookupRejectsMalformedOrContradictoryContracts(bool topology)
    {
        var valid = LookupPayload(topology, true, "lookup-test");
        var stateField = topology ? "nodePath" : "hydrationState";
        var malformed = new[]
        {
            "null", "{}", "[]", "<html>sign in</html>",
            valid.Replace("lookup-test", "another-record"),
            valid.Replace("\"found\":true,", ""),
            valid.Replace("\"found\":true", "\"found\":true,\"found\":false"),
            valid.Replace("\"found\":true", "\"found\":false"),
            valid.Replace("2026-09-14T00:00:00Z", "0001-01-01T00:00:00"),
            valid.Replace("\"" + stateField + "\":", "\"unknownField\":"),
        };
        foreach (var payload in malformed)
        {
            var handler = new RecordingHandler(HttpStatusCode.OK, responseBody: payload);
            var factory = Factory(handler);
            await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(async () =>
            {
                if (topology) await Topology(factory).SearchTopologyByUetrAsync("lookup-test");
                else await Hydration(factory).SearchHydrationByUetrAsync("lookup-test");
            });
            Assert.Single(handler.Paths);
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task LookupCorrelationRejectionPreventsSuccessEvent(bool topology)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.EndsWith("/correlate") ? HttpStatusCode.Forbidden : HttpStatusCode.OK,
            responseBody: LookupPayload(topology, true, "lookup-test"));
        var factory = Factory(handler);
        await Assert.ThrowsAsync<HttpRequestException>(async () =>
        {
            if (topology) await Topology(factory).SearchTopologyByUetrAsync("lookup-test");
            else await Hydration(factory).SearchHydrationByUetrAsync("lookup-test");
        });
        Assert.DoesNotContain(handler.Paths, path => path.EndsWith("/events/publish"));
    }

    private static string LookupPayload(bool topology, bool found, string uetr)
    {
        var fields = new Dictionary<string, object>
        {
            ["uetr"] = uetr, ["found"] = found, ["timestamp"] = "2026-09-14T00:00:00Z"
        };
        if (topology)
        {
            fields["nodePath"] = found ? "node-a/node-b" : "";
            fields["corridorId"] = found ? "corridor-a" : "";
        }
        else fields["hydrationState"] = found ? "PENDING_REVIEW" : "";
        return System.Text.Json.JsonSerializer.Serialize(fields);
    }

    private static IHttpClientFactory Factory(HttpMessageHandler handler)
    {
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(value => value.CreateClient(It.IsAny<string>())).Returns(new HttpClient(handler));
        return factory.Object;
    }

    private static IAuditTrail Audit()
    {
        var audit = new Mock<IAuditTrail>();
        audit.Setup(value => value.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        return audit.Object;
    }

    private static GlobalTopologyOrchestrator Topology(IHttpClientFactory factory) =>
        new(NullLogger<GlobalTopologyOrchestrator>.Instance, factory, Audit(), Mock.Of<ILickSigner>());

    private static GlobalHydrationOrchestrator Hydration(IHttpClientFactory factory) =>
        new(NullLogger<GlobalHydrationOrchestrator>.Instance, factory, Audit(), Mock.Of<ILickSigner>());

    private sealed class RecordingHandler(HttpStatusCode status, Func<string, HttpStatusCode>? responseForPath = null,
        Func<HttpRequestMessage, HttpStatusCode>? responseForRequest = null, string? responseBody = null) : HttpMessageHandler
    {
        public System.Collections.Concurrent.ConcurrentBag<string> Paths { get; } = new();
        public System.Collections.Concurrent.ConcurrentBag<string> Bodies { get; } = new();

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            cancellationToken.ThrowIfCancellationRequested();
            Paths.Add(request.RequestUri!.AbsolutePath);
            if (request.Content is not null) Bodies.Add(await request.Content.ReadAsStringAsync(cancellationToken));
            var fallbackStatus = request.RequestUri.AbsolutePath.EndsWith("/events/publish")
                || request.RequestUri.AbsolutePath.EndsWith("/teams/notify") ? HttpStatusCode.OK : status;
            var response = new HttpResponseMessage(responseForRequest?.Invoke(request) ?? responseForPath?.Invoke(request.RequestUri.AbsolutePath) ?? fallbackStatus);
            if (responseBody is not null) response.Content = new StringContent(responseBody, System.Text.Encoding.UTF8, "application/json");
            return response;
        }
    }
}