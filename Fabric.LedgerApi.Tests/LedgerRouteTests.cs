using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Auth;
using Common.Fabric.Messaging;
using Fabric.Data.Data;
using Fabric.LedgerApi.Endpoints;
using Fabric.LedgerApi.Services;
using KoreNet.Common.Interfaces;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.TestHost;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace Fabric.LedgerApi.Tests;

public sealed class LedgerRouteTests
{
    [Fact]
    public async Task Entry_route_requires_authentication()
    {
        await using var app = await LedgerTestHost.StartAsync();
        using var response = await app.GetTestClient().PostAsJsonAsync(
            "/api/v1/ledger/entries",
            EntryPayload("100.00"));

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task Entry_route_rejects_non_shadow_mode()
    {
        await using var app = await LedgerTestHost.StartAsync();
        using var request = AuthorizedEntryRequest("idem-mode", EntryPayload("100.00"));
        request.Headers.Add("X-KoreNet-Ledger-Mode", "PRODUCTION");

        using var response = await app.GetTestClient().SendAsync(request);

        Assert.Equal(HttpStatusCode.Conflict, response.StatusCode);
    }

    [Fact]
    public async Task Entry_route_requires_correlation_and_idempotency_headers()
    {
        await using var app = await LedgerTestHost.StartAsync();
        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/v1/ledger/entries")
        {
            Content = JsonContent.Create(EntryPayload("100.00")),
        };
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", CreateToken());
        request.Headers.Add("X-KoreNet-Ledger-Mode", "SHADOW");

        using var response = await app.GetTestClient().SendAsync(request);

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task Exact_replay_is_idempotent_and_conflicting_replay_fails_closed()
    {
        await using var app = await LedgerTestHost.StartAsync();
        var client = app.GetTestClient();
        var createdAt = DateTime.UtcNow;

        using var first = await client.SendAsync(AuthorizedEntryRequest("idem-replay", EntryPayload("100.00", createdAt)));
        using var replay = await client.SendAsync(AuthorizedEntryRequest("idem-replay", EntryPayload("100.00", createdAt)));
        using var conflict = await client.SendAsync(AuthorizedEntryRequest("idem-replay", EntryPayload("101.00", createdAt)));

        Assert.Equal(HttpStatusCode.OK, first.StatusCode);
        Assert.Equal(HttpStatusCode.OK, replay.StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, conflict.StatusCode);

        using var replayJson = JsonDocument.Parse(await replay.Content.ReadAsStringAsync());
        Assert.True(replayJson.RootElement.GetProperty("replayed").GetBoolean());
        Assert.Equal("SHADOW", replayJson.RootElement.GetProperty("executionMode").GetString());

        using var scope = app.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        Assert.Equal(1, await db.FabricLedgerEntries.CountAsync(x => x.IdempotencyKey == "idem-replay"));
        var messageBus = app.Services.GetRequiredService<RecordingMessageBus>();
        Assert.Contains(
            messageBus.Published,
            item => item.Topic == "shadow-ledger-events"
                && item.Json.Contains("fabric.ledger.shadow.entry.recorded", StringComparison.Ordinal));
    }

    [Fact]
    public async Task Process_route_exists_and_records_shadow_operation()
    {
        await using var app = await LedgerTestHost.StartAsync();
        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/v1/ledger/process")
        {
            Content = JsonContent.Create(new
            {
                operation = "validate-bank-confirmation",
                parameters = new { uetr = "TEST-UETR", movementExecuted = false },
            }),
        };
        AddAuthorizedHeaders(request, "idem-process");

        using var response = await app.GetTestClient().SendAsync(request);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        Assert.Equal("SHADOW_RECORDED", json.RootElement.GetProperty("status").GetString());
        Assert.Equal("SHADOW", json.RootElement.GetProperty("executionMode").GetString());
        Assert.True(json.RootElement.GetProperty("timestampUtc").TryGetDateTime(out _));
    }

    [Fact]
    public async Task Sync_route_persists_deterministic_replay_evidence()
    {
        await using var app = await LedgerTestHost.StartAsync();
        var client = app.GetTestClient();
        var payload = new { targetSystem = "bank-ledger", lastSyncHash = (string?)null, batchSize = 100 };

        using var firstRequest = AuthorizedRequest(HttpMethod.Post, "/api/v1/ledger/sync", "idem-sync", payload);
        using var replayRequest = AuthorizedRequest(HttpMethod.Post, "/api/v1/ledger/sync", "idem-sync", payload);
        using var first = await client.SendAsync(firstRequest);
        using var replay = await client.SendAsync(replayRequest);

        Assert.Equal(HttpStatusCode.OK, first.StatusCode);
        Assert.Equal(HttpStatusCode.OK, replay.StatusCode);
        using var firstJson = JsonDocument.Parse(await first.Content.ReadAsStringAsync());
        using var replayJson = JsonDocument.Parse(await replay.Content.ReadAsStringAsync());
        Assert.False(firstJson.RootElement.GetProperty("replayed").GetBoolean());
        Assert.True(replayJson.RootElement.GetProperty("replayed").GetBoolean());
        Assert.Equal(
            firstJson.RootElement.GetProperty("syncHash").GetString(),
            replayJson.RootElement.GetProperty("syncHash").GetString());
        Assert.Equal(
            firstJson.RootElement.GetProperty("syncedAt").GetDateTime(),
            replayJson.RootElement.GetProperty("syncedAt").GetDateTime());
    }

    [Fact]
    public async Task Audit_route_persists_and_queries_shadow_evidence()
    {
        await using var app = await LedgerTestHost.StartAsync();
        var client = app.GetTestClient();
        var payload = new
        {
            auditId = "AUD-SHADOW-001",
            action = "BANK_CONFIRMATION_OBSERVED",
            actorId = "fabric-ledger-test",
            resourceType = "BankConfirmation",
            resourceId = "CONFIRMATION-001",
            oldValue = (string?)null,
            newValue = "observed",
            ipAddress = (string?)null,
            auditHash = new string('b', 64),
            context = new Dictionary<string, string> { ["movementExecuted"] = "false" },
        };
        using var createRequest = AuthorizedRequest(
            HttpMethod.Post, "/api/v1/audit/entries", "idem-audit", payload);

        using var created = await client.SendAsync(createRequest);
        using var queryRequest = AuthorizedRequest(
            HttpMethod.Get,
            "/api/v1/audit/entries?resourceType=BankConfirmation&resourceId=CONFIRMATION-001",
            "unused-read",
            null);
        using var queried = await client.SendAsync(queryRequest);

        Assert.Equal(HttpStatusCode.OK, created.StatusCode);
        Assert.Equal(HttpStatusCode.OK, queried.StatusCode);
        using var json = JsonDocument.Parse(await queried.Content.ReadAsStringAsync());
        Assert.Equal(1, json.RootElement.GetProperty("totalCount").GetInt32());
        var entry = json.RootElement.GetProperty("entries")[0];
        Assert.Equal("AUD-SHADOW-001", entry.GetProperty("auditId").GetString());
        Assert.Equal("SHADOW", entry.GetProperty("executionMode").GetString());
    }

    [Fact]
    public async Task Reconciliation_counts_matched_and_unmatched_shadow_entries()
    {
        await using var app = await LedgerTestHost.StartAsync();
        var client = app.GetTestClient();
        var createdAt = DateTime.UtcNow;
        using var sourceOne = AuthorizedEntryRequest(
            "idem-source-one",
            EntryPayload("100.00", createdAt, "SOURCE", "REF-MATCH", "LE-SOURCE-1"));
        using var sourceTwo = AuthorizedEntryRequest(
            "idem-source-two",
            EntryPayload("200.00", createdAt, "SOURCE", "REF-SOURCE-ONLY", "LE-SOURCE-2"));
        using var targetOne = AuthorizedEntryRequest(
            "idem-target-one",
            EntryPayload("100.00", createdAt, "TARGET", "REF-MATCH", "LE-TARGET-1"));
        Assert.Equal(HttpStatusCode.OK, (await client.SendAsync(sourceOne)).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await client.SendAsync(sourceTwo)).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await client.SendAsync(targetOne)).StatusCode);

        var payload = new
        {
            reconciliationId = "REC-SHADOW-001",
            sourceLedger = "SOURCE",
            targetLedger = "TARGET",
            startDate = createdAt.AddMinutes(-1),
            endDate = createdAt.AddMinutes(1),
        };
        using var reconcileRequest = AuthorizedRequest(
            HttpMethod.Post, "/api/v1/ledger/reconcile", "idem-reconcile", payload);
        using var response = await client.SendAsync(reconcileRequest);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        Assert.Equal(1, json.RootElement.GetProperty("matchedEntries").GetInt32());
        Assert.Equal(1, json.RootElement.GetProperty("unmatchedEntries").GetInt32());
        Assert.Equal("COMPLETED", json.RootElement.GetProperty("status").GetString());
        Assert.Equal("SHADOW", json.RootElement.GetProperty("executionMode").GetString());
        Assert.Single(json.RootElement.GetProperty("discrepancies").EnumerateArray());
    }

