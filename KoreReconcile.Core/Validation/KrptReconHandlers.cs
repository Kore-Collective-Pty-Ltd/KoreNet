using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreReconcile.Core.Validation;

public sealed record KrptReconAudit(
    string EventType, string CorrelationId, string? CausationId,
    DateTimeOffset TimestampUtc, string TriggerId, string Status);

public interface IKrptReconAuditSink
{
    Task PublishAsync(KrptReconAudit audit, CancellationToken ct);
}

public sealed class KrptReconMatchHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.RECON.MATCH";
    private readonly SnapshotComparisonRequest _request;
    private readonly IKrptReconAuditSink _audit;
    private readonly ILogger<KrptReconMatchHandler> _logger;

    public KrptReconMatchHandler(SnapshotComparisonRequest request, IKrptReconAuditSink audit)
        : this(request, audit, null) { }

    public KrptReconMatchHandler(SnapshotComparisonRequest request, IKrptReconAuditSink audit,
        ILogger<KrptReconMatchHandler>? logger)
    {
        ArgumentNullException.ThrowIfNull(request);
        ArgumentNullException.ThrowIfNull(audit);
        _request = request with { Internal = Copy(request.Internal), External = Copy(request.External) };
        _audit = audit;
        _logger = logger ?? NullLogger<KrptReconMatchHandler>.Instance;
    }

    private static ReconciliationSnapshot Copy(ReconciliationSnapshot snapshot)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        if (snapshot.Records is null || snapshot.Records.Count > SnapshotReconciliation.MaxRecords)
            throw new SnapshotComparisonException("Source record limit exceeded.");
        return snapshot with { Records = snapshot.Records.ToArray() };
    }

    public string TriggerId => Id;
    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        HandleAssertionAsync(envelope, true, ct);

    internal async Task<KrptDispatchResult> HandleAssertionAsync(KrptEnvelope envelope, bool expectMatch, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (!ValidIdentity(envelope.CorrelationId) || !ValidIdentity(envelope.KrptId) ||
            (envelope.CausationId is not null && !ValidIdentity(envelope.CausationId)) ||
            !ValidIdentity(_request.CorrelationId) || !ValidIdentity(_request.CausationId))
        {
            var correlationId = ValidIdentity(envelope.CorrelationId) ? envelope.CorrelationId :
                ValidIdentity(_request.CorrelationId) ? _request.CorrelationId : "invalid";
            TryLog(LogLevel.Error, new KrptReconAudit(
                "krpt.recon.failed", correlationId, null, DateTimeOffset.UtcNow,
                expectMatch ? Id : KrptReconMismatchHandler.Id, "INVALID_IDENTITY"));
            throw new ArgumentException("Bounded request identity is required.", nameof(envelope));
        }
        var triggerId = expectMatch ? Id : KrptReconMismatchHandler.Id;
        try
        {
            if (envelope.TriggerId != triggerId || envelope.Domain != "RECON" ||
                envelope.Kind != (expectMatch ? KrptKind.Reconciliation : KrptKind.Alert) ||
                envelope.Risk != (expectMatch ? KrptRisk.High : KrptRisk.Critical) ||
                envelope.Authorization != KrptAuthorization.Service || envelope.Boundary != KrptBoundary.InternalTruth ||
                envelope.CorrelationId != _request.CorrelationId || envelope.CausationId != _request.CausationId ||
                envelope.OrganizationId != _request.OrganizationId || envelope.EntityId != _request.EntityId ||
                envelope.CreatedAt != _request.EvaluatedAtUtc)
            {
                await EmitAsync(envelope, triggerId, "failed", "CONTEXT_MISMATCH", ct);
                return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, "Comparison context does not match the request.");
            }
            if (envelope.ExecutionMode != KrptExecutionMode.Reconcile)
            {
                await EmitAsync(envelope, triggerId, "refused", "UNSUPPORTED_MODE", ct);
                return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                    envelope.ExecutionMode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
                    "Snapshot comparison requires Reconcile mode; no state changes are supported.");
            }

            await EmitAsync(envelope, triggerId, "started", "COMPARING", ct);
            SnapshotComparisonResult comparison;
            try
            {
                comparison = SnapshotReconciliation.Compare(_request, ct);
            }
            catch (SnapshotComparisonException)
            {
                await EmitAsync(envelope, triggerId, "failed", "INVALID_EVIDENCE", ct);
                return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                    "Supplied snapshots do not satisfy the comparison contract.");
            }
            var summary = (IReadOnlyDictionary<string, object>)comparison.Result["summary"];
            var matched = (bool)summary["reconciled"];
            var supported = expectMatch == matched;
            var status = supported ? (matched ? "MATCH_SUPPORTED" : "MISMATCH_SUPPORTED") : "ASSERTION_NOT_SUPPORTED";
            ct.ThrowIfCancellationRequested();
            await EmitAsync(envelope, triggerId, matched && supported ? "completed" : "failed", status, ct);
            ct.ThrowIfCancellationRequested();
            var detail = JsonSerializer.Serialize(new
            {
                scope = comparison.Scope, provenance = comparison.Provenance, status, assertionSupported = supported,
                matched, internalCount = summary["internalCount"], externalCount = summary["externalCount"],
                matchedCount = summary["matchedCount"], breakCount = summary["breakCount"],
                sourceAuthenticityVerified = false, sourceCompletenessVerified = false,
                tolerancePolicyVerified = false, settlementVerified = false,
            });
            return supported ? KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail }
                : KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, triggerId, "failed", "CANCELLED", deadline.Token);
            }
            catch (OperationCanceledException) when (deadline.IsCancellationRequested)
            {
                throw new OperationCanceledException("Snapshot comparison cancelled; terminal audit timed out.", ct);
            }
            throw new OperationCanceledException("Snapshot comparison cancelled.", ct);
        }
    }

    private static bool ValidIdentity(string? value)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > 512) return false;
        for (var index = 0; index < value.Length; index++)
        {
            if (char.IsControl(value[index])) return false;
            if (!char.IsSurrogate(value[index])) continue;
            if (!char.IsHighSurrogate(value[index]) || index + 1 >= value.Length ||
                !char.IsLowSurrogate(value[++index])) return false;
        }
        return true;
    }

    private bool TryLog(LogLevel level, KrptReconAudit audit)
    {
        try
        {
            _logger.Log(level, "{KrptReconAudit}", JsonSerializer.Serialize(audit));
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }

    private async Task EmitAsync(KrptEnvelope envelope, string triggerId, string phase, string status, CancellationToken ct)
    {
        var audit = new KrptReconAudit($"krpt.recon.{phase}", envelope.CorrelationId, envelope.CausationId,
            DateTimeOffset.UtcNow, triggerId, status);
        var logged = TryLog(LogLevel.Information, audit);
        try
        {
            await _audit.PublishAsync(audit, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            if (logged)
                TryLog(LogLevel.Error, audit with
                    { EventType = "krpt.recon.failed", Status = "AUDIT_CANCELLED" });
            throw new OperationCanceledException("Reconciliation audit cancelled.", ct);
        }
        catch (Exception error)
        {
            if (logged)
                TryLog(LogLevel.Error, audit with
                    { EventType = "krpt.recon.failed", Status = "AUDIT_DELIVERY_FAILED" });
            if (error is InvalidOperationException)
                throw new InvalidOperationException("Reconciliation audit delivery failed.");
            throw new IOException("Reconciliation audit delivery failed.");
        }
        if (!logged)
            throw new IOException("Reconciliation audit logging failed.");
    }
}

public sealed class KrptReconMismatchHandler(SnapshotComparisonRequest request, IKrptReconAuditSink audit,
    ILogger<KrptReconMatchHandler>? logger) : IKrptTriggerHandler
{
    public KrptReconMismatchHandler(SnapshotComparisonRequest request, IKrptReconAuditSink audit)
        : this(request, audit, null) { }

    public const string Id = "KRPT.RECON.MISMATCH";
    private readonly KrptReconMatchHandler _comparison = new(request, audit, logger);
    public string TriggerId => Id;
    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        _comparison.HandleAssertionAsync(envelope, false, ct);
}