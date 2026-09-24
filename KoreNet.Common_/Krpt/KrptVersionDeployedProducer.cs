using System.Diagnostics;
using System.Diagnostics.Metrics;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptVersionDeployedStoredRun(
    string TenantId, string CorrelationId, string RunbookId, string Phase,
    string? ResultJson, string? ResultSha256, DateTimeOffset RecordedAt, string EvidenceReference);

public interface IKrptVersionDeployedReceiptSource
{
    Task<KrptVersionDeployedStoredRun?> ReadAsync(string tenantId, string correlationId, CancellationToken ct);
}

public sealed record KrptVersionDeployedProduction(
    string Status, KrptEnvelope? Envelope, KrptVersionDeployedObservation? Deployment);

public sealed class KrptVersionDeployedProducer
{
    public const string Id = "KRPT.VERSION.DEPLOYED";
    public const string MeterName = "KoreNet.Krpt.VersionDeployed";
    public const int MaximumResultBytes = 4 * 1024 * 1024;
    private static readonly Meter Meter = new(MeterName, "1.0.0");
    private static readonly Counter<long> Count = Meter.CreateCounter<long>("krpt.version.deployed.observations");
    private static readonly Histogram<double> Duration = Meter.CreateHistogram<double>("krpt.version.deployed.duration", "s");
    private readonly KrptTriggerRegistry _registry;
    private readonly IKrptVersionDeployedReceiptSource _source;
    private readonly ILogger<KrptVersionDeployedProducer> _logger;
    private readonly string _tenantId;
    private readonly string _serviceSubject;
    private readonly TimeSpan _maximumAge;
    private readonly TimeSpan _timeout;
    private readonly TimeProvider _clock;

    public KrptVersionDeployedProducer(KrptTriggerRegistry registry, IKrptVersionDeployedReceiptSource source,
        ILogger<KrptVersionDeployedProducer> logger, string tenantId, string serviceSubject,
        TimeSpan maximumAge, TimeSpan timeout, TimeProvider? clock = null)
    {
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(source);
        ArgumentNullException.ThrowIfNull(logger);
        if (!Guid.TryParseExact(tenantId, "D", out var tenant) || tenant == Guid.Empty || !Token(serviceSubject))
            throw new ArgumentException("An explicit trusted tenant and service subject are required.");
        if (maximumAge <= TimeSpan.Zero || maximumAge > TimeSpan.FromDays(1))
            throw new ArgumentOutOfRangeException(nameof(maximumAge));
        if (timeout <= TimeSpan.Zero || timeout > TimeSpan.FromMinutes(1))
            throw new ArgumentOutOfRangeException(nameof(timeout));
        _registry = registry;
        _source = source;
        _logger = logger;
        _tenantId = tenantId;
        _serviceSubject = serviceSubject;
        _maximumAge = maximumAge;
        _timeout = timeout;
        _clock = clock ?? TimeProvider.System;
    }

    public async Task<KrptVersionDeployedProduction> ProduceAsync(
        ClaimsPrincipal authenticatedService, string executionCorrelationId, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(authenticatedService);
        ct.ThrowIfCancellationRequested();
        if (!Guid.TryParseExact(executionCorrelationId, "D", out var correlation) || correlation == Guid.Empty)
            throw new ArgumentException("An executor correlation UUID is required.", nameof(executionCorrelationId));
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(_timeout);
        var started = Stopwatch.GetTimestamp();
        var status = "SOURCE_FAILURE";
        try
        {
            var identities = authenticatedService.Identities.ToArray();
            if (identities.Length != 1 || !identities[0].IsAuthenticated ||
                !OneClaim(identities[0], "tid", _tenantId) || !OneClaim(identities[0], "sub", _serviceSubject))
            {
                status = "NOT_AUTHORIZED";
                return new(status, null, null);
            }
            var spec = _registry.Get(Id);
            if (_registry.SchemaVersion != "1.0.0" || spec.Domain != "SYSTEM" || spec.Kind != KrptKind.Event ||
                spec.Mode != KrptExecutionMode.Observe || spec.Risk != KrptRisk.Low ||
                spec.Authorization != KrptAuthorization.Service || spec.Boundary != KrptBoundary.InternalTruth ||
                spec.IsGated || spec.RunbookId is not null || spec.ApprovalPolicyKey is not null ||
                spec.RbacRoles.Count != 0 || spec.AuditClassification != "OPERATIONAL" || spec.DataClassification != "INTERNAL")
            {
                status = "CATALOG_CONTRACT_CHANGED";
                return new(status, null, null);
            }
            var run = await _source.ReadAsync(_tenantId, executionCorrelationId, deadline.Token).WaitAsync(deadline.Token);
            var production = Evaluate(run, executionCorrelationId, spec);
            deadline.Token.ThrowIfCancellationRequested();
            status = production.Status;
            return production;
        }
        catch (OperationCanceledException)
        {
            status = ct.IsCancellationRequested ? "CANCELLED" : "TIMED_OUT";
            throw;
        }
        finally
        {
            Count.Add(1, new KeyValuePair<string, object?>("status", status));
            Duration.Record(Stopwatch.GetElapsedTime(started).TotalSeconds);
            _logger.LogInformation("{KrptVersionDeployedObservation}", JsonSerializer.Serialize(new
            {
                eventType = "krpt.version.deployed.evidence", correlationId = executionCorrelationId,
                causationId = executionCorrelationId, timestampUtc = _clock.GetUtcNow(),
                source = "runbook-executor", severity = status == "DEPLOYMENT_RECEIPT_OBSERVED" ? "INFO" : "HIGH", status,
            }));
        }
    }

