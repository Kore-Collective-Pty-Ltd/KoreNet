using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptRecoveryEvidence(
    string KrptId, string SourceSystem,
    DateTimeOffset BeforeCapturedAtUtc, DateTimeOffset AfterCapturedAtUtc,
    SuppliedRecoveryComparisonRequest Comparison);

public sealed record KrptRecoveryAudit(
    string EventType, string CorrelationId, string? CausationId,
    DateTimeOffset TimestampUtc, string TriggerId, string KrptId, string Status, string Severity);

public interface IKrptRecoveryAuditSink
{
    Task PublishAsync(KrptRecoveryAudit audit, CancellationToken ct);
}

public sealed class KrptRecoveryVerifyHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.DR.VERIFY";
    private readonly KrptRecoveryComparisonHandler _handler;

    public KrptRecoveryVerifyHandler(
        KrptRecoveryEvidence evidence, IKrptRecoveryAuditSink audit,
        ILogger<KrptRecoveryVerifyHandler> logger)
    {
        _handler = new(evidence, audit, logger, false);
    }

    public string TriggerId => Id;
    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        _handler.HandleAsync(envelope, ct);
}

public sealed class KrptRecoveryReconcileHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.DR.RECONCILE";
    private readonly KrptRecoveryComparisonHandler _handler;

    public KrptRecoveryReconcileHandler(
        KrptRecoveryEvidence evidence, IKrptRecoveryAuditSink audit,
        ILogger<KrptRecoveryReconcileHandler> logger)
    {
        _handler = new(evidence, audit, logger, true);
    }

    public string TriggerId => Id;
    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        _handler.HandleAsync(envelope, ct);
}

internal sealed class KrptRecoveryComparisonHandler
{
    private readonly KrptRecoveryEvidence _evidence;
    private readonly IKrptRecoveryAuditSink _audit;
    private readonly ILogger _logger;
    private readonly bool _reconcile;
    private string Id => _reconcile ? KrptRecoveryReconcileHandler.Id : KrptRecoveryVerifyHandler.Id;
    private string Prefix => _reconcile ? "krpt.dr.reconcile" : "krpt.dr.verify";

    internal KrptRecoveryComparisonHandler(
        KrptRecoveryEvidence evidence, IKrptRecoveryAuditSink audit, ILogger logger, bool reconcile)
    {
        ArgumentNullException.ThrowIfNull(evidence);
        ArgumentNullException.ThrowIfNull(audit);
        ArgumentNullException.ThrowIfNull(logger);
        _evidence = evidence;
        _audit = audit;
        _logger = logger;
        _reconcile = reconcile;
    }

