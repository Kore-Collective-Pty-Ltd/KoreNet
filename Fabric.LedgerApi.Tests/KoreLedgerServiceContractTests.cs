using System.Net;
using System.Net.Http.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreLedger.Module.Services;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Fabric.LedgerApi.Tests;

public sealed class KoreLedgerServiceContractTests
{
    [Fact]
    public async Task Ledger_state_rejects_incomplete_success_response()
    {
        var service = CreateService(_ => JsonResponse(new
        {
            ledgerId = "ledger-a",
            status = "SHADOW",
        }));

        await Assert.ThrowsAsync<InvalidDataException>(() =>
            service.GetLedgerStateAsync("ledger-a"));
    }

    [Fact]
    public async Task Sync_propagates_shadow_metadata_and_requires_complete_response()
    {
        HttpRequestMessage? capturedRequest = null;
        var syncedAt = new DateTime(2026, 8, 5, 20, 30, 0, DateTimeKind.Utc);
        var service = CreateService(request =>
        {
            capturedRequest = request;
            return JsonResponse(new
            {
                entriesSynced = 3,
                syncHash = new string('a', 64),
                hasMore = false,
                targetSystem = "bank-ledger",
                syncedAt,
                executionMode = "SHADOW",
                replayed = false,
            });
        });
        var correlationId = Guid.NewGuid().ToString();

        var result = await service.SyncLedgerAsync(new SyncLedgerRequest(
            "bank-ledger",
            null,
            100,
            new Dictionary<string, string>
            {
                ["correlationId"] = correlationId,
                ["idempotencyKey"] = "sync-contract-test",
                ["executionMode"] = "SHADOW",
            }));

        Assert.True(result.Success);
        Assert.Equal(3, result.EntriesSynced);
        Assert.Equal(syncedAt, result.SyncedAt);
        Assert.NotNull(capturedRequest);
        Assert.Equal(HttpMethod.Post, capturedRequest.Method);
        Assert.Equal(correlationId, capturedRequest.Headers.GetValues("X-Correlation-ID").Single());
        Assert.Equal("sync-contract-test", capturedRequest.Headers.GetValues("X-Idempotency-Key").Single());
        Assert.Equal("SHADOW", capturedRequest.Headers.GetValues("X-KoreNet-Ledger-Mode").Single());
    }

    private static KoreLedgerService CreateService(
        Func<HttpRequestMessage, HttpResponseMessage> responseFactory) =>
        new(
            NullLogger<KoreLedgerService>.Instance,
            new NullAuditTrail(),
            new NullStructuredLogger(),
            new StubHttpClientFactory(responseFactory));

    private static HttpResponseMessage JsonResponse(object body) => new(HttpStatusCode.OK)
    {
        Content = JsonContent.Create(body),
    };

    private sealed class StubHttpClientFactory(
        Func<HttpRequestMessage, HttpResponseMessage> responseFactory) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) =>
            new(new StubHttpMessageHandler(responseFactory), disposeHandler: true);
    }

    private sealed class StubHttpMessageHandler(
        Func<HttpRequestMessage, HttpResponseMessage> responseFactory) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) =>
            Task.FromResult(responseFactory(request));
    }

    private sealed class NullAuditTrail : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }

    private sealed class NullStructuredLogger : IStructuredLogger
    {
        public Task LogAsync(string message, object? data = null, LogLevel logLevel = LogLevel.Information) => Task.CompletedTask;
        public Task LogInformationAsync(string message, object? data = null) => Task.CompletedTask;
        public Task LogWarningAsync(string message, object? data = null) => Task.CompletedTask;
        public Task LogErrorAsync(string message, Exception? exception = null, object? data = null) => Task.CompletedTask;
        public Task LogDebugAsync(string message, object? data = null) => Task.CompletedTask;
        public Task LogCriticalAsync(string message, Exception? exception = null, object? data = null) => Task.CompletedTask;
    }
}