    private KrptVersionDeployedProduction Evaluate(KrptVersionDeployedStoredRun? run,
        string correlationId, KrptTriggerSpec spec)
    {
        KrptVersionDeployedProduction Reject(string reason) => new(reason, null, null);
        if (run is null) return Reject("RECEIPT_UNAVAILABLE");
        if (run.TenantId != _tenantId || run.CorrelationId != correlationId ||
            run.RunbookId != KrptVersionDeployedReceiptAdapter.RunbookId || !Token(run.EvidenceReference))
            return Reject("RECEIPT_BINDING_MISMATCH");
        if (run.Phase != "COMPLETED") return Reject("DEPLOYMENT_NOT_ESTABLISHED");
        var now = _clock.GetUtcNow();
        if (run.RecordedAt > now || now - run.RecordedAt > _maximumAge) return Reject("STALE_RECEIPT");
        if (run.ResultJson is null || Encoding.UTF8.GetByteCount(run.ResultJson) > MaximumResultBytes ||
            run.ResultSha256 is not { Length: 64 } ||
            Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(run.ResultJson))).ToLowerInvariant() != run.ResultSha256)
            return Reject("RECEIPT_INTEGRITY_FAILURE");
        try
        {
            using var document = JsonDocument.Parse(run.ResultJson, new JsonDocumentOptions { MaxDepth = 32 });
            if (!UniqueProperties(document.RootElement)) return Reject("INVALID_RECEIPT");
            var result = document.RootElement.GetProperty("result");
            if (result.GetProperty("status").GetString() != "COMPLETED" ||
                result.GetProperty("runbookId").GetString() != run.RunbookId ||
                result.GetProperty("correlationId").GetString() != correlationId)
                return Reject("RECEIPT_BINDING_MISMATCH");
            var executedAt = result.GetProperty("executedAt").GetDateTimeOffset();
            if (executedAt > run.RecordedAt || now - executedAt > _maximumAge) return Reject("STALE_RECEIPT");
            var script = result.GetProperty("script");
            var receipt = new KrptVersionDeployedReceipt(script.GetProperty("status").GetString()!,
                script.GetProperty("exitCode").ValueKind == JsonValueKind.Null ? null : script.GetProperty("exitCode").GetInt32(),
                script.GetProperty("stdoutTail").GetString()!, script.GetProperty("stderrTail").GetString()!);
            var observation = KrptVersionDeployedReceiptAdapter.Observe(receipt, correlationId);
            if (observation is null) return Reject("DEPLOYMENT_NOT_ESTABLISHED");
            var eventId = $"{Id}:{_tenantId}:{correlationId}";
            var envelope = new KrptEnvelope
            {
                TriggerId = Id, KrptId = eventId, Kind = spec.Kind, Domain = spec.Domain,
                Version = _registry.SchemaVersion, CorrelationId = correlationId, CausationId = correlationId,
                IdempotencyKey = eventId, ExecutionMode = spec.Mode, Risk = spec.Risk,
                Authorization = spec.Authorization, Boundary = spec.Boundary, ActorId = _serviceSubject,
                OrganizationId = _tenantId, SourceSystem = "runbook-executor", SourceEventId = correlationId,
                EntityId = $"{observation.Namespace}/{observation.Deployment}/{observation.Container}",
                EntityType = "kubernetes-deployment-container", CurrentState = "DEPLOYMENT_RECEIPT_OBSERVED",
                EvidenceReferences = Array.AsReadOnly(new[] { run.EvidenceReference, "sha256:" + run.ResultSha256 }),
                AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
                CreatedAt = executedAt,
            };
            return new("DEPLOYMENT_RECEIPT_OBSERVED", envelope, observation);
        }
        catch (Exception exception) when (exception is JsonException or InvalidOperationException or KeyNotFoundException or FormatException)
        {
            return Reject("INVALID_RECEIPT");
        }
    }

    private static bool UniqueProperties(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
                if (!names.Add(property.Name) || !UniqueProperties(property.Value)) return false;
        }
        else if (element.ValueKind == JsonValueKind.Array)
            foreach (var item in element.EnumerateArray())
                if (!UniqueProperties(item)) return false;
        return true;
    }

    private static bool OneClaim(ClaimsIdentity identity, string type, string value) =>
        identity.FindAll(type).Select(claim => claim.Value).SequenceEqual(new[] { value }, StringComparer.Ordinal);

    private static bool Token(string? value) => !string.IsNullOrWhiteSpace(value) &&
        value.Length <= 512 && !value.Any(char.IsControl);
}