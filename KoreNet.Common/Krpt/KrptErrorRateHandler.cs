using System.Globalization;
using System.Numerics;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptErrorRatePolicy(
    string EvidenceReference, string SourceSystem, string OrganizationId, string EntityId,
    string ObservationSourceSystem, string ErrorClassification, decimal? Threshold,
    DateTimeOffset WindowStartUtc, DateTimeOffset WindowEndUtc);

public sealed record KrptErrorRateObservation(
    string EvidenceReference, string SourceSystem, string OrganizationId, string EntityId,
    string ErrorClassification, long? TotalEvents, long? ErrorEvents,
    DateTimeOffset WindowStartUtc, DateTimeOffset WindowEndUtc,
    DateTimeOffset CapturedAtUtc, bool? CompleteWindow);

public sealed record KrptErrorRateEvidence(KrptErrorRatePolicy Policy, KrptErrorRateObservation Observation);

public sealed record KrptErrorRateAudit(
    string EventType, string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    string TriggerId, string KrptId, string Status, string? Detail);

public interface IKrptErrorRateAuditSink
{
    Task PublishAsync(KrptErrorRateAudit audit, CancellationToken ct);
}

public sealed class KrptErrorRateHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.OBSERVABILITY.ERROR_RATE";
    private readonly KrptErrorRateEvidence _evidence;
    private readonly IKrptErrorRateAuditSink _auditSink;
    private readonly ILogger<KrptErrorRateHandler> _logger;

    public KrptErrorRateHandler(KrptErrorRateEvidence evidence,
        IKrptErrorRateAuditSink auditSink, ILogger<KrptErrorRateHandler> logger)
    {
        _evidence = evidence ?? throw new ArgumentNullException(nameof(evidence));
        _auditSink = auditSink ?? throw new ArgumentNullException(nameof(auditSink));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        try
        {
            ct.ThrowIfCancellationRequested();
            if (envelope.TriggerId != Id || envelope.Domain != "OBSERVABILITY" ||
                envelope.Kind != KrptKind.Alert || envelope.Risk != KrptRisk.Medium ||
                envelope.Authorization != KrptAuthorization.Service ||
                !Token(envelope.KrptId) || !Token(envelope.CorrelationId) ||
                (envelope.CausationId is not null && !Token(envelope.CausationId)))
                return await RefuseAsync(envelope, "INVALID_ENVELOPE", KrptRefusalReason.EvidenceMismatch, ct);

            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
                return await RefuseAsync(envelope, "UNSUPPORTED_MODE",
                    envelope.ExecutionMode == KrptExecutionMode.Observe
                        ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

            if (!ValidEvidence(envelope))
                return await RefuseAsync(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);

            await EmitAsync(envelope, "started", "VALIDATING_SUPPLIED_EVIDENCE", null, ct);
            ct.ThrowIfCancellationRequested();
            var threshold = _evidence.Policy.Threshold!.Value;
            var bits = decimal.GetBits(threshold);
            var numerator = (BigInteger)(uint)bits[0] + ((BigInteger)(uint)bits[1] << 32)
                + ((BigInteger)(uint)bits[2] << 64);
            var denominator = BigInteger.Pow(10, (bits[3] >> 16) & 0xff);
            var total = new BigInteger(_evidence.Observation.TotalEvents!.Value);
            var errors = new BigInteger(_evidence.Observation.ErrorEvents!.Value);
            var observedProduct = errors * denominator;
            var thresholdProduct = total * numerator;
            var breached = observedProduct > thresholdProduct;
            var detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-complete-window-error-rate-breach",
                provenance = "caller-supplied-unverified",
                sourceAuthenticityVerified = false,
                policyAuthorityVerified = false,
                windowCompletenessVerified = false,
                errorClassificationVerified = false,
                threshold,
                totalEvents = _evidence.Observation.TotalEvents,
                errorEvents = _evidence.Observation.ErrorEvents,
                breached,
                assertionSupported = breached,
                formula = "errorEvents * thresholdDenominator > totalEvents * thresholdNumerator",
                thresholdNumerator = numerator.ToString(CultureInfo.InvariantCulture),
                thresholdDenominator = denominator.ToString(CultureInfo.InvariantCulture),
                observedProduct = observedProduct.ToString(CultureInfo.InvariantCulture),
                thresholdProduct = thresholdProduct.ToString(CultureInfo.InvariantCulture),
            });
            ct.ThrowIfCancellationRequested();
            await EmitAsync(envelope, breached ? "completed" : "failed",
                breached ? "BREACH_SUPPORTED" : "ASSERTION_CONTRADICTED", detail, ct);
            ct.ThrowIfCancellationRequested();
            return breached
                ? KrptDispatchResult.Ran(Id, envelope.CorrelationId) with { Detail = detail }
                : KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, "cancelled", "CANCELLED", null, auditTimeout.Token)
                    .WaitAsync(auditTimeout.Token);
            }
            catch (OperationCanceledException)
            {
                throw new OperationCanceledException(auditTimeout.IsCancellationRequested
                    ? "Error-rate cancellation audit delivery timed out."
                    : "Error-rate cancellation audit delivery was cancelled.", ct);
            }
            throw new OperationCanceledException(ct);
        }
    }

    private bool ValidEvidence(KrptEnvelope envelope)
    {
        var policy = _evidence.Policy;
        var observation = _evidence.Observation;
        if (policy is null || observation is null || !Token(envelope.OrganizationId) ||
            !Token(envelope.EntityId) || !Utc(envelope.CreatedAt) ||
            envelope.Boundary is not (KrptBoundary.InternalTruth or KrptBoundary.ExternalUnverifiedClaim))
            return false;

        return Token(policy.EvidenceReference) && Token(observation.EvidenceReference) &&
            policy.EvidenceReference != observation.EvidenceReference &&
            envelope.PolicyReferences is { Count: 1 } && envelope.PolicyReferences[0] == policy.EvidenceReference &&
            envelope.EvidenceReferences is { Count: 1 } && envelope.EvidenceReferences[0] == observation.EvidenceReference &&
            Token(policy.SourceSystem) && Token(observation.SourceSystem) &&
            Token(policy.ObservationSourceSystem) && policy.ObservationSourceSystem == observation.SourceSystem &&
            policy.OrganizationId == envelope.OrganizationId && observation.OrganizationId == envelope.OrganizationId &&
            policy.EntityId == envelope.EntityId && observation.EntityId == envelope.EntityId &&
            Token(policy.ErrorClassification) && policy.ErrorClassification == observation.ErrorClassification &&
            policy.Threshold is >= 0m and <= 1m &&
            observation.TotalEvents is > 0 && observation.ErrorEvents is >= 0 &&
            observation.ErrorEvents <= observation.TotalEvents && observation.CompleteWindow == true &&
            Utc(policy.WindowStartUtc) && Utc(policy.WindowEndUtc) && policy.WindowStartUtc < policy.WindowEndUtc &&
            Utc(observation.WindowStartUtc) && Utc(observation.WindowEndUtc) &&
            observation.WindowStartUtc == policy.WindowStartUtc && observation.WindowEndUtc == policy.WindowEndUtc &&
            Utc(observation.CapturedAtUtc) && observation.CapturedAtUtc >= policy.WindowEndUtc &&
            observation.CapturedAtUtc <= envelope.CreatedAt;
    }

    private static bool Token(string? value)
    {
        if (value is null || value.Length is 0 or > 512 || string.IsNullOrWhiteSpace(value))
            return false;
        for (var index = 0; index < value.Length; index++)
        {
            var character = value[index];
            if (char.IsControl(character) || char.IsLowSurrogate(character)) return false;
            if (char.IsHighSurrogate(character))
            {
                if (++index >= value.Length || !char.IsLowSurrogate(value[index])) return false;
            }
        }
        return true;
    }

    private static bool Utc(DateTimeOffset value) => value != default && value.Offset == TimeSpan.Zero;

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope envelope, string status,
        KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "refused", status, null, ct);
        ct.ThrowIfCancellationRequested();
        return KrptDispatchResult.Refuse(Id, Token(envelope.CorrelationId) ? envelope.CorrelationId : "invalid",
            reason, status);
    }

    private async Task EmitAsync(KrptEnvelope envelope, string eventSuffix, string status, string? detail,
        CancellationToken ct)
    {
        try
        {
            ct.ThrowIfCancellationRequested();
            var audit = new KrptErrorRateAudit("krpt.error_rate." + eventSuffix,
                Token(envelope.CorrelationId) ? envelope.CorrelationId : "invalid",
                Token(envelope.CausationId) ? envelope.CausationId : null,
                DateTimeOffset.UtcNow, Id, Token(envelope.KrptId) ? envelope.KrptId : "invalid", status, detail);
            var loggingFailed = false;
            try
            {
                _logger.LogInformation("{KrptErrorRateAudit}", JsonSerializer.Serialize(audit));
            }
            catch (Exception)
            {
                loggingFailed = true;
                audit = audit with { EventType = "krpt.error_rate.failed", Status = "LOGGING_FAILED", Detail = null };
            }
            ct.ThrowIfCancellationRequested();
            await _auditSink.PublishAsync(audit, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
            if (loggingFailed)
                throw new InvalidOperationException("Error-rate audit logging failed.");
        }
        catch (OperationCanceledException)
        {
            throw new OperationCanceledException("Error-rate audit delivery was cancelled.", ct);
        }
        catch (TimeoutException)
        {
            throw new TimeoutException("Error-rate audit delivery timed out.");
        }
        catch (IOException)
        {
            throw new IOException("Error-rate audit delivery failed.");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Error-rate audit delivery failed.");
        }
    }
}