    [Fact]
    public async Task Blockchain_anchor_fails_closed_without_verified_provider()
    {
        await using var app = await LedgerTestHost.StartAsync();
        using var request = AuthorizedRequest(
            HttpMethod.Post,
            "/api/v1/blockchain/anchor",
            "idem-anchor",
            new { anchorId = "ANC-SHADOW-001", chain = "ethereum", dataHash = new string('c', 64) });

        using var response = await app.GetTestClient().SendAsync(request);

        Assert.Equal(HttpStatusCode.FailedDependency, response.StatusCode);
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        Assert.Equal(
            "BLOCKCHAIN_ANCHOR_ADAPTER_NOT_CONFIGURED",
            json.RootElement.GetProperty("error").GetString());
    }

    [Fact]
    public async Task Board_route_reports_only_persisted_shadow_state()
    {
        await using var app = await LedgerTestHost.StartAsync();
        var client = app.GetTestClient();
        using var entryRequest = AuthorizedEntryRequest("idem-board", EntryPayload("100.00"));
        using var created = await client.SendAsync(entryRequest);
        Assert.Equal(HttpStatusCode.OK, created.StatusCode);

        using var boardRequest = AuthorizedRequest(
            HttpMethod.Get, "/api/v1/ledger/board", "unused-board-read", null);
        using var response = await client.SendAsync(boardRequest);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        var root = json.RootElement;
        Assert.Equal("READY", root.GetProperty("status").GetString());
        Assert.Equal("SHADOW", root.GetProperty("executionMode").GetString());
        Assert.Equal(1, root.GetProperty("entryCount").GetInt32());
        Assert.Equal(1, root.GetProperty("accountCount").GetInt32());
        Assert.Equal(0, root.GetProperty("verifiedExternalAnchorCount").GetInt32());
        Assert.Equal("NOT_CONFIGURED", root.GetProperty("blockchainAnchoringStatus").GetString());
        Assert.False(root.GetProperty("movementExecuted").GetBoolean());
    }

