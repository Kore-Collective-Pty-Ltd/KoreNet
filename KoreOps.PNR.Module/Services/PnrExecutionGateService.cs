using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Domain execution gates per Section 7. FAIL-CLOSED when not armed or kill-switch active.
/// </summary>
public interface IPnrExecutionGateService
{
    PnrExecutionGateResult Evaluate(PnrDomain domain, bool hasExplicitApproval, bool hasVerification = false);
    PnrGoLiveStatus GetStatus();
}

public sealed class PnrExecutionGateService : IPnrExecutionGateService
{
    private readonly IPnrGoLiveStateStore _state;
    private readonly IConfiguration _configuration;

    public PnrExecutionGateService(IPnrGoLiveStateStore state, IConfiguration configuration)
    {
        _state = state;
        _configuration = configuration;
    }

    public PnrGoLiveStatus GetStatus() => new()
    {
        State = _state.IsGoLiveArmed ? PnrGoLiveState.Armed : PnrGoLiveState.NotArmed,
        ArmedAtUtc = _state.GoLiveArmedAtUtc,
        ArmedBy = _state.GoLiveArmedBy,
        KillSwitchArmed = _state.IsKillSwitchArmed,
        KillSwitchArmedAtUtc = _state.KillSwitchArmedAtUtc,
        AuthoritativeTopics = PnrTopicRegistry.AllTopics
    };

    public PnrExecutionGateResult Evaluate(PnrDomain domain, bool hasExplicitApproval, bool hasVerification = false)
    {
        if (_state.IsKillSwitchArmed)
            return Deny(domain, "GLOBAL KILL-SWITCH ARMED [byte 0x97] all ExecutionAgents HALT");

        if (!_state.IsGoLiveArmed)
            return Deny(domain, "GO-LIVE NOT ARMED [byte 0x97] execution corridors locked");

        return domain switch
        {
            PnrDomain.Payment when !hasExplicitApproval =>
                Deny(domain, "PAYMENTS ZERO TRUST [byte 0x97] explicit approval required for every payment"),
            PnrDomain.Release when !hasExplicitApproval =>
                Deny(domain, "RELEASES [byte 0x97] approval mandatory"),
            PnrDomain.Release when !hasVerification =>
                Deny(domain, "RELEASES [byte 0x97] verification mandatory"),
            PnrDomain.Dev when RequiresDevApproval() && !hasExplicitApproval =>
                Deny(domain, "DEV [byte 0x97] approval required for code/infra changes"),
            _ => new PnrExecutionGateResult { Allowed = true, Domain = domain, Reason = "Corridor allows execution" }
        };
    }

    private static PnrExecutionGateResult Deny(PnrDomain domain, string reason) => new()
    {
        Allowed = false,
        Domain = domain,
        Reason = reason
    };

    private bool RequiresDevApproval() =>
        _configuration.GetValue("PnrControlPlane:DomainGates:Dev:RequireApproval", true);
}
