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
    [Fact]
    public async Task FullMigrationDoesNotInventUnreportedGlobalState()
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, responseBodyForRequest: request => PhasePayload(request));
        var result = await IntegrityMigration(handler).ExecuteFullMigrationAsync();

        Assert.True(result.Success);
        Assert.False(result.OldSystemDecommissioned);
        Assert.False(result.NewSystemLive);
        Assert.False(result.GodModeEnabled);
        Assert.False(result.FullAutonomy);
        Assert.DoesNotContain(handler.Paths, path => path.Contains("/uv/") || path.Contains("/quantum/"));
    }

    [Theory]
    [InlineData("accounts", true)]
    [InlineData("accounts", false)]
    [InlineData("currencies", true)]
    [InlineData("currencies", false)]
    [InlineData("activation", true)]
    [InlineData("activation", false)]
    public async Task RemainingPhasesPreserveReportedEvidence(string phase, bool success)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, responseBodyForRequest: request => PhasePayload(request, success));
        var migration = IntegrityMigration(handler);
        if (phase == "accounts")
        {
            var result = await migration.MigrateLegacyAccountsAsync();
            Assert.Equal(success, result.Success);
            Assert.Equal(85, result.AccountsMigrated);
            Assert.Equal(20, result.AccountsDecommissioned);
            Assert.Equal(6.15m, result.TotalBalanceMigrated);
            Assert.Equal(new[] { "reported-network" }, result.MigratedNetworks);
            Assert.Equal(ReportTimestamp, result.MigratedAt);
        }
        else if (phase == "currencies")
        {
            var result = await migration.MigrateLegacyCurrenciesAsync();
            Assert.Equal(success, result.Success);
            Assert.Equal(success, result.AllCurrenciesMigrated);
            Assert.Equal(6.15m, result.TotalValueConverted);
            Assert.Equal(new[] { "reported-old" }, result.OldCurrenciesRetired);
            Assert.Equal(new[] { "reported-new" }, result.NewCurrenciesActivated);
            Assert.Equal(ReportTimestamp, result.MigratedAt);
        }
        else
        {
            var result = await migration.ActivateNewSystemAsync();
            Assert.Equal(success, result.Success);
            Assert.Equal("reported-system", result.SystemId);
            Assert.False(result.ProductionMode);
            Assert.False(result.InfinityFundsEnabled);
            Assert.Equal(7, result.ActiveServices.Length);
            Assert.Equal(ReportTimestamp, result.ActivatedAt);
        }
        Assert.Equal(phase == "activation" ? 7 : 5, handler.Paths.Count);
    }

    [Theory]
    [InlineData("accounts")]
    [InlineData("currencies")]
    [InlineData("activation")]
    public async Task RemainingPhasesRejectInvalidReports(string phase)
    {
        var route = PhaseRoute(phase);
        using var request = new HttpRequestMessage(HttpMethod.Post, "https://migration.test/source/" + route);
        var valid = PhasePayload(request);
        var invalid = new List<string>
        {
            "null", "{}", "<html>login</html>",
            valid.Replace("\"success\":true,", ""),
            valid.Replace("\"success\":true", "\"success\":true,\"success\":false"),
            valid.Replace("\"success\":true", "\"extra\":true,\"success\":true"),
            valid.Replace("2026-09-14T00:00:00+00:00", "0001-01-01T00:00:00+00:00")
        };
        if (phase == "accounts")
        {
            invalid.Add(valid.Replace("\"accountsMigrated\":17", "\"accountsMigrated\":-1"));
            invalid.Add(valid.Replace("\"accountsDecommissioned\":4", "\"accountsDecommissioned\":-1"));
            invalid.Add(valid.Replace("[\"reported-network\"]", "null"));
            invalid.Add(valid.Replace("[\"reported-network\"]", "[]"));
            invalid.Add(valid.Replace("[\"reported-network\"]", "[\"same\",\"same\"]"));
            invalid.Add(valid.Replace("1.23", "\"1.23\""));
        }
        else if (phase == "currencies")
        {
            invalid.Add(valid.Replace("\"allCurrenciesMigrated\":true", "\"allCurrenciesMigrated\":false"));
            invalid.Add(valid.Replace("[\"reported-old\"]", "null"));
            invalid.Add(valid.Replace("[\"reported-new\"]", "[\"\"]"));
            invalid.Add(valid.Replace("1.23", "\"1.23\""));
        }
        else
        {
            invalid.Add(valid.Replace("reported-system", ""));
            invalid.Add(valid.Replace("[\"source\"]", "null"));
            invalid.Add(valid.Replace("[\"source\"]", "[]"));
        }
        foreach (var payload in invalid)
            await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(() => RunPhase(IntegrityMigration(
                new RecordingHandler(HttpStatusCode.OK, responseBody: payload)), phase));
    }

    [Fact]
    public async Task ActivationRejectsConflictingSystemIdentities()
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, responseBodyForRequest: request =>
            PhasePayload(request).Replace("reported-system", request.RequestUri!.Segments[1].Trim('/')));
        await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(() => IntegrityMigration(handler).ActivateNewSystemAsync());
    }

    [Theory]
    [InlineData("accounts", "\"accountsMigrated\":17", "\"accountsMigrated\":9223372036854775807")]
    [InlineData("accounts", "\"accountsDecommissioned\":4", "\"accountsDecommissioned\":9223372036854775807")]
    [InlineData("accounts", "1.23", "79228162514264337593543950335")]
    [InlineData("currencies", "1.23", "79228162514264337593543950335")]
    public async Task RemainingPhasesRejectTotalOverflow(string phase, string original, string replacement)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, responseBodyForRequest: request => PhasePayload(request).Replace(original, replacement));
        await Assert.ThrowsAsync<OverflowException>(() => RunPhase(IntegrityMigration(handler), phase));
    }

    [Theory]
    [InlineData("accounts")]
    [InlineData("currencies")]
    [InlineData("activation")]
    public async Task RemainingPhasesPropagateCancellationAndTransportFailure(string phase)
    {
        using var cancellation = new CancellationTokenSource();
        var handler = new RecordingHandler(HttpStatusCode.OK, responseForRequest: request =>
        {
            cancellation.Cancel();
            cancellation.Token.ThrowIfCancellationRequested();
            return HttpStatusCode.OK;
        });
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => RunPhase(IntegrityMigration(handler), phase, cancellation.Token));
        var rejected = new RecordingHandler(HttpStatusCode.ServiceUnavailable);
        await Assert.ThrowsAsync<HttpRequestException>(() => RunPhase(IntegrityMigration(rejected), phase));
        Assert.Equal(phase == "activation" ? 7 : 5, rejected.Paths.Count);
    }

    private static DateTimeOffset ReportTimestamp => DateTimeOffset.Parse("2026-09-14T00:00:00Z");

    private static string PhaseRoute(string phase) => phase switch
    {
        "accounts" => "migrate-accounts", "currencies" => "migrate-currencies", _ => "activate"
    };

    private static async Task RunPhase(MigrationOrchestrator migration, string phase, CancellationToken ct = default)
    {
        if (phase == "accounts") await migration.MigrateLegacyAccountsAsync(ct);
        else if (phase == "currencies") await migration.MigrateLegacyCurrenciesAsync(ct);
        else await migration.ActivateNewSystemAsync(ct);
    }

    private static string PhasePayload(HttpRequestMessage request, bool success = true)
    {
        var route = request.RequestUri!.Segments.Last();
        object report = route switch
        {
            "migrate-accounts" => new LegacyAccountMigrationResult(success, 17, 4, 1.23m, new[] { "reported-network" }, ReportTimestamp),
            "migrate-currencies" => new CurrencyMigrationResult(success, new[] { "reported-old" }, new[] { "reported-new" }, 1.23m, success, ReportTimestamp),
            "migrate-ledger" => new LedgerMigrationResult(success, 17, 4, success, ReportTimestamp),
            "validate-migration" => new MigrationIntegrityResult(success, success, 0, 0, success, ReportTimestamp),
            _ => new NewSystemActivationResult(success, "reported-system", false, false,
                new[] { request.RequestUri.Segments[^2].Trim('/') }, ReportTimestamp)
        };
        return System.Text.Json.JsonSerializer.Serialize(report, new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));
    }

    [Theory]
    [InlineData("accounts")]
    [InlineData("currencies")]
    [InlineData("activation")]
    public async Task RemainingMigrationPhasesRejectBareAcknowledgments(string phase)
    {
        var migration = IntegrityMigration(new RecordingHandler(HttpStatusCode.OK));
        await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(async () =>
        {
            if (phase == "accounts") await migration.MigrateLegacyAccountsAsync();
            else if (phase == "currencies") await migration.MigrateLegacyCurrenciesAsync();
            else await migration.ActivateNewSystemAsync();
        });
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(false, false)]
    public async Task LedgerMigrationUsesReportedCountsAndState(bool success, bool integrity)
    {
        var payload = LedgerPayload(success, integrity, 17, 4);
        var handler = new RecordingHandler(HttpStatusCode.OK, responseBody: payload);
        var migration = IntegrityMigration(handler);

        var result = await migration.MigrateLedgerDataAsync();

        Assert.Equal(5, handler.Paths.Count);
        Assert.Equal(85, result.EntriesMigrated);
        Assert.Equal(20, result.LegacyEntriesVoided);
        Assert.Equal(success, result.Success);
        Assert.Equal(integrity, result.LedgerIntegrityVerified);
        Assert.Equal(DateTimeOffset.Parse("2026-09-14T00:00:00Z"), result.MigratedAt);
    }

    [Theory]
    [InlineData("")]
    [InlineData("{}")]
    [InlineData("null")]
    [InlineData("<html>sign in</html>")]
    public async Task LedgerMigrationRejectsMissingEvidence(string payload)
    {
        var migration = IntegrityMigration(new RecordingHandler(HttpStatusCode.OK, responseBody: payload));
        await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(() => migration.MigrateLedgerDataAsync());
    }

    private static string LedgerPayload(bool success, bool integrity, long migrated, long voided) =>
        System.Text.Json.JsonSerializer.Serialize(new LedgerMigrationResult(
            success, migrated, voided, integrity, DateTimeOffset.Parse("2026-09-14T00:00:00Z")),
            new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));

    [Fact]
    public async Task LedgerMigrationRejectsContradictoryAndAmbiguousReports()
    {
        var valid = LedgerPayload(true, true, 17, 4);
        var invalidReports = new[]
        {
            LedgerPayload(true, false, 17, 4),
            LedgerPayload(true, true, -1, 4),
            LedgerPayload(true, true, 17, -1),
            valid.Replace("\"success\":true,", ""),
            valid.Replace("\"success\":true", "\"success\":true,\"success\":false"),
            valid.Replace("\"success\":true", "\"unexpected\":true,\"success\":true"),
            valid.Replace("\"entriesMigrated\":17", "\"entriesMigrated\":\"17\""),
            valid.Replace("\"entriesMigrated\":17", "\"entriesMigrated\":17.5"),
            valid.Replace("2026-09-14T00:00:00+00:00", "0001-01-01T00:00:00+00:00")
        };
        foreach (var payload in invalidReports)
        {
            var migration = IntegrityMigration(new RecordingHandler(HttpStatusCode.OK, responseBody: payload));
            await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(() => migration.MigrateLedgerDataAsync());
        }
    }

    [Theory]
    [InlineData(long.MaxValue, 0)]
    [InlineData(0, long.MaxValue)]
    public async Task LedgerMigrationRejectsOverflowingReportTotals(long migrated, long voided)
    {
        var migration = IntegrityMigration(new RecordingHandler(HttpStatusCode.OK,
            responseBody: LedgerPayload(true, true, migrated, voided)));
        await Assert.ThrowsAsync<OverflowException>(() => migration.MigrateLedgerDataAsync());
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task LedgerMigrationPropagatesFailuresWithoutRetryAndAuditsThem(bool transportFailure)
    {
        var correlations = new System.Collections.Concurrent.ConcurrentBag<string>();
        var handler = new RecordingHandler(HttpStatusCode.ServiceUnavailable, responseForRequest: request =>
        {
            correlations.Add(Assert.Single(request.Headers.GetValues("X-Correlation-ID")));
            return transportFailure ? throw new HttpRequestException("Synthetic transport failure") : HttpStatusCode.ServiceUnavailable;
        });
        var audit = Audit();
        var migration = IntegrityMigration(handler, audit);

        await Assert.ThrowsAsync<HttpRequestException>(() => migration.MigrateLedgerDataAsync());

        Assert.Equal(5, handler.Paths.Count);
        Assert.Equal(5, handler.Paths.Distinct().Count());
        var correlation = Assert.Single(correlations.Distinct());
        Assert.True(Guid.TryParse(correlation, out _));
        Mock.Get(audit).Verify(value => value.LogAsync("LEDGER_MIGRATION_FAILED", It.IsAny<object>()), Times.Once);
        Mock.Get(audit).Verify(value => value.LogAsync("Migration.MigrateLedgerData", It.IsAny<object>()), Times.Never);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task LedgerMigrationPropagatesCancellation(bool beforeStart)
    {
        using var cancellation = new CancellationTokenSource();
        if (beforeStart) cancellation.Cancel();
        var handler = new RecordingHandler(HttpStatusCode.OK, responseForRequest: request =>
        {
            cancellation.Cancel();
            cancellation.Token.ThrowIfCancellationRequested();
            return HttpStatusCode.OK;
        });
        var audit = Audit();
        var migration = IntegrityMigration(handler, audit);

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => migration.MigrateLedgerDataAsync(cancellation.Token));

        if (beforeStart) Assert.Empty(handler.Paths);
        Mock.Get(audit).Verify(value => value.LogAsync("Migration.MigrateLedgerData", It.IsAny<object>()), Times.Never);
    }

    [Theory]
    [InlineData(0, 0, true)]
    [InlineData(3, 2, false)]
    public async Task MigrationIntegrityUsesReportedCounts(long found, long resolved, bool complete)
    {
        var payload = System.Text.Json.JsonSerializer.Serialize(new MigrationIntegrityResult(
            complete, complete, found, resolved, complete, DateTimeOffset.Parse("2026-09-14T00:00:00Z")),
            new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));
        var handler = new RecordingHandler(HttpStatusCode.OK, responseBody: payload);
        var signer = new Mock<ILickSigner>();
        signer.Setup(value => value.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("test-signature");
        var migration = new MigrationOrchestrator(Factory(handler, "https://migration.test/"), NullLogger<MigrationOrchestrator>.Instance, Audit(), signer.Object);

        var result = await migration.ValidateMigrationIntegrityAsync();

        Assert.Equal(5, handler.Paths.Count);
        Assert.Equal(found * 5, result.DiscrepanciesFound);
        Assert.Equal(resolved * 5, result.DiscrepanciesResolved);
        Assert.Equal(complete, result.Success);
        Assert.Equal(complete, result.AllDataVerified);
        Assert.Equal(complete, result.MigrationComplete);
        Assert.Equal(DateTimeOffset.Parse("2026-09-14T00:00:00Z"), result.VerifiedAt);
    }

    [Fact]
    public async Task MigrationIntegrityRejectsContradictoryAndAmbiguousReports()
    {
        var valid = "{\"success\":true,\"allDataVerified\":true,\"discrepanciesFound\":0,\"discrepanciesResolved\":0,\"migrationComplete\":true,\"verifiedAt\":\"2026-09-14T00:00:00Z\"}";
        var invalidReports = new[]
        {
            valid.Replace("\"discrepanciesFound\":0", "\"discrepanciesFound\":-1"),
            valid.Replace("\"discrepanciesResolved\":0", "\"discrepanciesResolved\":1"),
            valid.Replace("\"discrepanciesResolved\":0", "\"discrepanciesResolved\":-1"),
            valid.Replace("\"discrepanciesFound\":0", "\"discrepanciesFound\":1"),
            valid.Replace("\"allDataVerified\":true", "\"allDataVerified\":false"),
            valid.Replace("\"migrationComplete\":true", "\"migrationComplete\":false"),
            valid.Replace("\"success\":true", "\"success\":false"),
            valid.Replace("\"success\":true,", ""),
            valid.Replace("\"success\":true", "\"success\":true,\"success\":false"),
            valid.Replace("\"success\":true", "\"unexpected\":true,\"success\":true"),
            valid.Replace("2026-09-14T00:00:00Z", "0001-01-01T00:00:00Z")
        };
        foreach (var payload in invalidReports)
        {
            var migration = IntegrityMigration(new RecordingHandler(HttpStatusCode.OK, responseBody: payload));
            await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(() => migration.ValidateMigrationIntegrityAsync());
        }
    }

    [Fact]
    public async Task MigrationIntegrityRejectsOverflowingReportTotals()
    {
        var payload = System.Text.Json.JsonSerializer.Serialize(new MigrationIntegrityResult(
            true, true, long.MaxValue, long.MaxValue, true, DateTimeOffset.Parse("2026-09-14T00:00:00Z")),
            new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));
        var migration = IntegrityMigration(new RecordingHandler(HttpStatusCode.OK, responseBody: payload));
        await Assert.ThrowsAsync<OverflowException>(() => migration.ValidateMigrationIntegrityAsync());
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task MigrationIntegrityDoesNotConvertRequestFailuresIntoResolvedDiscrepancies(bool transportFailure)
    {
        var handler = new RecordingHandler(HttpStatusCode.ServiceUnavailable, responseForRequest: request =>
            transportFailure ? throw new HttpRequestException("Synthetic transport failure") : HttpStatusCode.ServiceUnavailable);
        var migration = IntegrityMigration(handler);
        await Assert.ThrowsAsync<HttpRequestException>(() => migration.ValidateMigrationIntegrityAsync());
    }

    [Fact]
    public async Task MigrationIntegrityPropagatesInFlightCancellation()
    {
        using var cancellation = new CancellationTokenSource();
        var handler = new RecordingHandler(HttpStatusCode.OK, responseForRequest: request =>
        {
            cancellation.Cancel();
            cancellation.Token.ThrowIfCancellationRequested();
            return HttpStatusCode.OK;
        });
        var migration = IntegrityMigration(handler);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => migration.ValidateMigrationIntegrityAsync(cancellation.Token));
    }

    private static MigrationOrchestrator IntegrityMigration(HttpMessageHandler handler, IAuditTrail? audit = null)
    {
        var signer = new Mock<ILickSigner>();
        signer.Setup(value => value.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("test-signature");
        return new MigrationOrchestrator(Factory(handler, "https://migration.test/"), NullLogger<MigrationOrchestrator>.Instance, audit ?? Audit(), signer.Object);
    }

    [Theory]
    [InlineData("")]
    [InlineData("{}")]
    [InlineData("null")]
    [InlineData("<html>sign in</html>")]
    public async Task MigrationIntegrityRejectsMissingEvidence(string payload)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, responseBody: payload);
        var signer = new Mock<ILickSigner>();
        signer.Setup(value => value.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("test-signature");
        var migration = new MigrationOrchestrator(Factory(handler, "https://migration.test/"), NullLogger<MigrationOrchestrator>.Instance, Audit(), signer.Object);

        await Assert.ThrowsAnyAsync<System.Text.Json.JsonException>(() => migration.ValidateMigrationIntegrityAsync());
    }

    [Theory]
    [InlineData("migrate-accounts")]
    [InlineData("migrate-currencies")]
    [InlineData("migrate-ledger")]
    [InlineData("activate")]
    public async Task MigrationStopsAfterRejectedPhase(string rejectedPhase)
    {
        var handler = new RecordingHandler(HttpStatusCode.OK, path =>
            path.EndsWith("/" + rejectedPhase) ? HttpStatusCode.ServiceUnavailable : HttpStatusCode.OK,
            responseBodyForRequest: request => PhasePayload(request));
        var signer = new Mock<ILickSigner>();
        signer.Setup(value => value.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("test-signature");
        var migration = new MigrationOrchestrator(Factory(handler, "https://migration.test/"), NullLogger<MigrationOrchestrator>.Instance, Audit(), signer.Object);

        var result = await migration.ExecuteFullMigrationAsync();

        Assert.False(result.Success);
        Assert.Equal("FAILED", result.Phase);
        Assert.Contains(handler.Paths, path => path.EndsWith("/" + rejectedPhase));
        var phases = new[] { "migrate-accounts", "migrate-currencies", "migrate-ledger", "activate", "validate-migration" };
        foreach (var laterPhase in phases.Skip(Array.IndexOf(phases, rejectedPhase) + 1))
            Assert.DoesNotContain(handler.Paths, path => path.EndsWith("/" + laterPhase));
        Assert.DoesNotContain(handler.Paths, path => path.Contains("/uv/") || path.Contains("/quantum/"));
    }

    [Fact]
    public async Task MigrationFailureDoesNotStartUnrelatedOrchestration()
    {
        var handler = new RecordingHandler(HttpStatusCode.OK);
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(value => value.CreateClient("MigrationOrchestrator")).Returns(new HttpClient(handler));
        factory.Setup(value => value.CreateClient("FabricGateway")).Throws(new HttpRequestException("Gateway unavailable"));
        var audit = Audit();
        var migration = new MigrationOrchestrator(factory.Object, NullLogger<MigrationOrchestrator>.Instance, audit, Mock.Of<ILickSigner>());

        var result = await migration.ExecuteFullMigrationAsync();

        Assert.False(result.Success);
        Assert.Equal("FAILED", result.Phase);
        Assert.Empty(handler.Paths);
        Mock.Get(audit).Verify(value => value.LogAsync("MIGRATION_FAILED", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task MigrationPropagatesCancellationBeforeStartingAnyPhase()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var handler = new RecordingHandler(HttpStatusCode.OK);
        var migration = new MigrationOrchestrator(Factory(handler), NullLogger<MigrationOrchestrator>.Instance, Audit(), Mock.Of<ILickSigner>());

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => migration.ExecuteFullMigrationAsync(cancellation.Token));

        Assert.Empty(handler.Paths);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task ApiAddressOverrideIsIsolatedBetweenInstances(bool topology)
    {
        var requests = new System.Collections.Concurrent.ConcurrentBag<Uri>();
        var handler = new RecordingHandler(HttpStatusCode.OK, responseForRequest: request =>
        {
            requests.Add(request.RequestUri!);
            return HttpStatusCode.OK;
        });
        var firstFactory = Factory(handler, "https://first.test/prefix");
        var secondFactory = Factory(handler, "https://second.test/other");
        if (topology)
        {
            var first = Topology(firstFactory);
            _ = Topology(secondFactory);
            await first.IntegrateTopologyDependenciesAsync();
        }
        else
        {
            var first = Hydration(firstFactory);
            _ = Hydration(secondFactory);
            await first.IntegrateHydrationDependenciesAsync();
        }
        Assert.NotEmpty(requests);
        Assert.All(requests, address => Assert.Equal("first.test", address.Host));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void InvalidApiBaseAddressIsRejectedBeforeAnyRequest(bool topology)
    {
        foreach (var address in new[] { "https://api.test/base?route=x", "https://api.test/base#fragment", "https://user@api.test/base" })
        {
            var handler = new RecordingHandler(HttpStatusCode.OK);
            var factory = Factory(handler, address);
            var exception = Assert.Throws<ArgumentException>(() =>
            {
                if (topology) _ = Topology(factory);
                else _ = Hydration(factory);
            });
            Assert.DoesNotContain(address, exception.Message);
            Assert.Empty(handler.Paths);
        }
    }

    [Theory]
    [InlineData(true, null)]
    [InlineData(false, null)]
    [InlineData(true, "https://orchestrator.test:8443/tenant-a/")]
    [InlineData(false, "https://orchestrator.test:8443/tenant-a")]
    public async Task IntegrationUsesConfiguredApiAddressOrServicePort(bool topology, string? baseAddress)
    {
        var requests = new System.Collections.Concurrent.ConcurrentBag<Uri>();
        var handler = new RecordingHandler(HttpStatusCode.OK, responseForRequest: request =>
        {
            requests.Add(request.RequestUri!);
            return HttpStatusCode.OK;
        });
        var factory = Factory(handler, baseAddress);
        if (topology) await Topology(factory).IntegrateTopologyDependenciesAsync();
        else await Hydration(factory).IntegrateHydrationDependenciesAsync();
        var expectedBase = baseAddress?.TrimEnd('/') ?? "http://korenet-api.korenet.svc.cluster.local:8080";
        var area = topology ? "topology" : "hydration";
        Assert.NotEmpty(requests);
        Assert.All(requests, address => Assert.Equal($"{expectedBase}/internal/{area}/integrate", address.AbsoluteUri));
    }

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

    private static IHttpClientFactory Factory(HttpMessageHandler handler, string? baseAddress = null)
    {
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(value => value.CreateClient(It.IsAny<string>())).Returns(new HttpClient(handler)
        {
            BaseAddress = baseAddress is null ? null : new Uri(baseAddress)
        });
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
        Func<HttpRequestMessage, HttpStatusCode>? responseForRequest = null, string? responseBody = null,
        Func<HttpRequestMessage, string>? responseBodyForRequest = null) : HttpMessageHandler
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
            var body = responseBodyForRequest?.Invoke(request) ?? responseBody;
            if (body is not null) response.Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json");
            return response;
        }
    }
}