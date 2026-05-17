using Common.Fabric.Audit;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

public interface IPnrGoLiveArmingService
{
    Task<PnrGoLiveArmingResult> ArmAsync(PnrGoLiveArmingRequest request, CancellationToken ct = default);
    Task<PnrGoLiveArmingResult> RevokeAsync(string revokedBy, string reason, CancellationToken ct = default);
    PnrGoLiveStatus GetStatus();
}

public sealed class PnrGoLiveArmingService : IPnrGoLiveArmingService
{
    private readonly IPnrGoLiveStateStore _state;
    private readonly IPnrShadowAttestationValidator _shadowValidator;
    private readonly IPnrEventBusPublisher _eventBus;
    private readonly IPnrExecutionGateService _gates;
    private readonly IPnrCrmGoLiveAnchoringClient _crm;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrGoLiveArmingService> _logger;

    public PnrGoLiveArmingService(
        IPnrGoLiveStateStore state,
        IPnrShadowAttestationValidator shadowValidator,
        IPnrEventBusPublisher eventBus,
        IPnrExecutionGateService gates,
        IPnrCrmGoLiveAnchoringClient crm,
        IAuditTrail auditTrail,
        IConfiguration configuration,
        ILogger<PnrGoLiveArmingService> logger)
    {
        _state = state;
        _shadowValidator = shadowValidator;
        _eventBus = eventBus;
        _gates = gates;
        _crm = crm;
        _auditTrail = auditTrail;
        _configuration = configuration;
        _logger = logger;
    }

    public PnrGoLiveStatus GetStatus() => _gates.GetStatus();

    public async Task<PnrGoLiveArmingResult> ArmAsync(PnrGoLiveArmingRequest request, CancellationToken ct = default)
    {
        var sovereignName = _configuration["PnrControlPlane:SovereignSigner:Name"];
        var sovereignRole = _configuration["PnrControlPlane:SovereignSigner:Role"];

        if (string.IsNullOrWhiteSpace(sovereignName) || string.IsNullOrWhiteSpace(sovereignRole))
            return Fail("SOVEREIGN SIGNER NOT CONFIGURED - set PnrControlPlane:SovereignSigner:Name and Role via secrets or environment", halted: true);

        var signedName = request.SignedByName.Trim();
        var signedRole = request.SignedByRole.Trim();

        if (!string.Equals(signedName, sovereignName, StringComparison.OrdinalIgnoreCase))
            return Fail("SOVEREIGN SIGNATURE INVALID - ù signer name does not match configured sovereign authority", halted: true);

        var roleAuthorized = string.Equals(signedRole, sovereignRole, StringComparison.OrdinalIgnoreCase)
            || signedRole.Contains("Chief Executive", StringComparison.OrdinalIgnoreCase)
            || string.Equals(signedRole, "CEO", StringComparison.OrdinalIgnoreCase);

        if (!roleAuthorized)
            return Fail("SOVEREIGN SIGNATURE INVALID - ù only non-delegable CEO authority may arm GO-LIVE", halted: true);

        if (string.IsNullOrWhiteSpace(request.Signature))
            return Fail("SOVEREIGN SIGNATURE REQUIRED", halted: true);

        if (_state.IsGoLiveArmed)
            return Fail("GO-LIVE already armed - ù no partial or duplicate arming", halted: true);

        if (_state.IsKillSwitchArmed)
            return Fail("KILL-SWITCH ARMED - ù revoke kill-switch before GO-LIVE arming", halted: true);

        var shadow = await _shadowValidator.ValidateAsync(ct);
        if (!shadow.IsValid && !request.ConfirmShadowAttestation)
        {
            return Fail(
                $"SHADOW ATTESTATION FAILED - ù arming invalid: {string.Join("; ", shadow.Failures)}",
                halted: true);
        }

        var correlationId = Guid.NewGuid();
        var causationId = Guid.NewGuid();
        var tenantId = _configuration["PnrControlPlane:TenantId"] ?? "korenet-production";
        var armingId = $"PNR-GOLIVE-{DateTime.UtcNow:yyyyMMddHHmmss}";

        var envelope = new PnrEventEnvelope
        {
            EventType = PnrTopicRegistry.GoLiveArmed,
            CorrelationId = correlationId,
            CausationId = causationId,
            TenantId = tenantId,
            Payload = new
            {
                ArmingId = armingId,
                ArmingClass = "SOVEREIGN",
                SignedByName = request.SignedByName,
                SignedByRole = request.SignedByRole,
                SignedDate = request.SignedDate,
                Domains = new[] { "Support", "Dev", "Payment", "Release" },
                ShadowAttestationConfirmed = request.ConfirmShadowAttestation || shadow.IsValid,
                ShadowFailures = shadow.Failures
            }
        };

        var published = await _eventBus.PublishAsync(envelope, ct);
        _state.ArmGoLive(request.SignedByName, correlationId);

        var crmAnchored = await _crm.SetGoLiveStatusAsync(
            "ARMED",
            correlationId,
            new { armingId, request.SignedByName, request.SignedByRole },
            ct);

        await _auditTrail.LogAsync("PnrGoLiveArmed", new
        {
            armingId,
            correlationId,
            causationId,
            request.SignedByName,
            published,
            crmAnchored,
            sovereign = true
        });

        _logger.LogCritical(
            "PNR GO-LIVE ARMED by {Signer} at {At} - ù correlationId={CorrelationId} eventPublished={Published}",
            request.SignedByName, DateTime.UtcNow, correlationId, published);

        return new PnrGoLiveArmingResult
        {
            Success = true,
            CorrelationId = correlationId,
            CausationId = causationId,
            ArmingId = armingId,
            State = PnrGoLiveState.Armed,
            ArmedAtUtc = DateTime.UtcNow,
            EventBusPublished = published,
            CrmAnchored = crmAnchored,
            CorridorsUnlocked = true
        };
    }

    public async Task<PnrGoLiveArmingResult> RevokeAsync(string revokedBy, string reason, CancellationToken ct = default)
    {
        if (!_state.IsGoLiveArmed)
            return Fail("GO-LIVE not currently armed", halted: false);

        var correlationId = Guid.NewGuid();
        var causationId = Guid.NewGuid();
        var tenantId = _configuration["PnrControlPlane:TenantId"] ?? "korenet-production";

        var published = await _eventBus.PublishAsync(new PnrEventEnvelope
        {
            EventType = PnrTopicRegistry.GoLiveRevoked,
            CorrelationId = correlationId,
            CausationId = causationId,
            TenantId = tenantId,
            Payload = new { RevokedBy = revokedBy, Reason = reason }
        }, ct);

        _state.RevokeGoLive(revokedBy);

        var crmAnchored = await _crm.SetGoLiveStatusAsync(
            "REVOKED",
            correlationId,
            new { revokedBy, reason },
            ct);

        await _auditTrail.LogAsync("PnrGoLiveRevoked", new { revokedBy, reason, correlationId, published, crmAnchored });

        return new PnrGoLiveArmingResult
        {
            Success = true,
            CorrelationId = correlationId,
            CausationId = causationId,
            State = PnrGoLiveState.Revoked,
            EventBusPublished = published,
            CrmAnchored = crmAnchored,
            CorridorsUnlocked = false
        };
    }

    private static PnrGoLiveArmingResult Fail(string error, bool halted) => new()
    {
        Success = false,
        Error = error,
        Halted = halted,
        State = PnrGoLiveState.NotArmed
    };
}
