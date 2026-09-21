using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptConfigLoadedAudit(
    string EventType, string Status, string TriggerId, Guid TenantId,
    string CorrelationId, string? CausationId, string SourceEventId,
    DateTimeOffset TimestampUtc, string Source, string Severity,
    string? SchemaVersion, int? TriggerCount, string? TraceId, string? ContentSha256 = null);

public interface IKrptConfigLoadedAuditSink
{
    Task PublishAsync(KrptConfigLoadedAudit audit, CancellationToken ct);
}

public sealed record KrptConfigLoadedResult(KrptConfigLoadedSnapshot Snapshot, KrptDispatchResult Dispatch)
{
    public KrptTriggerRegistry Registry => Snapshot.Registry;
}

public sealed class KrptConfigLoadedControl
{
    public const int MaxBytes = 1024 * 1024;
    public const string Source = "KoreNet.API.canonical-catalog-loader";
    private readonly string _path;
    private readonly Guid _tenantId;
    private readonly Guid _correlationId;
    private readonly Guid _causationId;
    private readonly IKrptConfigLoadedAuditSink _sink;
    private readonly TimeProvider _clock;
    private readonly object _sync = new();
    private Task<KrptConfigLoadedResult>? _load;

    public KrptConfigLoadedControl(string path, Guid tenantId, Guid correlationId, Guid causationId,
        IKrptConfigLoadedAuditSink sink, TimeProvider? clock = null)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(path);
        ArgumentNullException.ThrowIfNull(sink);
        if (tenantId == Guid.Empty || correlationId == Guid.Empty || causationId == Guid.Empty)
            throw new ArgumentException("Trusted host tenant and causal identifiers are required.");
        _path = path;
        _tenantId = tenantId;
        _correlationId = correlationId;
        _causationId = causationId;
        _sink = sink;
        _clock = clock ?? TimeProvider.System;
    }

    public Task<KrptConfigLoadedResult> LoadAsync(CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        lock (_sync)
            return _load ??= LoadCoreAsync(ct);
    }

    private async Task<KrptConfigLoadedResult> LoadCoreAsync(CancellationToken ct)
    {
        var eventId = Guid.NewGuid().ToString("D");
        var traceId = Activity.Current?.TraceId.ToString();
        try
        {
            var snapshot = await KrptConfigLoadedSnapshot.ReadAsync(_path, _tenantId,
                _correlationId, _causationId, eventId, traceId, _clock, ct);
            var handler = new KrptConfigLoadedHandler(snapshot, _sink, _clock);
            var dispatcher = new KrptDispatcher(snapshot.Registry, [handler]);
            var dispatch = await dispatcher.DispatchAsync(snapshot.Envelope, ct: ct);
            if (!dispatch.Executed)
                await PublishFailureAsync("DISPATCH_REFUSED", eventId, traceId);
            return new(snapshot, dispatch);
        }
        catch (Exception)
        {
            await PublishFailureAsync(ct.IsCancellationRequested ? "LOAD_CANCELLED" : "LOAD_OR_AUDIT_FAILED",
                eventId, traceId);
            if (ct.IsCancellationRequested)
                throw new OperationCanceledException("Canonical configuration load cancelled.", ct);
            throw new InvalidOperationException("Canonical configuration load or observation failed.");
        }
    }

    private async Task PublishFailureAsync(string status, string eventId, string? traceId)
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        try
        {
            await _sink.PublishAsync(new("krpt.config.loaded.failed", status, KrptConfigLoadedHandler.Id,
                _tenantId, _correlationId.ToString("D"), _causationId.ToString("D"), eventId,
                _clock.GetUtcNow(), Source, "HIGH", null, null, traceId), deadline.Token)
                .WaitAsync(deadline.Token);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Canonical configuration failure audit unavailable.");
        }
    }
}

public sealed class KrptConfigLoadedSnapshot
{
    private KrptConfigLoadedSnapshot(KrptTriggerRegistry registry, KrptEnvelope envelope, string? traceId,
        string contentSha256)
    {
        Registry = registry;
        Envelope = envelope;
        TraceId = traceId;
        ContentSha256 = contentSha256;
    }

    public KrptTriggerRegistry Registry { get; }
    public KrptEnvelope Envelope { get; }
    public string? TraceId { get; }
    public string ContentSha256 { get; }

