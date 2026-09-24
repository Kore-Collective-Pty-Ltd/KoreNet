using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Validates Section 8 shadow attestation prerequisites before sovereign GO-LIVE arming.
/// FAIL-CLOSED unless all criteria pass or explicit config override for drill environments.
/// </summary>
public interface IPnrShadowAttestationValidator
{
    Task<PnrShadowAttestationResult> ValidateAsync(CancellationToken ct = default);
}

public sealed class PnrShadowAttestationValidator : IPnrShadowAttestationValidator
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrShadowAttestationValidator> _logger;

    public PnrShadowAttestationValidator(IConfiguration configuration, ILogger<PnrShadowAttestationValidator> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public Task<PnrShadowAttestationResult> ValidateAsync(CancellationToken ct = default)
    {
        var failures = new List<string>();
        var section = _configuration.GetSection("PnrControlPlane:ShadowAttestation");

        if (section.GetValue<bool>("BypassForDrillOnly"))
        {
            _logger.LogWarning("PNR shadow attestation BYPASSED  drill-only configuration");
            return Task.FromResult(new PnrShadowAttestationResult { IsValid = true, Failures = failures });
        }

        if (!section.GetValue<bool>("Completed", false))
            failures.Add("Shadow Mode not completed");

        if (section.GetValue<int>("TeamsVisibilityPercent", 0) < 100)
            failures.Add("Teams visibility below 100%");

        if (section.GetValue<int>("CrmAnchoringPercent", 0) < 100)
            failures.Add("CRM anchoring below 100%");

        if (section.GetValue<int>("SilentApprovals", 0) != 0)
            failures.Add("Silent approvals detected (must be 0)");

        if (section.GetValue<int>("UnapprovedPayments", 0) != 0)
            failures.Add("Unapproved payments detected (must be 0)");

        if (section.GetValue<int>("UnverifiedReleases", 0) != 0)
            failures.Add("Unverified releases detected (must be 0)");

        var isValid = failures.Count == 0;
        if (!isValid)
            _logger.LogError("PNR shadow attestation FAILED: {Failures}", string.Join("; ", failures));

        return Task.FromResult(new PnrShadowAttestationResult
        {
            IsValid = isValid,
            Failures = failures
        });
    }
}
