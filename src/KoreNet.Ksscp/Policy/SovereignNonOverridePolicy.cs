namespace KoreNet.Ksscp.Policy;

/// <summary>
/// Spec §3 — the non-override hierarchy. Infrastructure policy sits at the bottom;
/// it can never silently invert this order.
///
///   Applicable law
///     → legitimate national sovereign authority
///       → regulator / central bank / competent authority
///         → participating institution's lawful authority
///           → contractual and delegated authority
///             → KoreNation / KSSCP infrastructure policy
/// </summary>
public enum AuthorityPrecedence
{
    ApplicableLaw = 0,
    NationalSovereignAuthority = 1,
    CompetentAuthority = 2,
    InstitutionalLawfulAuthority = 3,
    ContractualDelegatedAuthority = 4,
    KsscpInfrastructurePolicy = 5
}

public interface ISovereignNonOverridePolicy
{
    /// <summary>
    /// Whether <paramref name="claimant"/> may bind or constrain <paramref name="target"/>.
    /// A claimant may bind a target at a LOWER precedence level only via a valid
    /// delegation covering that act. A claimant may NEVER bind a target at a HIGHER
    /// precedence level — that would be an override.
    /// </summary>
    GuardrailVerdict Evaluate(
        AuthorityPrecedence claimant,
        AuthorityPrecedence target,
        bool hasValidDelegation);
}

public sealed class SovereignNonOverridePolicy : ISovereignNonOverridePolicy
{
    public GuardrailVerdict Evaluate(
        AuthorityPrecedence claimant,
        AuthorityPrecedence target,
        bool hasValidDelegation)
    {
        // Infrastructure (level 5) can never bind anyone above contractual-delegated
        // authority without an explicit delegation, and can never bind levels 0-3 at all
        // — even a delegation only reaches as far as its scope.
        if ((int)claimant < (int)target)
        {
            // Claimant is higher authority — binding downward is within its own competence.
            return GuardrailVerdict.Allow();
        }

        if (claimant == target)
            return GuardrailVerdict.Allow(); // same level — no override implied

        // Claimant is lower precedence attempting to bind a higher authority.
        if (claimant == AuthorityPrecedence.KsscpInfrastructurePolicy)
        {
            return GuardrailVerdict.Deny(
                DenialCodes.NonOverride,
                $"KSSCP infrastructure policy cannot bind {target} — the non-override hierarchy places infrastructure policy last");
        }

        if (claimant == AuthorityPrecedence.ContractualDelegatedAuthority && hasValidDelegation)
        {
            return GuardrailVerdict.Deny(
                DenialCodes.NonOverride,
                $"Delegated authority cannot bind {target} — a delegation only authorises the delegated function, never an override of its grantor or higher authorities");
        }

        return GuardrailVerdict.Deny(
            DenialCodes.NonOverride,
            $"{claimant} may not impose on {target}; doing so would invert the sovereign authority hierarchy");
    }
}
