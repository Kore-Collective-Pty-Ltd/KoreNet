using System.Diagnostics;
using System.Diagnostics.Metrics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptConfigRollbackRequest(string EntityId, string ConfigType, int TargetVersion, string Reason);

public sealed record KrptConfigRollbackVersion(int Version, string ConfigData, DateTimeOffset CreatedAt);

public sealed record KrptConfigRollbackHistory(
    string OrganizationId, string EntityId, string ConfigType, string ActorId,
    string SourceSystem, string SourceEventId, string CorrelationId, string EvidenceReference, DateTimeOffset CapturedAt,
    KrptConfigRollbackVersion? Current, KrptConfigRollbackVersion? Target);

public interface IKrptConfigRollbackHistorySource
{
    Task<KrptConfigRollbackHistory?> ReadAuthorizedAsync(
        KrptEnvelope context, KrptConfigRollbackRequest request, CancellationToken ct);
}

public sealed record KrptConfigRollbackDeclaration(
    string TriggerId, string CorrelationId, string? CausationId, string Status,
    bool TargetValidated, bool RollbackExecuted, bool ApprovalSatisfied,
    int? CurrentVersion, int? TargetVersion, string? CurrentContentSha256,
    string? TargetContentSha256, string? ParametersSha256, bool? ContentWouldChange,
    string? EvidenceReference, KrptExecutionMode DeclaredMode, string? RunbookId)
{
    public int? AppendedVersion { get; init; }
}

public sealed record KrptConfigRollbackAudit(
    string EventType, string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    string TriggerId, string KrptId, string OrganizationId, string Status, string Severity);

public interface IKrptConfigRollbackAuditSink
{
    Task PublishAsync(KrptConfigRollbackAudit audit, CancellationToken ct);
}

public sealed class KrptConfigRollbackAdapter
{
    public const string Id = "KRPT.CONFIG.ROLLBACK";
    public const string MeterName = "KoreNet.Krpt.ConfigRollback";
    public const int MaximumConfigBytes = 1_048_576;
    private static readonly Meter Meter = new(MeterName, "1.0.0");
    private static readonly Counter<long> Evaluations = Meter.CreateCounter<long>("krpt.config.rollback.declarations");
    private static readonly Histogram<double> Duration = Meter.CreateHistogram<double>("krpt.config.rollback.duration", "s");
    private readonly KrptTriggerRegistry _registry;
    private readonly IKrptConfigRollbackHistorySource _source;
    private readonly IKrptConfigRollbackAuditSink _audit;
    private readonly ILogger<KrptConfigRollbackAdapter> _logger;
    private readonly TimeProvider _clock;
    private readonly TimeSpan _maximumEvidenceAge;
    private readonly TimeSpan _timeout;

    public KrptConfigRollbackAdapter(KrptTriggerRegistry registry, IKrptConfigRollbackHistorySource source,
        IKrptConfigRollbackAuditSink audit, ILogger<KrptConfigRollbackAdapter> logger,
        TimeSpan maximumEvidenceAge, TimeSpan timeout, TimeProvider? clock = null)
    {
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(source);
        ArgumentNullException.ThrowIfNull(audit);
        ArgumentNullException.ThrowIfNull(logger);
        if (maximumEvidenceAge <= TimeSpan.Zero || maximumEvidenceAge > TimeSpan.FromDays(1))
            throw new ArgumentOutOfRangeException(nameof(maximumEvidenceAge));
        if (timeout <= TimeSpan.Zero || timeout > TimeSpan.FromMinutes(5))
            throw new ArgumentOutOfRangeException(nameof(timeout));
        _registry = registry;
        _source = source;
        _audit = audit;
        _logger = logger;
        _clock = clock ?? TimeProvider.System;
        _maximumEvidenceAge = maximumEvidenceAge;
        _timeout = timeout;
    }

