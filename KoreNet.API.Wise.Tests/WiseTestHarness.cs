using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using KoreNet.API.Services;
using KoreNet.API.Services.Wise;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreNet.API.Wise.Tests;

/// <summary>Sandbox harness: locally generated RSA keys stand in for Wise's signing key.</summary>
public sealed class WiseTestHarness : IDisposable
{
    public const string ProfileId = "222";
    public const string KnownWiseTransferId = "111";
    public const string KoreNetTransferId = "TRF-KORENET-0001";

    public RSA SigningKey { get; } = RSA.Create(2048);
    public InMemoryReceiptStore Store { get; } = new();
    public RecordingBus Bus { get; } = new();
    public RecordingAudit Audit { get; } = new();
    public RecordingLoggerProvider Logs { get; } = new();
    public FakeResolver Resolver { get; } = new();
    public Dictionary<string, string?> Settings { get; } = new() { ["WiseBusiness:ProfileId"] = ProfileId };

    public WiseTestHarness()
    {
        Resolver.Map[KnownWiseTransferId] = KoreNetTransferId;
        Settings["Wise:WebhookPublicKeyPem"] = SigningKey.ExportSubjectPublicKeyInfoPem();
    }

    public IConfiguration Configuration => new ConfigurationBuilder().AddInMemoryCollection(Settings).Build();

    public WiseWebhookIngress Ingress() => new(
        new WiseWebhookSignatureVerifier(Configuration), Store, Audit,
        new Logger<WiseWebhookIngress>(Logs.Factory));

    public WiseWebhookService Service() => new(
        Configuration, new Logger<WiseWebhookService>(Logs.Factory), Audit, Bus, Store, Resolver);

    public WiseWebhookProcessingWorker Worker()
    {
        var services = new ServiceCollection();
        services.AddSingleton<IWiseWebhookReceiptStore>(Store);
        services.AddScoped<IWiseWebhookService>(_ => Service());
        return new WiseWebhookProcessingWorker(
            services.BuildServiceProvider().GetRequiredService<IServiceScopeFactory>(),
            NullLogger<WiseWebhookProcessingWorker>.Instance, Configuration);
    }

    public string Sign(byte[] body, RSA? key = null) =>
        Convert.ToBase64String((key ?? SigningKey).SignData(body, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1));

    public async Task<WiseIngressResult> DeliverAsync(byte[] body, string? signature = null, string? deliveryId = null, bool test = false) =>
        await Ingress().ReceiveAsync(body, signature ?? Sign(body), deliveryId ?? Guid.NewGuid().ToString(), test);

    public static byte[] TransferStateChange(
        string state, string transferId = KnownWiseTransferId, string profileId = ProfileId,
        string occurredAt = "2026-11-17T10:00:00Z", string sentAt = "2026-11-17T10:00:01Z") =>
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            data = new
            {
                resource = new { type = "transfer", id = long.Parse(transferId), profile_id = long.Parse(profileId), account_id = 333 },
                current_state = state,
                previous_state = "processing",
                occurred_at = occurredAt,
            },
            subscription_id = "f2264fe5-a0f2-4ea2-8a0c-9a2a6b5d1a11",
            event_type = "transfers#state-change",
            schema_version = "2.0.0",
            sent_at = sentAt,
        }));

    public static byte[] BalanceCredit(decimal amount, string currency = "GBP", string profileId = ProfileId) =>
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            data = new
            {
                resource = new { type = "balance-account", id = 444, profile_id = long.Parse(profileId) },
                transaction_type = "credit",
                amount,
                currency,
                occurred_at = "2026-11-17T09:00:00Z",
            },
            subscription_id = "0b8a7e3c-6f73-4c1e-9b0e-2f1d8c9a7b22",
            event_type = "balances#credit",
            schema_version = "2.0.0",
            sent_at = "2026-11-17T09:00:01Z",
        }));

    public static string Status(WiseIngressResult r) =>
        (string)r.Body.GetType().GetProperty("status")!.GetValue(r.Body)!;

    public static bool Duplicate(WiseIngressResult r) =>
        (bool)r.Body.GetType().GetProperty("duplicate")!.GetValue(r.Body)!;

    public void Dispose() => SigningKey.Dispose();
}

public sealed class InMemoryReceiptStore : IWiseWebhookReceiptStore
{
    public ConcurrentDictionary<Guid, WiseWebhookReceipt> Rows { get; } = new();
    public bool FailWrites { get; set; }
    private readonly object _gate = new();

    public Task<WiseWebhookRecordResult> RecordAsync(WiseWebhookReceipt receipt, CancellationToken ct = default)
    {
        if (FailWrites) throw new InvalidOperationException("store unavailable");
        lock (_gate)
        {
            var existing = Rows.Values.FirstOrDefault(r => r.SignatureVerified && receipt.SignatureVerified && r.PayloadSha256 == receipt.PayloadSha256);
            if (existing is not null) return Task.FromResult(new WiseWebhookRecordResult(true, existing.Id, existing.Status));
            if (receipt.IngressReason is null && receipt.DeliveryId is not null
                && Rows.Values.Any(r => r.SignatureVerified && r.DeliveryId == receipt.DeliveryId))
                receipt.IngressReason = "DELIVERY_ID_CONFLICT";
            Rows[receipt.Id] = receipt;
            return Task.FromResult(new WiseWebhookRecordResult(false, receipt.Id, receipt.Status));
        }
    }

