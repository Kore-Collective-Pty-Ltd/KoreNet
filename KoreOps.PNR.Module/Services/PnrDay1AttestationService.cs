using Common.Fabric.Audit;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

public interface IPnrDay1AttestationService
{
    Task<PnrDay1AttestationResult> AttestAsync(PnrDay1AttestationRequest request, CancellationToken ct = default);
}

public sealed class PnrDay1AttestationService : IPnrDay1AttestationService
{
    private readonly IPnrGoLiveStateStore _state;
    private readonly IPnrEventBusPublisher _eventBus;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrDay1AttestationService> _logger;

    public PnrDay1AttestationService(
        IPnrGoLiveStateStore state,
        IPnrEventBusPublisher eventBus,
        IAuditTrail auditTrail,
        IConfiguration configuration,
        ILogger<PnrDay1AttestationService> logger)
    {
        _state = state;
        _eventBus = eventBus;
        _auditTrail = auditTrail;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<PnrDay1AttestationResult> AttestAsync(PnrDay1AttestationRequest request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.AttestedBy))
            return Fail("AttestedBy is required");

        if (string.IsNullOrWhiteSpace(request.StabilitySummary))
            return Fail("StabilitySummary is required");

        if (!_state.IsGoLiveArmed)
            return Fail("GO-LIVE not armed [byte 0x97] Day-1 attestation requires operational GO-LIVE state");

        if (_state.IsKillSwitchArmed)
            return Fail("Kill-switch is armed [byte 0x97] resolve before Day-1 attestation");

        if (!request.KillSwitchDrillConfirmed)
            return Fail("Kill-switch drill confirmation required (untriggered drill attestation)");

        var correlationId = Guid.NewGuid();
        var causationId = Guid.NewGuid();
        var tenantId = _configuration["PnrControlPlane:TenantId"] ?? "korenet-production";
        var attestationId = $"PNR-DAY1-{DateTime.UtcNow:yyyyMMddHHmmss}";

        var published = await _eventBus.PublishAsync(new PnrEventEnvelope
        {
            EventType = PnrTopicRegistry.Day1Attested,
            CorrelationId = correlationId,
            CausationId = causationId,
            TenantId = tenantId,
            Payload = new
            {
                AttestationId = attestationId,
                request.AttestedBy,
                request.StabilitySummary,
                request.IncidentCount,
                request.KillSwitchDrillConfirmed,
                request.DomainConfidence,
                GoLiveArmedBy = _state.GoLiveArmedBy,
                GoLiveArmedAtUtc = _state.GoLiveArmedAtUtc,
                OperationalState = "NORMAL"
            }
        }, ct);

        await _auditTrail.LogAsync("PnrDay1Attested", new
        {
            attestationId,
            correlationId,
            causationId,
            request.AttestedBy,
            request.IncidentCount,
            published
        });

        _logger.LogInformation(
            "PNR Day-1 attested by {AttestedBy} attestationId={AttestationId} correlationId={CorrelationId}",
            request.AttestedBy, attestationId, correlationId);

        return new PnrDay1AttestationResult
        {
            Success = true,
            CorrelationId = correlationId,
            AttestationId = attestationId,
            EventBusPublished = published,
            AttestedAtUtc = DateTime.UtcNow
        };
    }

    private static PnrDay1AttestationResult Fail(string error) => new() { Success = false, Error = error };
}