    public async Task<KrptConfigRollbackDeclaration> DeclareAsync(
        KrptEnvelope envelope, KrptConfigRollbackRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ArgumentNullException.ThrowIfNull(request);
        ct.ThrowIfCancellationRequested();
        if (!Token(envelope.CorrelationId) || !Token(envelope.KrptId) || !Token(envelope.OrganizationId))
            throw new ArgumentException("Bounded host correlation, message and tenant context is required.", nameof(envelope));
        envelope = envelope with { EvidenceReferences = envelope.EvidenceReferences?.ToArray() ?? [] };
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(_timeout);
        var started = Stopwatch.GetTimestamp();
        var status = "EVALUATION_FAILED";
        try
        {
            var spec = _registry.Get(Id);
            var rejection = ValidateContext(envelope, request, spec);
            KrptConfigRollbackHistory? history = null;
            if (rejection is null)
            {
                history = await _source.ReadAuthorizedAsync(envelope, request, deadline.Token).WaitAsync(deadline.Token);
                rejection = ValidateHistory(envelope, request, history);
            }
            var declaration = new KrptConfigRollbackDeclaration(Id, envelope.CorrelationId, envelope.CausationId,
                rejection ?? "TARGET_VALIDATED_EXECUTION_NOT_AUTHORIZED", rejection is null, false, false,
                null, null, null, null, null, null, null, spec.Mode, spec.RunbookId);
            if (rejection is null)
            {
                var currentHash = Hash(history!.Current!.ConfigData);
                var targetHash = Hash(history.Target!.ConfigData);
                declaration = declaration with
                {
                    CurrentVersion = history.Current.Version, TargetVersion = history.Target.Version,
                    AppendedVersion = checked(history.Current.Version + 1),
                    CurrentContentSha256 = currentHash, TargetContentSha256 = targetHash,
                    ParametersSha256 = Hash(JsonSerializer.Serialize(new
                    {
                        envelope.OrganizationId, request.EntityId, request.ConfigType, request.TargetVersion,
                        request.Reason, envelope.ActorId, envelope.CorrelationId, envelope.CausationId,
                        envelope.SourceEventId, envelope.IdempotencyKey, CurrentContentSha256 = currentHash,
                        TargetContentSha256 = targetHash, CurrentVersion = history.Current.Version,
                    })),
                    ContentWouldChange = currentHash != targetHash, EvidenceReference = history.EvidenceReference,
                };
            }
            if (!Fresh(envelope.CreatedAt))
                declaration = new KrptConfigRollbackDeclaration(Id, envelope.CorrelationId, envelope.CausationId,
                    "STALE_REQUEST", false, false, false, null, null, null, null, null, null, null, spec.Mode, spec.RunbookId);
            status = declaration.Status;
            await EmitAsync(envelope, status, declaration.TargetValidated ? "declared" : "rejected", deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
            return declaration;
        }
        catch (Exception exception)
        {
            status = exception switch
            {
                OperationCanceledException when ct.IsCancellationRequested => "CANCELLED",
                OperationCanceledException => "TIMED_OUT",
                UnauthorizedAccessException => "NOT_AUTHORIZED",
                _ => "EVALUATION_FAILED",
            };
            using var failureDeadline = new CancellationTokenSource(_timeout);
            try
            {
                await EmitAsync(envelope, status, "failed", failureDeadline.Token);
            }
            catch (Exception auditException)
            {
                throw new AggregateException("Rollback declaration and failure reporting did not complete.", exception, auditException);
            }
            throw;
        }
        finally
        {
            Evaluations.Add(1, new KeyValuePair<string, object?>("status", status));
            Duration.Record(Stopwatch.GetElapsedTime(started).TotalSeconds);
        }
    }

    private string? ValidateContext(KrptEnvelope envelope, KrptConfigRollbackRequest request, KrptTriggerSpec spec)
    {
        if (_registry.SchemaVersion != "1.0.0" || spec.Domain != "SYSTEM" || spec.Kind != KrptKind.Command ||
            spec.Risk != KrptRisk.High || spec.Authorization != KrptAuthorization.Operator ||
            spec.Boundary != KrptBoundary.InternalTruth || spec.IsGated || spec.RunbookId is not null ||
            spec.ApprovalPolicyKey is not null || spec.RbacRoles.Count != 0 ||
            spec.AuditClassification != "OPERATIONAL" || spec.DataClassification != "INTERNAL")
            return "CATALOG_CONTRACT_CHANGED";
        if (envelope.TriggerId != Id || envelope.Domain != spec.Domain || envelope.Kind != spec.Kind ||
            envelope.Risk != spec.Risk || envelope.Authorization != spec.Authorization ||
            envelope.Boundary != spec.Boundary || envelope.Version != _registry.SchemaVersion ||
            envelope.AuditClassification != spec.AuditClassification || envelope.DataClassification != spec.DataClassification)
            return "CATALOG_METADATA_MISMATCH";
        if (spec.Mode != KrptExecutionMode.Observe || envelope.ExecutionMode != spec.Mode)
            return "UNSUPPORTED_MODE";
        if (!Token(envelope.ActorId) || !Token(envelope.SourceSystem) || !Token(envelope.SourceEventId) ||
            !Token(envelope.IdempotencyKey) || !Token(envelope.EntityId) || envelope.EntityId != request.EntityId ||
            (envelope.CausationId is not null && !Token(envelope.CausationId)) ||
            envelope.EvidenceReferences is not { Count: 1 } || !Token(envelope.EvidenceReferences[0]) ||
            envelope.Outcome != KrptOutcome.Pending || envelope.FailureCode is not null ||
            envelope.ReconciliationStatus != KrptReconciliationStatus.NotReconciled)
            return "INVALID_HOST_CONTEXT";
        if (!Fresh(envelope.CreatedAt)) return "STALE_REQUEST";
        if (request.EntityId.Length > 64 || request.TargetVersion < 1 || string.IsNullOrWhiteSpace(request.Reason) ||
            $"Rollback to v{request.TargetVersion}: {request.Reason}".Length > 1024)
            return "INVALID_REQUEST";
        if (request.ConfigType is not ("sla_rules" or "routing_logic" or "automation_triggers" or "monitoring_thresholds"))
            return "UNSUPPORTED_CONFIG_TYPE";
        return null;
    }

    private string? ValidateHistory(KrptEnvelope envelope, KrptConfigRollbackRequest request, KrptConfigRollbackHistory? history)
    {
        if (history is null) return "HISTORY_UNAVAILABLE";
        if (history.OrganizationId != envelope.OrganizationId || history.EntityId != request.EntityId ||
            history.ConfigType != request.ConfigType || history.ActorId != envelope.ActorId ||
            history.SourceSystem != envelope.SourceSystem || history.SourceEventId != envelope.SourceEventId ||
            history.CorrelationId != envelope.CorrelationId ||
            history.EvidenceReference != envelope.EvidenceReferences[0])
            return "HISTORY_BINDING_MISMATCH";
        if (!Fresh(history.CapturedAt)) return "STALE_HISTORY";
        if (history.Current is null) return "CURRENT_VERSION_UNAVAILABLE";
        if (history.Target is null) return "TARGET_VERSION_UNAVAILABLE";
        if (history.Current.Version == int.MaxValue) return "VERSION_EXHAUSTED";
        if (history.Target.Version != request.TargetVersion || history.Current.Version < 1 ||
            history.Target.Version > history.Current.Version || !Historical(history.Target, history.CapturedAt) ||
            !Historical(history.Current, history.CapturedAt) || history.Target.CreatedAt > history.Current.CreatedAt ||
            (history.Target.Version == history.Current.Version && history.Target != history.Current))
            return "INVALID_HISTORY";
        if (!ConfigObject(history.Target.ConfigData) || !ConfigObject(history.Current.ConfigData))
            return "INVALID_CONFIG_DATA";
        return null;
    }

    private bool Fresh(DateTimeOffset timestamp) => timestamp != default && timestamp <= _clock.GetUtcNow() &&
        _clock.GetUtcNow() - timestamp <= _maximumEvidenceAge;

    private static bool Historical(KrptConfigRollbackVersion version, DateTimeOffset capturedAt) =>
        version.CreatedAt != default && version.CreatedAt <= capturedAt;

    private static bool Token(string? value) => !string.IsNullOrWhiteSpace(value) && value.Length <= 256 &&
        !value.Any(char.IsControl);

    private static string Hash(string value) => Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(value)));

    private static bool ConfigObject(string? json)
    {
        if (json is null || Encoding.UTF8.GetByteCount(json) > MaximumConfigBytes) return false;
        try
        {
            using var document = JsonDocument.Parse(json);
            return document.RootElement.ValueKind == JsonValueKind.Object && UniqueProperties(document.RootElement);
        }
        catch (JsonException)
        {
            return false;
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

    private async Task EmitAsync(KrptEnvelope envelope, string status, string phase, CancellationToken ct)
    {
        var audit = new KrptConfigRollbackAudit($"krpt.config.rollback.{phase}", envelope.CorrelationId,
            envelope.CausationId, _clock.GetUtcNow(), Id, envelope.KrptId, envelope.OrganizationId!, status, "HIGH");
        Exception? loggingFailure = null;
        try
        {
            _logger.LogWarning("{KrptConfigRollbackAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception exception)
        {
            loggingFailure = exception;
            audit = audit with { EventType = "krpt.config.rollback.failed", Status = "LOGGING_FAILED" };
        }
        await _audit.PublishAsync(audit, ct).WaitAsync(ct);
        if (loggingFailure is not null) throw new InvalidOperationException("Rollback declaration logging failed.", loggingFailure);
    }
}