    internal async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct)
    {
        try
        {
            ct.ThrowIfCancellationRequested();
            if (!ValidEnvelope(envelope))
                return await RefuseAsync(envelope, "INVALID_CONTEXT", KrptRefusalReason.EvidenceMismatch, ct);
            if (envelope.ExecutionMode != (_reconcile ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate))
                return await RefuseAsync(envelope, "UNSUPPORTED_MODE",
                    envelope.ExecutionMode == KrptExecutionMode.Observe
                        ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

            SuppliedRecoveryComparisonResult comparison;
            try
            {
                if (!ValidEvidence(envelope)) throw new SuppliedRecoveryComparisonException();
                var request = _evidence.Comparison with
                {
                    Before = Snapshot(_evidence.Comparison.Before, ct),
                    After = Snapshot(_evidence.Comparison.After, ct),
                };
                comparison = SuppliedRecoveryComparison.Compare(request, ct);
                if (comparison.BeforeCount == 0 && comparison.AfterCount == 0)
                    throw new SuppliedRecoveryComparisonException();
            }
            catch (SuppliedRecoveryComparisonException)
            {
                return await RefuseAsync(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);
            }

            await EmitAsync(envelope, "started", "COMPARING_SUPPLIED_MANIFESTS", "Info", ct);
            var divergent = !comparison.SuppliedManifestsEqual;
            var status = divergent ? "SUPPLIED_DIVERGENCE" : "SUPPLIED_EQUAL";
            var detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-recovery-manifest-comparison",
                provenance = "caller-supplied-unverified",
                status,
                suppliedManifestsEqual = comparison.SuppliedManifestsEqual,
                beforeCount = comparison.BeforeCount,
                afterCount = comparison.AfterCount,
                unchangedCount = comparison.UnchangedCount,
                missingCount = comparison.MissingCount,
                extraCount = comparison.ExtraCount,
                changedCount = comparison.ChangedCount,
                sourceAuthenticityVerified = false,
                sourceCompletenessVerified = false,
                contextAuthenticated = false,
                fileContentsVerified = false,
                restorationVerified = false,
                disasterRecoveryVerified = false,
            });
            await EmitAsync(envelope, divergent ? "failed" : "completed", status, divergent ? "High" : "Info", ct);
            ct.ThrowIfCancellationRequested();
            return divergent && !_reconcile
                ? KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail)
                : KrptDispatchResult.Ran(Id, envelope.CorrelationId) with { Detail = detail };
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            await TerminalAuditAsync(envelope, "CANCELLED");
            throw new OperationCanceledException(ct);
        }
        catch (Exception)
        {
            await TerminalAuditAsync(envelope, "RECOVERY_ERROR");
            throw new InvalidOperationException("Recovery comparison or audit delivery failed.");
        }
    }

    private bool ValidEnvelope(KrptEnvelope? envelope) =>
        envelope is not null && envelope.TriggerId == Id && envelope.Domain == "DR" &&
        envelope.Kind == (_reconcile ? KrptKind.Reconciliation : KrptKind.Workflow) &&
        envelope.Risk == KrptRisk.High && envelope.Authorization == KrptAuthorization.Service &&
        envelope.Boundary == KrptBoundary.InternalTruth && envelope.Version == "1.0.0" &&
        envelope.AuditClassification == "OPERATIONAL" && envelope.DataClassification == "RESTRICTED" &&
        ValidToken(envelope.KrptId) && ValidToken(envelope.CorrelationId) &&
        (envelope.CausationId is null || ValidToken(envelope.CausationId)) &&
        ValidToken(envelope.IdempotencyKey) && ValidToken(envelope.OrganizationId) &&
        ValidToken(envelope.EntityId) && ValidToken(envelope.SourceSystem) &&
        ValidTime(envelope.CreatedAt) && envelope.CreatedAt <= DateTimeOffset.UtcNow;

    private bool ValidEvidence(KrptEnvelope envelope)
    {
        var request = _evidence.Comparison;
        if (request is null || request.Before?.Source is null || request.After?.Source is null ||
            _evidence.KrptId != envelope.KrptId || _evidence.SourceSystem != envelope.SourceSystem ||
            request.CorrelationId != envelope.CorrelationId || request.CausationId != envelope.CausationId ||
            request.TenantId != envelope.OrganizationId || request.EntityId != envelope.EntityId ||
            request.EvaluatedAtUtc != envelope.CreatedAt || !ValidTime(request.EvaluatedAtUtc) ||
            !ValidTime(_evidence.BeforeCapturedAtUtc) || !ValidTime(_evidence.AfterCapturedAtUtc) ||
            _evidence.BeforeCapturedAtUtc > _evidence.AfterCapturedAtUtc ||
            _evidence.AfterCapturedAtUtc > envelope.CreatedAt || envelope.EvidenceReferences is not { Count: 2 })
            return false;
        var references = new HashSet<string>(envelope.EvidenceReferences, StringComparer.Ordinal);
        return references.Count == 2 && references.All(ValidToken) &&
            references.Contains(request.Before.Source.SnapshotReference) &&
            references.Contains(request.After.Source.SnapshotReference);
    }

    private static SuppliedRecoveryManifest Snapshot(SuppliedRecoveryManifest manifest, CancellationToken ct)
    {
        if (manifest.Entries is null || manifest.Entries.Count > SuppliedRecoveryComparison.MaxEntries)
            throw new SuppliedRecoveryComparisonException();
        var entries = new List<SuppliedRecoveryEntry>();
        foreach (var entry in manifest.Entries)
        {
            ct.ThrowIfCancellationRequested();
            if (entries.Count >= SuppliedRecoveryComparison.MaxEntries)
                throw new SuppliedRecoveryComparisonException();
            entries.Add(entry);
        }
        return manifest with { Entries = entries.ToArray() };
    }

    private static bool ValidTime(DateTimeOffset value) => value != default && value.Offset == TimeSpan.Zero;
    private static bool ValidToken(string? value) => value is { Length: > 0 and <= 128 } &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');
    private static string SafeToken(string? value) => ValidToken(value) ? value! : string.Empty;

    private async Task<KrptDispatchResult> RefuseAsync(
        KrptEnvelope? envelope, string status, KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "failed", status, "High", ct);
        return KrptDispatchResult.Refuse(Id, SafeToken(envelope?.CorrelationId), reason, status);
    }

    private async Task TerminalAuditAsync(KrptEnvelope? envelope, string status)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        try
        {
            await EmitAsync(envelope, "failed", status, "High", timeout.Token);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Recovery terminal audit delivery failed.");
        }
    }

    private async Task EmitAsync(KrptEnvelope? envelope, string phase, string status, string severity, CancellationToken ct)
    {
        var audit = new KrptRecoveryAudit($"{Prefix}.{phase}", SafeToken(envelope?.CorrelationId),
            ValidToken(envelope?.CausationId) ? envelope!.CausationId : null,
            DateTimeOffset.UtcNow, Id, SafeToken(envelope?.KrptId), status, severity);
        try
        {
            ct.ThrowIfCancellationRequested();
            await _audit.PublishAsync(audit, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
            _logger.Log(severity == "High" ? LogLevel.Warning : LogLevel.Information,
                "{KrptRecoveryAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            TryLogFailure(audit with
            {
                EventType = $"{Prefix}.failed", Status = "AUDIT_DELIVERY_FAILED", Severity = "High",
            });
            if (ct.IsCancellationRequested) throw new OperationCanceledException(ct);
            throw new InvalidOperationException("Recovery audit delivery failed.");
        }
    }

    private bool TryLogFailure(KrptRecoveryAudit audit)
    {
        try
        {
            _logger.LogError("{KrptRecoveryAudit}", JsonSerializer.Serialize(audit));
            return true;
        }
        catch (Exception)
        {
            return false;
        }
    }
}