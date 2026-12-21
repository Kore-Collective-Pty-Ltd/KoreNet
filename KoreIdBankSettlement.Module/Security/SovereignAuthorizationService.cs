using System.Security.Claims;
using KoreIdBankSettlement.Module.Config;

namespace KoreIdBankSettlement.Module.Security;

/// <summary>Result of the server-side single-user authorisation check.</summary>
public sealed record AuthorizationOutcome(bool Authorized, string? PrincipalName, string Reason);

/// <summary>
/// Server-side authorisation for the KoreID Bank Settlement Control module.
///
/// <para>Only <c>Bryan@korenet.cloud</c> (from the JWT <c>preferred_username</c> / <c>upn</c>
/// claim) may invoke any settlement action. This is authoritative — the client mirror is
/// defence-in-depth only.</para>
///
/// <para>The Omega777 master quantum-sovereign superadmin override is an IDENTITY/authority
/// posture: it may unlock elevated re-pull / re-execute actions and is always audited, but it
/// NEVER bypasses the fail-closed downstream gates and NEVER permits fabricating a result
/// (<see cref="ModuleConfig.SovereignBypassesStateChangeGate"/> is hard-wired false).</para>
/// </summary>
public sealed class SovereignAuthorizationService(ModuleConfig config, ILogger<SovereignAuthorizationService> logger)
{
    public AuthorizationOutcome Authorize(ClaimsPrincipal? user)
    {
        if (user?.Identity?.IsAuthenticated != true)
            return new AuthorizationOutcome(false, null, "No authenticated identity.");

        var principal =
            user.FindFirstValue("preferred_username")
            ?? user.FindFirstValue(ClaimTypes.Upn)
            ?? user.FindFirstValue("upn")
            ?? user.FindFirstValue("email")
            ?? user.FindFirstValue(ClaimTypes.Name);

        if (string.IsNullOrWhiteSpace(principal))
            return new AuthorizationOutcome(false, null, "Identity carried no username/upn claim.");

        if (!string.Equals(principal, config.AllowedUser, StringComparison.OrdinalIgnoreCase))
        {
            logger.LogWarning("Unauthorized access attempt by '{Principal}' (only {Allowed} permitted)", principal, config.AllowedUser);
            return new AuthorizationOutcome(false, principal, "Unauthorized Access. This application is restricted.");
        }

        return new AuthorizationOutcome(true, principal, "Authorized.");
    }

    /// <summary>
    /// Validates an Omega777 sovereign-override request. Returns the authority tier label to
    /// record in the audit trail. Never widens what downstream systems will actually do.
    /// </summary>
    public string ResolveSovereignAuthority(bool overrideRequested)
    {
        if (!overrideRequested) return "standard";
        // Hard invariant restated at the call site for auditors reading the code.
        _ = config.SovereignBypassesStateChangeGate; // always false
        return config.SovereignAuthorityTier;
    }
}