    public Task<IReadOnlyList<WiseWebhookReceipt>> ClaimPendingAsync(int max, TimeSpan staleClaim, CancellationToken ct = default)
    {
        lock (_gate)
        {
            var inFlight = Rows.Values.Where(r => r.Status == WiseWebhookReceiptStatus.Processing && r.ResourceId is not null)
                .Select(r => (r.ResourceType, r.ResourceId)).ToHashSet();
            var batch = Rows.Values.Where(r => r.SignatureVerified && r.Status == WiseWebhookReceiptStatus.Received)
                .Where(r => r.ResourceId is null || !inFlight.Contains((r.ResourceType, r.ResourceId)))
                .OrderBy(r => r.ReceivedAt)
                .GroupBy(r => r.ResourceId is null ? r.Id.ToString() : $"{r.ResourceType}|{r.ResourceId}")
                .Select(g => g.First())
                .Take(max).ToList();
            foreach (var r in batch) { r.Status = WiseWebhookReceiptStatus.Processing; r.Attempts++; }
            return Task.FromResult<IReadOnlyList<WiseWebhookReceipt>>(batch);
        }
    }

    public int CompleteFailuresRemaining { get; set; }

    public Task CompleteAsync(Guid id, string status, string? reason, string? correlationId, string? targetState, CancellationToken ct = default)
    {
        if (CompleteFailuresRemaining > 0) { CompleteFailuresRemaining--; throw new InvalidOperationException("store unavailable"); }
        var r = Rows[id];
        r.Status = status; r.StatusReason = reason; r.CorrelationId = correlationId; r.TargetState = targetState;
        return Task.CompletedTask;
    }

    public Task ReleaseAsync(Guid id, string reason, int maxAttempts, CancellationToken ct = default)
    {
        var r = Rows[id];
        r.Status = r.Attempts >= maxAttempts ? WiseWebhookReceiptStatus.Failed : WiseWebhookReceiptStatus.Received;
        r.StatusReason = reason;
        return Task.CompletedTask;
    }

    public Task<DateTimeOffset?> LatestAppliedOccurredAtAsync(string resourceType, string resourceId, CancellationToken ct = default) =>
        Task.FromResult(Rows.Values
            .Where(r => r.ResourceType == resourceType && r.ResourceId == resourceId && r.Status == WiseWebhookReceiptStatus.Applied)
            .Max(r => r.OccurredAt));

    public WiseWebhookReceipt Single() => Rows.Values.Single();
}

public sealed class RecordingBus : IMessageBus
{
    public List<(string Topic, object Message)> Published { get; } = new();
    public int FailuresRemaining { get; set; }
    public List<(string Topic, object Message)> Economic => Published.Where(p => p.Topic != WiseWebhookService.ExceptionTopic).ToList();
    public List<(string Topic, object Message)> Exceptions => Published.Where(p => p.Topic == WiseWebhookService.ExceptionTopic).ToList();

    public List<string?> MessageIds { get; } = new();

    public Task PublishAsync<T>(string topic, T message) => PublishAsync(topic, message, null!);

    public Task PublishAsync<T>(string topic, T message, string messageId)
    {
        if (FailuresRemaining > 0) { FailuresRemaining--; throw new InvalidOperationException("bus unavailable"); }
        Published.Add((topic, message!));
        MessageIds.Add(messageId);
        return Task.CompletedTask;
    }

    public Task<T?> RequestAsync<T>(string topic, object request) where T : class => Task.FromResult<T?>(null);
    public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => Task.CompletedTask;
    public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => Task.CompletedTask;
    public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => Task.CompletedTask;
    public Task PublishSecurityEventAsync(string eventType, object data) => Task.CompletedTask;
}

public sealed class RecordingAudit : IAuditTrail
{
    public List<(string Action, string Json)> Entries { get; } = new();

    public Task LogAsync(string action, object data)
    {
        Entries.Add((action, JsonSerializer.Serialize(data)));
        return Task.CompletedTask;
    }

    public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
    public Task LogSecurityEventAsync(string eventType, string userId, object details) => LogAsync(eventType, details);
    public Task LogVaultOperationAsync(string vaultId, string operation, object details) => LogAsync(operation, details);
    public Task LogComplianceEventAsync(string complianceType, object data) => LogAsync(complianceType, data);
}

public sealed class FakeResolver : IWiseTransferCorrelationResolver
{
    public Dictionary<string, string> Map { get; } = new();

    public Task<string?> ResolveAsync(string wiseTransferId, CancellationToken ct = default) =>
        Task.FromResult(Map.TryGetValue(wiseTransferId, out var id) ? id : null);
}

public sealed class RecordingLoggerProvider : ILoggerProvider
{
    public ConcurrentQueue<string> Lines { get; } = new();
    public ILoggerFactory Factory { get; }

    public RecordingLoggerProvider() => Factory = LoggerFactory.Create(b => b.AddProvider(this));

    public ILogger CreateLogger(string categoryName) => new Recorder(Lines);
    public void Dispose() { }

    private sealed class Recorder(ConcurrentQueue<string> lines) : ILogger
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter) =>
            lines.Enqueue(formatter(state, exception) + exception);
    }
}