    [Fact]
    public async Task Topology_route_registers_complete_approved_topology_without_enabling_execution()
    {
        await using var app = await LedgerTestHost.StartAsync();
        using (var scope = app.Services.CreateScope())
        {
            await FabricInstitutionTopologyCatalog.InitializeAsync(
                scope.ServiceProvider.GetRequiredService<FabricDbContext>());
        }
        using var request = AuthorizedRequest(
            HttpMethod.Get, "/api/v1/ledger/topology/institutions", "unused-topology-read", null);

        using var response = await app.GetTestClient().SendAsync(request);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        var root = json.RootElement;
        var expectedInstitutionKeys = new HashSet<string>(StringComparer.Ordinal)
        {
            "ABSA",
            "BIDVEST",
            "FNB",
            "CAPITEC",
            "INVESTEC",
            "NEDBANK",
            "ABN_AMRO",
            "RABOBANK",
            "JPMORGAN",
            "BANK_OF_AMERICA",
            "US_BANK",
            "US_BANCORP",
            "CITIBANK_NY",
            "TRUIST",
            "WISE",
            "REVOLUT",
            "AFRICAN_BANK",
            "ANZ",
            "BANK_OF_CHINA",
            "BARCLAYS",
            "BDO",
            "BNY_MELLON",
            "BOJ",
            "CAPITEC_BUSINESS",
            "COMMONWEALTH_BANK",
            "DEUTSCHE_BANK",
            "DISCOVERY_BANK",
            "EMIRATES_NBD",
            "EML_MUTUAL_BANK",
            "GRINDROD_BANK",
            "HSBC_HK",
            "HSBC_UK",
            "ING",
            "ITHALA",
            "LLOYDS",
            "MERCANTILE_BANK",
            "METROBANK",
            "MIZUHO",
            "MUFG",
            "RBC",
            "RMB",
            "SASFIN_BANK",
            "SMBC",
            "STANDARD_BANK",
            "STANLIB",
            "TD_BANK",
            "TYMEBANK",
            "UBANK",
            "UBS",
            "WELLS_FARGO",
            "WESTPAC",
            "ZURICH_KANTONALBANK",
        };
        var institutions = root.GetProperty("institutions").EnumerateArray().ToList();

        Assert.Equal(expectedInstitutionKeys.Count, institutions.Count);
        Assert.Equal(
            expectedInstitutionKeys,
            institutions.Select(item => item.GetProperty("institutionKey").GetString()!).ToHashSet(StringComparer.Ordinal));
        Assert.Equal("SHADOW_READY", root.GetProperty("fabricLedgerStatus").GetString());
        Assert.Equal("EXTERNAL_VALIDATION_REQUIRED", root.GetProperty("trustedTopologyStatus").GetString());
        Assert.Equal(52, root.GetProperty("externalValidationRequiredCount").GetInt32());
        Assert.Equal(3, root.GetProperty("identityConflictCount").GetInt32());
        Assert.False(root.GetProperty("movementExecuted").GetBoolean());
        Assert.All(institutions, institution =>
        {
            Assert.Equal("REGISTERED", institution.GetProperty("topologyRegistrationStatus").GetString());
            Assert.Equal("SHADOW_READY", institution.GetProperty("fabricLedgerStatus").GetString());
            Assert.Equal("UNVERIFIED", institution.GetProperty("externalTrustStatus").GetString());
            Assert.Equal("SHADOW", institution.GetProperty("executionMode").GetString());
            Assert.False(institution.GetProperty("transactionExecutionEnabled").GetBoolean());
        });
        Assert.Equal(
            new HashSet<string>(["BIDVEST", "US_BANK", "WISE"], StringComparer.Ordinal),
            institutions
                .Where(item => item.GetProperty("identityStatus").GetString() == "SOURCE_CONFLICT")
                .Select(item => item.GetProperty("institutionKey").GetString()!)
                .ToHashSet(StringComparer.Ordinal));
        Assert.Equal(
            "FIRNZAJJ",
            institutions.Single(item => item.GetProperty("institutionKey").GetString() == "FNB")
                .GetProperty("bic").GetString());
        Assert.Equal(
            "FIRNZAJJ",
            institutions.Single(item => item.GetProperty("institutionKey").GetString() == "RMB")
                .GetProperty("bic").GetString());
    }

