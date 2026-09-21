using Common.Fabric.Audit;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

public interface IPnrKillSwitchService
{
    Task<PnrKillSwitchResult> ArmAsync(PnrKillSwitchArmRequest request, CancellationToken ct = default);
    Task<PnrKillSwitchResult> RevokeAsync(PnrKillSwitchRevokeRequest request, CancellationToken ct = default);
}

public sealed class PnrKillSwitchService : IPnrKillSwitchService
{
    private readonly IPnrGoLiveStateStore _state;
    private readonly IPnrEventBusPublisher _eventBus;
    private readonly IPnrCrmGoLiveAnchoringClient _crm;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrKillSwitchService> _logger;

    public PnrKillSwitchService(
        IPnrGoLiveStateStore state,
        IPnrEventBusPublisher eventBus,
        IPnrCrmGoLiveAnchoringClient crm,
        IAuditTrail auditTrail,
        IConfiguration configuration,
        ILogger<PnrKillSwitchService> logger)
    {
        _state = state;
        _eventBus = eventBus;
        _crm = crm;
        _auditTrail = auditTrail;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<PnrKillSwitchResult> ArmAsync(PnrKillSwitchArmRequest request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.ArmedBy) || string.IsNullOrWhiteSpace(request.Reason))
            return Fail("ArmedBy and Reason are required");

        if (_state.IsKillSwitchArmed)
            return Fail("Kill-switch already armed");

        var correlationId = Guid.NewGuid();
        var causationId = Guid.NewGuid();
        var tenantId = _configuration["PnrControlPlane:TenantId"] ?? "korenet-production";
        var goLiveWasArmed = _state.IsGoLiveArmed;

        var published = await _eventBus.PublishAsync(new PnrEventEnvelope
        {
            EventType = PnrTopicRegistry.KillArmed,
            CorrelationId = correlationId,
            CausationId = causationId,
            TenantId = tenantId,
            Payload = new
            {
                ArmedBy = request.ArmedBy.Trim(),
                Reason = request.Reason.Trim(),
                GoLiveRevoked = goLiveWasArmed,
                FreezeExecutionsOnly = true
            }
        }, ct);

        _state.ArmKillSwitch(request.Reason.Trim());

        var crmAnchored = await _crm.SetGoLiveStatusAsync(
            "KILL_SWITCHED",
            correlationId,
            new { request.ArmedBy, request.Reason, goLiveWasArmed },
            ct);

        await _auditTrail.LogAsync("PnrKillSwitchArmed", new
        {
            request.ArmedBy,
            request.Reason,
            correlationId,
            causationId,
            published,
            crmAnchored,
            goLiveWasArmed
        });

        _logger.LogCritical(
            "PNR KILL-SWITCH ARMED by {ArmedBy} [byte 0x97] executions HALT, intake continues. correlationId={CorrelationId}",
            request.ArmedBy, correlationId);

        return new PnrKillSwitchResult
        {
            Success = true,
            CorrelationId = correlationId,
            CausationId = causationId,
            KillSwitchArmed = true,
            GoLiveRevoked = goLiveWasArmed,
            EventBusPublished = published,
            CrmAnchored = crmAnchored,
            ArmedAtUtc = _state.KillSwitchArmedAtUtc
        };
    }

    public async Task<PnrKillSwitchResult> RevokeAsync(PnrKillSwitchRevokeRequest request, CancellationToken ct = default)
    {
        if (!_state.IsKillSwitchArmed)
            return Fail("Kill-switch is not armed");

        var correlationId = Guid.NewGuid();
        var causationId = Guid.NewGuid();
        var tenantId = _configuration["PnrControlPlane:TenantId"] ?? "korenet-production";

        var published = await _eventBus.PublishAsync(new PnrEventEnvelope
        {
            EventType = PnrTopicRegistry.KillRevoked,
            CorrelationId = correlationId,
            CausationId = causationId,
            TenantId = tenantId,
            Payload = new { request.RevokedBy, request.Reason }
        }, ct);

        _state.RevokeKillSwitch(request.RevokedBy);

        var crmAnchored = await _crm.SetGoLiveStatusAsync(
            "KILL_REVOKED",
            correlationId,
            new { request.RevokedBy, request.Reason, note = "GO-LIVE requires re-arming after kill-switch revoke" },
            ct);

        await _auditTrail.LogAsync("PnrKillSwitchRevoked", new
        {
            request.RevokedBy,
            request.Reason,
            correlationId,
            published,
            crmAnchored
        });

        _logger.LogWarning(
            "PNR kill-switch revoked by {RevokedBy}. GO-LIVE remains disarmed until sovereign re-arming.",
            request.RevokedBy);

        return new PnrKillSwitchResult
        {
            Success = true,
            CorrelationId = correlationId,
            CausationId = causationId,
            KillSwitchArmed = false,
            GoLiveRevoked = false,
            EventBusPublished = published,
            CrmAnchored = crmAnchored
        };
    }

    private static PnrKillSwitchResult Fail(string error) => new() { Success = false, Error = error };
}
