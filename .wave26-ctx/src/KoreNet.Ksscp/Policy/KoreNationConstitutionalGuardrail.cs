using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Policy;

/// <summary>
/// Spec §2 — the KoreNation constitutional guardrail. Every KSSCP policy, mandate,
/// delegation, settlement policy, treasury policy, node policy and trust relationship
/// is evaluated against it. No policy may deploy where it violates a guardrail.
/// </summary>
public interface IKoreNationConstitutionalGuardrail
{
    Task<GuardrailVerdict> ValidateSovereigntyPreservationAsync(PolicyEvaluationRequest request, CancellationToken ct = default);
    Task<GuardrailVerdict> ValidateNationalAuthorityBoundaryAsync(PolicyEvaluationRequest request, CancellationToken ct = default);
    Task<GuardrailVerdict> ValidateKingdomAuthorityBoundaryAsync(PolicyEvaluationRequest request, CancellationToken ct = default);
    Task<GuardrailVerdict> ValidatePeopleInterestSafeguardAsync(PolicyEvaluationRequest request, PeopleInterestContext context, CancellationToken ct = default);
    Task<GuardrailVerdict> ValidateInstitutionalAutonomyAsync(PolicyEvaluationRequest request, CancellationToken ct = default);
    Task<GuardrailVerdict> ValidateDelegatedAuthorityAsync(PolicyEvaluationRequest request, CancellationToken ct = default);
    GuardrailVerdict ValidateNonCurrencyIssuance(PolicyEvaluationRequest request);
    GuardrailVerdict ValidateNonOverride(PolicyEvaluationRequest request);
    GuardrailVerdict ValidateNeutrality(PolicyEvaluationRequest request);

    /// <summary>Full evaluation. Emits KRPT.CONSTITUTION.POLICY_VALIDATED or POLICY_REJECTED.</summary>
    Task<GuardrailVerdict> EvaluateAsync(
        PolicyEvaluationRequest request,
        PeopleInterestContext? peopleContext = null,
        CancellationToken ct = default);
}

public sealed class KoreNationConstitutionalGuardrail : IKoreNationConstitutionalGuardrail
{
    private readonly KsscpRegistries _registries;
    private readonly IPeopleInterestSafeguard _peopleSafeguard;
    private readonly ISovereignNonOverridePolicy _nonOverride;
    private readonly IKsscpEventSink _events;

    public KoreNationConstitutionalGuardrail(
        KsscpRegistries registries,
        IPeopleInterestSafeguard peopleSafeguard,
        ISovereignNonOverridePolicy nonOverride,
        IKsscpEventSink events)
    {
        _registries = registries;
        _peopleSafeguard = peopleSafeguard;
        _nonOverride = nonOverride;
        _events = events;
    }

    public async Task<GuardrailVerdict> ValidateSovereigntyPreservationAsync(
        PolicyEvaluationRequest request, CancellationToken ct = default)
    {
        // KoreNation/KSSCP may never assert sovereignty over a participant.
        if (request.RequestedBy is "KORENATION" or "KSSCP" &&
            request.RequestedPowers.Any(p => p.StartsWith("sovereign:", StringComparison.OrdinalIgnoreCase)))
        {
            return GuardrailVerdict.Deny(DenialCodes.SovereigntyBoundary,
                "KoreNation/KSSCP cannot exercise sovereign powers; sovereignty is preserved for participants");
        }
        return GuardrailVerdict.Allow();
    }

    public async Task<GuardrailVerdict> ValidateNationalAuthorityBoundaryAsync(
        PolicyEvaluationRequest request, CancellationToken ct = default)
    {
        if (request.TargetCountryId is null)
            return GuardrailVerdict.Allow();

        var boundary = await _registries.Country.GetAsync(request.TargetCountryId, ct);
        if (boundary is null)
        {
            // No registered boundary → no delegated powers known → fail closed.
            if (request.RequestedPowers.Count > 0)
                return GuardrailVerdict.Deny(DenialCodes.NationalAuthorityBoundary,
                    $"Country {request.TargetCountryId} has no registered sovereignty boundary; no powers may be assumed");
            return GuardrailVerdict.Allow();
        }

        var violations = new List<GuardrailViolation>();
        foreach (var power in request.RequestedPowers)
        {
            if (boundary.ReservedPowers.Contains(power) || boundary.NonDelegatedPowers.Contains(power))
                violations.Add(new GuardrailViolation
                {
                    Code = DenialCodes.SovereigntyBoundary,
                    Detail = $"Power '{power}' is reserved/non-delegated by {boundary.CountryId}"
                });
            else if (!boundary.DelegatedPowers.Contains(power))
                violations.Add(new GuardrailViolation
                {
                    Code = DenialCodes.NationalAuthorityBoundary,
                    Detail = $"Power '{power}' is not delegated by {boundary.CountryId}; authority is delegated, never assumed"
                });
        }

        if (violations.Count > 0)
        {
            await EmitAsync(KrptEvents.SovereigntyBoundaryViolation, request, ct,
                ("countryId", request.TargetCountryId));
            return GuardrailVerdict.Deny(violations);
        }

        await EmitAsync(KrptEvents.SovereigntyBoundaryValidated, request, ct,
            ("countryId", request.TargetCountryId));
        return GuardrailVerdict.Allow();
    }