    [Fact]
    public async Task Topology_route_requires_authentication()
    {
        await using var app = await LedgerTestHost.StartAsync();

        using var response = await app.GetTestClient().GetAsync(
            "/api/v1/ledger/topology/institutions");

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    [Fact]
    public async Task Topology_route_fails_closed_when_a_required_registration_is_missing()
    {
        await using var app = await LedgerTestHost.StartAsync();
        using (var scope = app.Services.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            db.FabricInstitutionTopologies.Remove(
                await db.FabricInstitutionTopologies.SingleAsync(item => item.InstitutionKey == "REVOLUT"));
            await db.SaveChangesAsync();
        }
        using var request = AuthorizedRequest(
            HttpMethod.Get, "/api/v1/ledger/topology/institutions", "unused-topology-degraded", null);

        using var response = await app.GetTestClient().SendAsync(request);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        Assert.Equal("NOT_READY", json.RootElement.GetProperty("fabricLedgerStatus").GetString());
        Assert.Equal(51, json.RootElement.GetProperty("institutionCount").GetInt32());
        Assert.False(json.RootElement.GetProperty("movementExecuted").GetBoolean());
    }

    private static HttpRequestMessage AuthorizedEntryRequest(string idempotencyKey, object payload)
    {
        return AuthorizedRequest(HttpMethod.Post, "/api/v1/ledger/entries", idempotencyKey, payload);
    }

    private static HttpRequestMessage AuthorizedRequest(
        HttpMethod method,
        string path,
        string idempotencyKey,
        object? payload)
    {
        var request = new HttpRequestMessage(method, path);
        if (payload is not null) request.Content = JsonContent.Create(payload);
        AddAuthorizedHeaders(request, idempotencyKey);
        return request;
    }

    private static void AddAuthorizedHeaders(HttpRequestMessage request, string idempotencyKey)
    {
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", CreateToken());
        request.Headers.Add("X-KoreNet-Ledger-Mode", "SHADOW");
        request.Headers.Add("X-Correlation-ID", Guid.NewGuid().ToString());
        request.Headers.Add("X-Idempotency-Key", idempotencyKey);
    }

    private static object EntryPayload(
        string amount,
        DateTime? createdAt = null,
        string accountId = "TEST-ACCOUNT",
        string reference = "TEST-REFERENCE",
        string entryId = "LE-SHADOW-001") => new
    {
        entryId,
        entryType = "BANK_CONFIRMATION_SHADOW",
        accountId,
        amount = decimal.Parse(amount, System.Globalization.CultureInfo.InvariantCulture),
        currency = "ZAR",
        debitAccount = "TEST-DEBIT",
        creditAccount = "TEST-CREDIT",
        reference,
        description = "Non-value shadow ledger route test",
        ledgerHash = new string('a', 64),
        createdAt = createdAt ?? DateTime.UtcNow,
        metadata = new Dictionary<string, string> { ["movementExecuted"] = "false" },
    };

    private static string CreateToken() =>
        M365LoginFlow.MintSessionJwt(
            LedgerTestHost.CreateConfiguration(),
            "fabric-ledger-test",
            "fabric-ledger-test@korenet.cloud",
            "superadmin");
}

internal static class LedgerTestHost
{
    public static IConfiguration CreateConfiguration() =>
        new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["JwtValidation:Issuer"] = "korenet.cloud",
                ["JwtValidation:Audience"] = "api.korenet.cloud",
                ["JwtValidation:SecretKey"] = "fabric-ledger-route-test-key-0123456789abcdef",
            })
            .Build();

    public static async Task<WebApplication> StartAsync()
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions
        {
            EnvironmentName = "Testing",
        });
        builder.WebHost.UseTestServer();
        builder.Configuration.AddConfiguration(CreateConfiguration());
        var databaseRoot = new InMemoryDatabaseRoot();
        builder.Services.AddDbContext<FabricDbContext>(options =>
            options.UseInMemoryDatabase("fabric-ledger-tests", databaseRoot));
        builder.Services.AddKoreNetJwtAuthentication(builder.Configuration);
        builder.Services.AddAuthorization(options =>
        {
            options.AddPolicy("LedgerShadowAccess", policy =>
            {
                policy.RequireAuthenticatedUser();
                policy.RequireAssertion(context =>
                    context.User.HasClaim("ledger_scope", "shadow.write")
                    || context.User.Claims
                        .Where(claim => claim.Type is "role" or "roles" || claim.Type == ClaimTypes.Role)
                        .SelectMany(claim => claim.Value.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
                        .Any(role => role.Equals("superadmin", StringComparison.OrdinalIgnoreCase)));
            });
        });
        builder.Services.AddSingleton<RecordingMessageBus>();
        builder.Services.AddSingleton<IMessageBus>(provider => provider.GetRequiredService<RecordingMessageBus>());
        builder.Services.AddSingleton<IErrorEventBus, RecordingErrorEventBus>();
        builder.Services.AddScoped<FabricLedgerStore>();

        var app = builder.Build();
        app.UseAuthentication();
        app.UseAuthorization();
        app.MapFabricLedgerEndpoints();
        using (var scope = app.Services.CreateScope())
        {
            await FabricInstitutionTopologyCatalog.InitializeAsync(
                scope.ServiceProvider.GetRequiredService<FabricDbContext>());
        }
        await app.StartAsync();
        return app;
    }
}

public sealed class RecordingMessageBus : IMessageBus
{
    public List<(string Topic, string Json)> Published { get; } = [];

    public Task PublishAsync<T>(string topic, T message)
    {
        Published.Add((topic, JsonSerializer.Serialize(message)));
        return Task.CompletedTask;
    }

    public Task<T?> RequestAsync<T>(string topic, object request) where T : class => Task.FromResult<T?>(null);
    public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => Task.CompletedTask;
    public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => SubscribeAsync(topic, handler);
    public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => Task.CompletedTask;
    public Task PublishSecurityEventAsync(string eventType, object data) => Task.CompletedTask;
}

public sealed class RecordingErrorEventBus : IErrorEventBus
{
    public Task PublishErrorAsync(ErrorEvent errorEvent, CancellationToken cancellationToken = default) => Task.CompletedTask;

    public Task PublishErrorAsync(
        Exception exception,
        string serviceName,
        string operation,
        CancellationToken cancellationToken = default) => Task.CompletedTask;

    public Task PublishCriticalErrorAsync(ErrorEvent errorEvent, CancellationToken cancellationToken = default) => Task.CompletedTask;
}