    internal static async Task<KrptConfigLoadedSnapshot> ReadAsync(string path, Guid tenantId,
        Guid correlationId, Guid causationId, string eventId, string? traceId,
        TimeProvider clock, CancellationToken ct)
    {
        await using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read,
            4096, FileOptions.Asynchronous | FileOptions.SequentialScan);
        if (stream.Length is <= 0 or > KrptConfigLoadedControl.MaxBytes)
            throw new InvalidOperationException("Canonical configuration size is invalid.");
        var bytes = new byte[KrptConfigLoadedControl.MaxBytes + 1];
        var length = 0;
        while (length < bytes.Length)
        {
            var read = await stream.ReadAsync(bytes.AsMemory(length), ct);
            if (read == 0) break;
            length += read;
        }
        if (length > KrptConfigLoadedControl.MaxBytes)
            throw new InvalidOperationException("Canonical configuration size is invalid.");
        var offset = length >= 3 && bytes[0] == 0xef && bytes[1] == 0xbb && bytes[2] == 0xbf ? 3 : 0;
        var registry = KrptTriggerRegistry.Load(new UTF8Encoding(false, true).GetString(bytes, offset, length - offset));
        ct.ThrowIfCancellationRequested();
        var spec = registry.Get(KrptConfigLoadedHandler.Id);
        if (registry.SchemaVersion != "1.0.0" || spec.Domain != "SYSTEM" || spec.Kind != KrptKind.Event ||
            spec.Mode != KrptExecutionMode.Observe || spec.Authorization != KrptAuthorization.Service ||
            spec.Risk != KrptRisk.Low || spec.Boundary != KrptBoundary.InternalTruth || spec.IsGated ||
            spec.RunbookId is not null || spec.ApprovalPolicyKey is not null || spec.RbacRoles.Count != 0 ||
            spec.AuditClassification != "OPERATIONAL" || spec.DataClassification != "INTERNAL")
            throw new InvalidOperationException("Canonical configuration Loaded contract is unsupported.");
        return new(registry, new KrptEnvelope
        {
            TriggerId = spec.Id, KrptId = eventId, Kind = spec.Kind, Domain = spec.Domain,
            Version = registry.SchemaVersion, CorrelationId = correlationId.ToString("D"),
            CausationId = causationId.ToString("D"), IdempotencyKey = $"{tenantId:D}:{eventId}",
            ExecutionMode = spec.Mode, Risk = spec.Risk, Authorization = spec.Authorization,
            Boundary = spec.Boundary, OrganizationId = tenantId.ToString("D"),
            ActorId = KrptConfigLoadedControl.Source, SourceSystem = KrptConfigLoadedControl.Source,
            SourceEventId = eventId, EntityType = "canonical-krpt-catalog", EntityId = "canonical-trigger-catalog",
            CurrentState = "LOADED", CreatedAt = clock.GetUtcNow(),
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
        }, traceId, Convert.ToHexString(SHA256.HashData(bytes.AsSpan(0, length))).ToLowerInvariant());
    }
}

public sealed class KrptConfigLoadedHandler(
    KrptConfigLoadedSnapshot snapshot, IKrptConfigLoadedAuditSink sink, TimeProvider? clock = null)
    : IKrptTriggerHandler
{
    public const string Id = "KRPT.CONFIG.LOADED";
    private readonly object _sync = new();
    private Task<KrptDispatchResult>? _observation;
    public string TriggerId => Id;

    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (!ReferenceEquals(envelope, snapshot.Envelope))
            return Task.FromResult(KrptDispatchResult.Refuse(Id, snapshot.Envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, "Only the in-process loader receipt can be observed."));
        lock (_sync)
            return _observation ??= ObserveAsync(ct);
    }

    private async Task<KrptDispatchResult> ObserveAsync(CancellationToken ct)
    {
        var envelope = snapshot.Envelope;
        var now = (clock ?? TimeProvider.System).GetUtcNow();
        if (now < envelope.CreatedAt || now - envelope.CreatedAt > TimeSpan.FromMinutes(5))
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, "Loader receipt is outside the observation window.");
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await sink.PublishAsync(new("krpt.config.loaded.completed", "CATALOG_LOADED", Id,
                Guid.Parse(envelope.OrganizationId!), envelope.CorrelationId, envelope.CausationId,
                envelope.SourceEventId!, envelope.CreatedAt, KrptConfigLoadedControl.Source, "INFO",
                "1.0.0", snapshot.Registry.Count, snapshot.TraceId, snapshot.ContentSha256), deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Configuration observation delivery");
        }
        catch (Exception)
        {
            if (ct.IsCancellationRequested)
                throw new OperationCanceledException("Configuration observation cancelled.", ct);
            throw new InvalidOperationException("Configuration observation delivery is unconfirmed; automatic replay is prohibited.");
        }
        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                status = "CATALOG_LOADED", scope = "host-canonical-krpt-catalog",
                schemaVersion = "1.0.0", triggerCount = snapshot.Registry.Count,
                contentSha256 = snapshot.ContentSha256,
                implementationVerified = false, externalAuthorityVerified = false,
            }),
        };
    }
}