    public Task<GuardrailVerdict> ValidateKingdomAuthorityBoundaryAsync(
        PolicyEvaluationRequest request, CancellationToken ct = default)
    {
        return ValidateKingdomAsync(request, ct);
    }

    private async Task<GuardrailVerdict> ValidateKingdomAsync(
        PolicyEvaluationRequest request, CancellationToken ct)
    {
        if (request.TargetKingdomId is null)
            return GuardrailVerdict.Allow();

        var boundary = await _registries.Kingdom.GetAsync(request.TargetKingdomId, ct);
        if (boundary is null)
        {
            if (request.RequestedFunctions.Count > 0)
                return GuardrailVerdict.Deny(DenialCodes.KingdomAuthorityBoundary,
                    $"Kingdom {request.TargetKingdomId} has no registered authority boundary; no functions may be assumed");
            return GuardrailVerdict.Allow();
        }

        var violations = new List<GuardrailViolation>();
        foreach (var function in request.RequestedFunctions)
        {
            if (boundary.ProtectedFunctions.Contains(function))
                violations.Add(new GuardrailViolation
                {
                    Code = DenialCodes.KingdomAuthorityBoundary,
                    Detail = $"Function '{function}' is protected by kingdom {boundary.KingdomId} and cannot be overridden"
                });
            else if (!boundary.DelegatedFunctions.Contains(function))
                violations.Add(new GuardrailViolation
                {
                    Code = DenialCodes.KingdomAuthorityBoundary,
                    Detail = $"Function '{function}' is not delegated by kingdom {boundary.KingdomId}"
                });
        }

        return violations.Count > 0 ? GuardrailVerdict.Deny(violations) : GuardrailVerdict.Allow();
    }

    public Task<GuardrailVerdict> ValidatePeopleInterestSafeguardAsync(
        PolicyEvaluationRequest request, PeopleInterestContext context, CancellationToken ct = default)
    {
        var assessment = _peopleSafeguard.Evaluate(context);
        if (!assessment.Passed)
        {
            return Task.FromResult(GuardrailVerdict.Deny(
                assessment.Violated.Select(p => new GuardrailViolation
                {
                    Code = DenialCodes.PeopleInterest,
                    Detail = $"Policy violates people's-interest principle: {p}"
                })));
        }
        return Task.FromResult(GuardrailVerdict.Allow());
    }

    public Task<GuardrailVerdict> ValidateInstitutionalAutonomyAsync(
        PolicyEvaluationRequest request, CancellationToken ct = default)
    {
        if (request.CompelsInstitution)
        {
            return Task.FromResult(GuardrailVerdict.Deny(DenialCodes.InstitutionalAutonomy,
                "Policy compels an institution to act — institutional autonomy is preserved and compulsion requires the institution's own lawful authority"));
        }
        return Task.FromResult(GuardrailVerdict.Allow());
    }

    public async Task<GuardrailVerdict> ValidateDelegatedAuthorityAsync(
        PolicyEvaluationRequest request, CancellationToken ct = default)
    {
        if (request.RequestedOperations.Count == 0)
            return GuardrailVerdict.Allow();

        if (request.DelegationId is null || request.MandateId is null)
        {
            return GuardrailVerdict.Deny(DenialCodes.UndelegatedAuthority,
                "Policy requests operations without an explicit mandate and delegation");
        }

        var now = DateTimeOffset.UtcNow;
        var mandate = await _registries.Mandate.GetAsync(request.MandateId, ct);
        if (mandate is null || !mandate.IsEffective(now))
            return GuardrailVerdict.Deny(DenialCodes.UndelegatedAuthority,
                $"Mandate {request.MandateId} is absent, revoked or expired");

        var delegation = await _registries.Delegation.GetAsync(request.DelegationId, ct);
        if (delegation is null || !delegation.IsEffective(now))
            return GuardrailVerdict.Deny(DenialCodes.UndelegatedAuthority,
                $"Delegation {request.DelegationId} is absent, revoked or expired");

        if (!string.Equals(delegation.MandateId, request.MandateId, StringComparison.OrdinalIgnoreCase))
            return GuardrailVerdict.Deny(DenialCodes.UndelegatedAuthority,
                $"Delegation {delegation.DelegationId} does not descend from mandate {request.MandateId}");

        var uncovered = request.RequestedOperations
            .Where(op => !delegation.Operations.Contains(op))
            .ToArray();
        if (uncovered.Length > 0)
            return GuardrailVerdict.Deny(DenialCodes.UndelegatedAuthority,
                $"Operations not covered by delegation {delegation.DelegationId}: {string.Join(", ", uncovered)}");

        return GuardrailVerdict.Allow();
    }

