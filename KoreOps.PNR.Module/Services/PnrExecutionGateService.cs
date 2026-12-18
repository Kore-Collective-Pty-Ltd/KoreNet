using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Domain execution gates per Section 7. FAIL-CLOSED when not armed or kill-switch active.
/// </summary>
public interface IPnrExecutionGateService
{
    PnrExecutionGateResult Evaluate(PnrDomain domain, bool hasExplicitApproval, bool hasVerification = false);
    Task<PnrGoLiveStatus> GetStatusAsync(CancellationToken ct = default);
}

public sealed class PnrExecutionGateService : IPnrExecutionGateService
{
    private readonly IPnrGoLiveStateStore _state;
    private readonly IConfiguration _configuration;
    private readonly IPnrCrmGoLiveAnchoringClient? _crm;
    private readonly IPnrShadowAttestationValidator? _shadowValidator;
    private readonly IPnrOracleProofSource? _oracleProof;

    public PnrExecutionGateService(
        IPnrGoLiveStateStore state,
        IConfiguration configuration,
        IPnrCrmGoLiveAnchoringClient? crm = null,
        IPnrShadowAttestationValidator? shadowValidator = null,
        IPnrOracleProofSource? oracleProof = null)
    {
        _state = state;
        _configuration = configuration;
        _crm = crm;
        _shadowValidator = shadowValidator;
        _oracleProof = oracleProof;
    }

    public async Task<PnrGoLiveStatus> GetStatusAsync(CancellationToken ct = default)
    {
        var crmAnchored = false;
        string? crmStatus = null;
        DateTime? crmAnchoredAt = null;

        if (_crm is { IsConfigured: true })
        {
            var anchored = await _crm.GetStatusAsync(ct);
            if (anchored is not null)
            {
                crmStatus = anchored.Status;
                crmAnchoredAt = anchored.UpdatedAtUtc;
                crmAnchored = IsCrmStatusConsistent(anchored.Status);
            }
        }

        var shadowValid = false;
        IReadOnlyList<string> shadowFailures = Array.Empty<string>();
        if (_shadowValidator is not null)
        {
            var shadow = await _shadowValidator.ValidateAsync(ct);
            shadowValid = shadow.IsValid;
            shadowFailures = shadow.Failures;
        }

        var oracleAttached = false;
        string? oracleDetail = null;
        if (_oracleProof is not null)
        {
            var proof = await _oracleProof.GetStatusAsync(ct);
            oracleAttached = proof.ProofAttached;
            oracleDetail = proof.Detail;
        }

        return new PnrGoLiveStatus
        {
            State = _state.IsGoLiveArmed ? PnrGoLiveState.Armed : PnrGoLiveState.NotArmed,
            ArmedAtUtc = _state.GoLiveArmedAtUtc,
            ArmedBy = _state.GoLiveArmedBy,
            KillSwitchArmed = _state.IsKillSwitchArmed,
            KillSwitchArmedAtUtc = _state.KillSwitchArmedAtUtc,
            AuthoritativeTopics = PnrTopicRegistry.AllTopics,
            CrmAnchored = crmAnchored,
            CrmAnchoredStatus = crmStatus,
            CrmAnchoredAtUtc = crmAnchoredAt,
            OracleProofAttached = oracleAttached,
            OracleProofDetail = oracleDetail,
            ShadowAttestationValid = shadowValid,
            ShadowAttestationFailures = shadowFailures
        };
    }

    /// <summary>
    /// CRM anchor is consistent when the recorded CRM status matches the live
    /// PNR latch: ARMED while armed, KILL_SWITCHED while the kill-switch is
    /// armed, and a cleared state (DISARMED/REVOKED/KILL_REVOKED) otherwise.
    /// Any other value means CRM and PNR disagree — fail closed.
    /// </summary>
    private bool IsCrmStatusConsistent(string crmStatus)
    {
        if (_state.IsKillSwitchArmed)
        {
            return string.Equals(crmStatus, "KILL_SWITCHED", StringComparison.OrdinalIgnoreCase);
        }

        if (_state.IsGoLiveArmed)
        {
            return string.Equals(crmStatus, "ARMED", StringComparison.OrdinalIgnoreCase);
        }

        return crmStatus.Equals("DISARMED", StringComparison.OrdinalIgnoreCase)
            || crmStatus.Equals("REVOKED", StringComparison.OrdinalIgnoreCase)
            || crmStatus.Equals("KILL_REVOKED", StringComparison.OrdinalIgnoreCase);
    }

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
