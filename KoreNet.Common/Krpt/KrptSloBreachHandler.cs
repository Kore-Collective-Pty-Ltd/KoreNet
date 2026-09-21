using System.Globalization;
using System.Numerics;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptSloPolicy(
    string EvidenceReference, string SourceSystem, string OrganizationId, string EntityId,
    string SloName, string Sli, decimal? Objective,
    DateTimeOffset WindowStartUtc, DateTimeOffset WindowEndUtc);

public sealed record KrptSloObservation(
    string EvidenceReference, string SourceSystem, string OrganizationId, string EntityId,
    string SloName, string Sli, long? TotalEvents, long? BadEvents,
    DateTimeOffset WindowStartUtc, DateTimeOffset WindowEndUtc,
    DateTimeOffset CapturedAtUtc, bool? CompleteWindow);

public sealed record KrptSloBreachEvidence(KrptSloPolicy Policy, KrptSloObservation Observation);

public sealed record KrptSloBreachAudit(
    string EventType, string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    string TriggerId, string KrptId, string Status, string? Detail);

public interface IKrptSloBreachAuditSink
{
    Task PublishAsync(KrptSloBreachAudit audit, CancellationToken ct);
}

public sealed class KrptSloBreachHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.OBSERVABILITY.SLO_BREACH";
    private readonly KrptSloBreachEvidence _evidence;
    private readonly IKrptSloBreachAuditSink _auditSink;
    private readonly ILogger<KrptSloBreachHandler> _logger;

    public KrptSloBreachHandler(KrptSloBreachEvidence evidence,
        IKrptSloBreachAuditSink auditSink, ILogger<KrptSloBreachHandler> logger)
    {
        _evidence = evidence ?? throw new ArgumentNullException(nameof(evidence));
        _auditSink = auditSink ?? throw new ArgumentNullException(nameof(auditSink));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var startedAttempted = false;
        try
        {
            return await ValidateAsync(envelope, ct, () => startedAttempted = true);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            if (startedAttempted)
            {
                using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
                try
                {
                    await EmitAsync(envelope, "krpt.slo.failed", "CANCELLED", null, auditTimeout.Token)
                        .WaitAsync(auditTimeout.Token);
                }
                catch (OperationCanceledException)
                {
                    throw new OperationCanceledException("SLO validation was cancelled.", ct);
                }
            }
            throw new OperationCanceledException("SLO validation was cancelled.", ct);
        }
    }

    private async Task<KrptDispatchResult> ValidateAsync(KrptEnvelope envelope, CancellationToken ct,
        Action startedAttempt)
    {
        ct.ThrowIfCancellationRequested();
        if (envelope.TriggerId != Id || envelope.Domain != "OBSERVABILITY" ||
            envelope.Kind != KrptKind.Alert || string.IsNullOrWhiteSpace(envelope.KrptId) ||
            string.IsNullOrWhiteSpace(envelope.CorrelationId))
            return await RefuseAsync(envelope, "INVALID_ENVELOPE", KrptRefusalReason.EvidenceMismatch, ct);

        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return await RefuseAsync(envelope, "UNSUPPORTED_MODE",
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

        if (!ValidEvidence(envelope))
            return await RefuseAsync(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);

        ct.ThrowIfCancellationRequested();
        startedAttempt();
        await EmitAsync(envelope, "krpt.slo.started", "VALIDATING_SUPPLIED_EVIDENCE", null, ct);
        var policy = _evidence.Policy;
        var observation = _evidence.Observation;
        var objective = policy.Objective!.Value;
        var bits = decimal.GetBits(objective);
        var objectiveNumerator = (BigInteger)(uint)bits[0] + ((BigInteger)(uint)bits[1] << 32)
            + ((BigInteger)(uint)bits[2] << 64);
        var denominator = BigInteger.Pow(10, (bits[3] >> 16) & 0xff);
        var total = new BigInteger(observation.TotalEvents!.Value);
        var bad = new BigInteger(observation.BadEvents!.Value);
        var allowedBadNumerator = total * (denominator - objectiveNumerator);
        var breached = bad * denominator > allowedBadNumerator;
        var detail = JsonSerializer.Serialize(new
        {
            scope = "supplied-complete-window-slo-breach",
            provenance = "caller-supplied-unverified",
            sourceAuthenticityVerified = false,
            objective,
            totalEvents = observation.TotalEvents,
            badEvents = observation.BadEvents,
            breached,
            assertionSupported = breached,
            compliant = !breached,
            formula = "badEvents * objectiveDenominator > totalEvents * (objectiveDenominator - objectiveNumerator)",
            objectiveNumerator = objectiveNumerator.ToString(CultureInfo.InvariantCulture),
            objectiveDenominator = denominator.ToString(CultureInfo.InvariantCulture),
            allowedBadNumerator = allowedBadNumerator.ToString(CultureInfo.InvariantCulture),
            allowedBadDenominator = denominator.ToString(CultureInfo.InvariantCulture),
        });
        ct.ThrowIfCancellationRequested();
        await EmitAsync(envelope, breached ? "krpt.slo.completed" : "krpt.slo.failed",
            breached ? "BREACH_SUPPORTED" : "ASSERTION_CONTRADICTED", detail, ct);
        return breached
            ? KrptDispatchResult.Ran(Id, envelope.CorrelationId) with { Detail = detail }
            : KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
    }

    private bool ValidEvidence(KrptEnvelope envelope)
    {
        var policy = _evidence.Policy;
        var observation = _evidence.Observation;
        if (policy is null || observation is null ||
            string.IsNullOrWhiteSpace(envelope.OrganizationId) || string.IsNullOrWhiteSpace(envelope.EntityId) ||
            !Utc(envelope.CreatedAt) || envelope.EvidenceReferences is null || envelope.PolicyReferences is null ||
            envelope.Boundary is not (KrptBoundary.InternalTruth or KrptBoundary.ExternalUnverifiedClaim))
            return false;

        return !string.IsNullOrWhiteSpace(policy.EvidenceReference) &&
            !string.IsNullOrWhiteSpace(observation.EvidenceReference) &&
            policy.EvidenceReference != observation.EvidenceReference &&
            envelope.PolicyReferences.Count == 1 && envelope.PolicyReferences[0] == policy.EvidenceReference &&
            envelope.EvidenceReferences.Count == 1 && envelope.EvidenceReferences[0] == observation.EvidenceReference &&
            !string.IsNullOrWhiteSpace(policy.SourceSystem) && !string.IsNullOrWhiteSpace(observation.SourceSystem) &&
            policy.OrganizationId == envelope.OrganizationId && observation.OrganizationId == envelope.OrganizationId &&
            policy.EntityId == envelope.EntityId && observation.EntityId == envelope.EntityId &&
            !string.IsNullOrWhiteSpace(policy.SloName) && policy.SloName == observation.SloName &&
            !string.IsNullOrWhiteSpace(policy.Sli) && policy.Sli == observation.Sli &&
            policy.Objective is >= 0m and <= 1m &&
            observation.TotalEvents is > 0 && observation.BadEvents is >= 0 &&
            observation.BadEvents <= observation.TotalEvents && observation.CompleteWindow == true &&
            Utc(policy.WindowStartUtc) && Utc(policy.WindowEndUtc) &&
            policy.WindowStartUtc < policy.WindowEndUtc &&
            Utc(observation.WindowStartUtc) && Utc(observation.WindowEndUtc) &&
            observation.WindowStartUtc == policy.WindowStartUtc && observation.WindowEndUtc == policy.WindowEndUtc &&
            Utc(observation.CapturedAtUtc) && observation.CapturedAtUtc >= policy.WindowEndUtc &&
            observation.CapturedAtUtc <= envelope.CreatedAt;
    }

    private static bool Utc(DateTimeOffset value) => value != default && value.Offset == TimeSpan.Zero;

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope envelope, string status,
        KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "krpt.slo.refused", status, null, ct);
        return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, reason, status);
    }

    private async Task EmitAsync(KrptEnvelope envelope, string eventType, string status, string? detail,
        CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var audit = new KrptSloBreachAudit(eventType, envelope.CorrelationId, envelope.CausationId,
            DateTimeOffset.UtcNow, envelope.TriggerId, envelope.KrptId, status, detail);
        var loggingFailed = false;
        try
        {
            _logger.LogInformation("{KrptSloBreachAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with { EventType = "krpt.slo.failed", Status = "LOGGING_FAILED", Detail = null };
        }
        try
        {
            await _auditSink.PublishAsync(audit, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException)
        {
            throw new OperationCanceledException("SLO audit publication was cancelled.", ct);
        }
        catch (IOException)
        {
            throw new IOException("SLO audit delivery failed.");
        }
        catch (TimeoutException)
        {
            throw new TimeoutException("SLO audit delivery timed out.");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("SLO audit delivery failed.");
        }
        ct.ThrowIfCancellationRequested();
        if (loggingFailed)
            throw new InvalidOperationException("SLO audit logging failed.");
    }
}