    public GuardrailVerdict ValidateNonCurrencyIssuance(PolicyEvaluationRequest request)
    {
        if (!(request.ClaimsLegalTender || request.ClaimsSovereignCurrency || request.ClaimsCentralBankAuthority))
            return GuardrailVerdict.Allow();

        // Spec §4 — only a lawful competent authority may confer currency status, and only
        // via an explicit delegated function covering it.
        if (request.HasCompetentCurrencyDelegation)
            return GuardrailVerdict.Allow();

        return GuardrailVerdict.Deny(DenialCodes.NoSovereignCurrencyAuthority,
            "An ecosystem instrument may not be labelled sovereign currency or legal tender absent a lawful competent-authority designation");
    }

    public GuardrailVerdict ValidateNonOverride(PolicyEvaluationRequest request)
    {
        if (!request.ClaimsOverrideOfHigherAuthority)
            return GuardrailVerdict.Allow();

        var verdict = _nonOverride.Evaluate(
            AuthorityPrecedence.KsscpInfrastructurePolicy,
            AuthorityPrecedence.ApplicableLaw,
            hasValidDelegation: false);
        return verdict;
    }

    public GuardrailVerdict ValidateNeutrality(PolicyEvaluationRequest request)
    {
        if (request.FavoursOneParty && request.RequestedBy is "KORENATION" or "KSSCP")
        {
            return GuardrailVerdict.Deny(DenialCodes.NonNeutrality,
                "KoreNation/KSSCP infrastructure may not advantage one party over another without an explicit mandate — neutrality is constitutional");
        }
        return GuardrailVerdict.Allow();
    }

    public async Task<GuardrailVerdict> EvaluateAsync(
        PolicyEvaluationRequest request,
        PeopleInterestContext? peopleContext = null,
        CancellationToken ct = default)
    {
        var violations = new List<GuardrailViolation>();

        void Collect(GuardrailVerdict v) { if (!v.Allowed) violations.AddRange(v.Violations); }
        async Task CollectAsync(Task<GuardrailVerdict> v) => Collect(await v);

        await CollectAsync(ValidateSovereigntyPreservationAsync(request, ct));
        await CollectAsync(ValidateNationalAuthorityBoundaryAsync(request, ct));
        await CollectAsync(ValidateKingdomAuthorityBoundaryAsync(request, ct));
        if (peopleContext is not null)
            await CollectAsync(ValidatePeopleInterestSafeguardAsync(request, peopleContext, ct));
        await CollectAsync(ValidateInstitutionalAutonomyAsync(request, ct));
        await CollectAsync(ValidateDelegatedAuthorityAsync(request, ct));
        Collect(ValidateNonCurrencyIssuance(request));
        Collect(ValidateNonOverride(request));
        Collect(ValidateNeutrality(request));

        var allowed = violations.Count == 0;
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = allowed ? KrptEvents.ConstitutionPolicyValidated : KrptEvents.ConstitutionPolicyRejected,
            CorrelationId = request.CorrelationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["policyId"] = request.PolicyId,
                ["policyKind"] = request.PolicyKind,
                ["requestedBy"] = request.RequestedBy,
                ["verdict"] = allowed ? "ALLOWED" : "DENIED",
                ["violations"] = string.Join(";", violations.Select(v => v.Code))
            }
        }, ct);

        return allowed ? GuardrailVerdict.Allow() : GuardrailVerdict.Deny(violations);
    }

    private Task EmitAsync(string eventType, PolicyEvaluationRequest request,
        CancellationToken ct, params (string, string?)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = eventType,
            CorrelationId = request.CorrelationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs
                .Where(a => a.Item2 is not null)
                .ToDictionary(a => a.Item1, a => a.Item2!)
                .Append(new("policyId", request.PolicyId))
                .ToDictionary(x => x.Key, x => x.Value)
        }, ct).AsTask();
}
