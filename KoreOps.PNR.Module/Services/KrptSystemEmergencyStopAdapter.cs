using System.Security.Claims;
using KoreNet.Common.Krpt;
using KoreOps.PNR.Module.Models;

namespace KoreOps.PNR.Module.Services;

public sealed record KrptSystemEmergencyStopContext(
    string TenantId,
    Guid EventId,
    Guid CorrelationId,
    Guid? CausationId,
    string IdempotencyKey,
    DateTimeOffset RequestedAt,
    DateTimeOffset ObservedAt);

public enum KrptSystemEmergencyStopDisposition
{
    Unknown,
    Rejected,
    StoppedDeliveryIncomplete,
    Stopped,
}

public sealed record KrptSystemEmergencyStopEvidence(
    KrptEnvelope Envelope,
    KrptSystemEmergencyStopDisposition Disposition,
    Guid? PnrCorrelationId,
    Guid? PnrCausationId,
    DateTime? ArmedAtUtc,
    bool? EventBusPublished,
    bool? CrmAnchored,
    bool? GoLiveRevoked);

public sealed class KrptSystemEmergencyStopAdapter
{
    public const string TriggerId = "KRPT.SYSTEM.EMERGENCY_STOP";
    public const string SourceSystem = "KoreOps.PNR.Module";
    public const string SourceInterface = "POST /api/v1/pnr/kill/arm";
    private readonly KrptTriggerRegistry _registry;
    private readonly string _controlPlaneTenantId;

    public KrptSystemEmergencyStopAdapter(KrptTriggerRegistry registry, string controlPlaneTenantId)
    {
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentException.ThrowIfNullOrWhiteSpace(controlPlaneTenantId);
        _registry = registry;
        _controlPlaneTenantId = controlPlaneTenantId;
    }

    public KrptSystemEmergencyStopEvidence MapAuthorizedResult(
        ClaimsPrincipal principal,
        KrptSystemEmergencyStopContext context,
        PnrKillSwitchArmRequest request,
        PnrKillSwitchResult? result)
    {
        ArgumentNullException.ThrowIfNull(principal);
        ArgumentNullException.ThrowIfNull(context);
        ArgumentNullException.ThrowIfNull(request);
        if (principal.Identity?.IsAuthenticated != true ||
            !principal.HasClaim("permission", "sentinel.admin") ||
            string.IsNullOrWhiteSpace(principal.Identity.Name))
            throw new UnauthorizedAccessException("Authenticated PNR operator context is required.");

        ArgumentException.ThrowIfNullOrWhiteSpace(context.TenantId);
        if (!string.Equals(context.TenantId, _controlPlaneTenantId, StringComparison.Ordinal))
            throw new UnauthorizedAccessException("Request tenant does not match the configured PNR control plane.");
        ArgumentException.ThrowIfNullOrWhiteSpace(context.IdempotencyKey);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.ArmedBy);
        ArgumentException.ThrowIfNullOrWhiteSpace(request.Reason);
        if (context.EventId == Guid.Empty || context.CorrelationId == Guid.Empty ||
            context.CausationId == Guid.Empty || context.RequestedAt == default ||
            context.ObservedAt < context.RequestedAt)
            throw new ArgumentException("Trusted event identity and ordered timestamps are required.", nameof(context));

        var spec = _registry.Get(TriggerId);
        if (spec.Domain != "SYSTEM" || spec.Kind != KrptKind.Command ||
            spec.Risk != KrptRisk.Critical || spec.Authorization != KrptAuthorization.HumanApproval ||
            spec.Mode != KrptExecutionMode.EmergencyStop || spec.Boundary != KrptBoundary.InternalTruth)
            throw new KrptRegistryException("Emergency-stop catalog contract changed; owner review is required.");

        var disposition = Classify(result, context);
        var stopped = disposition is KrptSystemEmergencyStopDisposition.Stopped or
            KrptSystemEmergencyStopDisposition.StoppedDeliveryIncomplete;
        var evidence = new List<string>();
        if (result?.CorrelationId is Guid pnrCorrelation && pnrCorrelation != Guid.Empty)
            evidence.Add($"pnr:correlation:{pnrCorrelation:D}");
        if (result?.CausationId is Guid pnrCausation && pnrCausation != Guid.Empty)
            evidence.Add($"pnr:causation:{pnrCausation:D}");

        return new KrptSystemEmergencyStopEvidence(new KrptEnvelope
        {
            TriggerId = spec.Id,
            KrptId = context.EventId.ToString("D"),
            Kind = spec.Kind,
            Domain = spec.Domain,
            Version = _registry.SchemaVersion,
            CorrelationId = context.CorrelationId.ToString("D"),
            CausationId = context.CausationId?.ToString("D"),
            IdempotencyKey = context.IdempotencyKey,
            ExecutionMode = spec.Mode,
            Risk = spec.Risk,
            Authorization = spec.Authorization,
            Boundary = spec.Boundary,
            ActorId = principal.Identity.Name,
            OrganizationId = context.TenantId,
            SourceSystem = SourceSystem,
            SourceEventId = context.EventId.ToString("D"),
            EntityType = "PNR_GLOBAL_KILL_SWITCH",
            EntityId = SourceInterface,
            CurrentState = stopped ? "KILL_SWITCHED" : null,
            RequestedState = "KILL_SWITCHED",
            EvidenceReferences = evidence.ToArray(),
            Severity = KrptSeverity.Critical,
            AuditClassification = spec.AuditClassification,
            DataClassification = spec.DataClassification,
            Outcome = stopped ? KrptOutcome.Succeeded :
                disposition == KrptSystemEmergencyStopDisposition.Rejected ? KrptOutcome.Rejected : KrptOutcome.Pending,
            CreatedAt = context.RequestedAt,
            UpdatedAt = context.ObservedAt,
        }, disposition, result?.CorrelationId, result?.CausationId, result?.ArmedAtUtc,
            result?.EventBusPublished, result?.CrmAnchored, result?.GoLiveRevoked);
    }

    private static KrptSystemEmergencyStopDisposition Classify(
        PnrKillSwitchResult? result, KrptSystemEmergencyStopContext context)
    {
        if (result is null)
            return KrptSystemEmergencyStopDisposition.Unknown;
        if (!result.Success)
            return !result.KillSwitchArmed && !string.IsNullOrWhiteSpace(result.Error) &&
                result.ArmedAtUtc is null && result.CorrelationId is null && result.CausationId is null &&
                !result.EventBusPublished && !result.CrmAnchored && !result.GoLiveRevoked
                ? KrptSystemEmergencyStopDisposition.Rejected
                : KrptSystemEmergencyStopDisposition.Unknown;
        if (!result.KillSwitchArmed || !string.IsNullOrEmpty(result.Error) ||
            result.CorrelationId is not Guid correlation || correlation == Guid.Empty ||
            result.CausationId is not Guid causation || causation == Guid.Empty ||
            result.ArmedAtUtc is not DateTime armedAt || armedAt.Kind != DateTimeKind.Utc ||
            armedAt < context.RequestedAt.UtcDateTime || armedAt > context.ObservedAt.UtcDateTime)
            return KrptSystemEmergencyStopDisposition.Unknown;
        return result.EventBusPublished && result.CrmAnchored
            ? KrptSystemEmergencyStopDisposition.Stopped
            : KrptSystemEmergencyStopDisposition.StoppedDeliveryIncomplete;
    }
}