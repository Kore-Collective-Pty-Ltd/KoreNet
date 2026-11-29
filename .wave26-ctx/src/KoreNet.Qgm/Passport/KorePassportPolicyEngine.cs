using System.Collections.Concurrent;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;
using KoreNet.Qgm.Identity;

namespace KoreNet.Qgm.Passport;

/// <summary>An access request against a KoreID's facets (spec §4 question set).</summary>
public sealed record KorePassportAccessRequest
{
    public required string ObserverKoreId { get; init; }
    public required ObserverClass ObserverType { get; init; }
    public required string SubjectKoreId { get; init; }
    public IReadOnlySet<KoreIdFacetType> RequestedFacets { get; init; } = new HashSet<KoreIdFacetType>();
    public required string Purpose { get; init; }
    public string? MandateId { get; init; }
    public string? DelegationId { get; init; }
    public string? Jurisdiction { get; init; }
    public string? RequestedProcessingLocation { get; init; }
    public string? TenantId { get; init; }
    public string? InstitutionId { get; init; }
}

/// <summary>The policy decision. Never more than the minimum required facets.</summary>
public sealed record KorePassportDisclosureDecision
{
    public required bool Granted { get; init; }
    public required string DecisionId { get; init; }
    public required string SubjectKoreId { get; init; }
    public required string ObserverKoreId { get; init; }
    public IReadOnlyList<KoreIdFacet> DisclosedFacets { get; init; } = Array.Empty<KoreIdFacet>();
    public IReadOnlyList<KoreIdFacetType> DeniedFacetTypes { get; init; } = Array.Empty<KoreIdFacetType>();
    public string? DenialReason { get; init; }
    public string? ProcessingLocation { get; init; }
    public TimeSpan? Retention { get; init; }
    public string? EvidenceRef { get; init; }
    public DateTimeOffset DecidedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Spec §4–§5 — the disclosure and contextual identity-governance layer.
/// Default posture is DENY + MINIMUM DISCLOSURE: an observer gets exactly the
/// facets its mandate, trust relationship, jurisdiction and purpose permit — and
/// nothing else. Never ALLOW + FILTER LATER.
/// </summary>
public interface IKorePassportPolicyEngine
{
    Task<KorePassportDisclosureDecision> EvaluateAccessAsync(
        KorePassportAccessRequest request, string correlationId, CancellationToken ct = default);
    IReadOnlyList<KorePassportDisclosureDecision> AccessEvidence { get; }
}

public sealed class KorePassportPolicyEngine : IKorePassportPolicyEngine
{
    private readonly KsscpRegistries _registries;
    private readonly IKoreIdFacetRegistry _facets;
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentBag<KorePassportDisclosureDecision> _evidence = new();

    /// <summary>Facet types that are always disclosable to any authenticated observer.</summary>
    private static readonly ISet<KoreIdFacetType> PublicFacets = new HashSet<KoreIdFacetType>
    {
        KoreIdFacetType.Bic, KoreIdFacetType.Lei, KoreIdFacetType.CorrelationId, KoreIdFacetType.ScopedAlias
    };

    /// <summary>Default retention ceiling for disclosed facet data.</summary>
    private static readonly TimeSpan DefaultRetention = TimeSpan.FromDays(30);

    public KorePassportPolicyEngine(
        KsscpRegistries registries,
        IKoreIdFacetRegistry facets,
        IKoreEntanglementFabric entanglements,
        IKsscpEventSink events)
    {
        _registries = registries;
        _facets = facets;
        _entanglements = entanglements;
        _events = events;
    }

    public IReadOnlyList<KorePassportDisclosureDecision> AccessEvidence => _evidence.ToArray();

    public async Task<KorePassportDisclosureDecision> EvaluateAccessAsync(
        KorePassportAccessRequest request, string correlationId, CancellationToken ct = default)
    {
        var decisionId = $"KPD-{Guid.NewGuid():N}"[..24];
        await Emit(QgmKrptEvents.PassportAccessRequested, correlationId,
            ("decisionId", decisionId), ("observer", request.ObserverKoreId),
            ("subject", request.SubjectKoreId), ("purpose", request.Purpose));

        // ResolveObserver + ValidateMandate + ValidateJurisdiction + ValidateTrust.
        var denial = await ValidateAccessAsync(request, ct);
        if (denial is not null)
        {
            var denied = new KorePassportDisclosureDecision
            {
                Granted = false,
                DecisionId = decisionId,
                SubjectKoreId = request.SubjectKoreId,
                ObserverKoreId = request.ObserverKoreId,
                DenialReason = denial,
                DeniedFacetTypes = request.RequestedFacets.ToArray()
            };
            _evidence.Add(denied);
            await Emit(QgmKrptEvents.PassportAccessDenied, correlationId,
                ("decisionId", decisionId), ("reason", denial));
            return denied;
        }

        // ResolveAllowedFacets + ResolveDataMinimisation.
        var subjectFacets = await _facets.FacetsForAsync(request.SubjectKoreId, ct);
        var ent = await _entanglements.FindBetweenAsync(
            request.ObserverKoreId, request.SubjectKoreId, ct);
        var entAllowed = ent?.AllowedFacets ?? new HashSet<KoreIdFacetType>();

        var disclosed = new List<KoreIdFacet>();
        var deniedTypes = new List<KoreIdFacetType>();
        var now = DateTimeOffset.UtcNow;
        foreach (var facetType in request.RequestedFacets)
        {
            var facet = subjectFacets.FirstOrDefault(
                f => f.FacetType == facetType && f.IsEffective(now));
            if (facet is null) { deniedTypes.Add(facetType); continue; }
            if (!IsFacetDisclosable(facet, request, entAllowed)) { deniedTypes.Add(facetType); continue; }
            disclosed.Add(facet);
        }

        var decision = new KorePassportDisclosureDecision
        {
            Granted = disclosed.Count > 0 || request.RequestedFacets.Count == 0,
            DecisionId = decisionId,
            SubjectKoreId = request.SubjectKoreId,
            ObserverKoreId = request.ObserverKoreId,
            DisclosedFacets = disclosed,
            DeniedFacetTypes = deniedTypes,
            DenialReason = disclosed.Count == 0 && request.RequestedFacets.Count > 0
                ? "no-facets-permitted" : null,
            // ResolveProcessingLocation: processing stays in the subject's jurisdiction
            // unless the mandate's jurisdiction explicitly governs the observer.
            ProcessingLocation = request.Jurisdiction,
            Retention = DefaultRetention,
            EvidenceRef = decisionId
        };
        _evidence.Add(decision);

        await Emit(decision.Granted ? QgmKrptEvents.PassportAccessGranted
            : QgmKrptEvents.PassportAccessDenied, correlationId,
            ("decisionId", decisionId), ("disclosed", disclosed.Count.ToString()),
            ("denied", deniedTypes.Count.ToString()));
        if (disclosed.Count > 0)
            await Emit(QgmKrptEvents.PassportDisclosurePerformed, correlationId,
                ("decisionId", decisionId), ("subject", request.SubjectKoreId));
        return decision;
    }

    /// <summary>
    /// Fail-closed validation: mandate must exist, be effective, cover the purpose
    /// scope, match jurisdiction, and either the mandate grants trust or an active
    /// entanglement authorises observation.
    /// </summary>
    private async Task<string?> ValidateAccessAsync(KorePassportAccessRequest request, CancellationToken ct)
    {
        if (request.ObserverType == ObserverClass.Unknown)
            return "unknown-observer";

        if (request.MandateId is null)
            return "no-mandate";

        var mandate = await _registries.Mandate.GetAsync(request.MandateId, ct);
        if (mandate is null)
            return "mandate-not-found";
        if (!mandate.IsEffective(DateTimeOffset.UtcNow))
            return "mandate-not-effective";
        if (!mandate.CoversScope(request.Purpose)
            && !mandate.CoversScope("*"))
            return "purpose-not-covered-by-mandate";
        if (request.Jurisdiction is not null
            && !string.Equals(mandate.Jurisdiction, request.Jurisdiction, StringComparison.OrdinalIgnoreCase)
            && !string.Equals(mandate.Jurisdiction, "*", StringComparison.Ordinal))
            return "jurisdiction-mismatch";

        // Trust: either an active entanglement authorises the observer, or the
        // mandate is granted to the observer/institution directly.
        var ent = await _entanglements.FindBetweenAsync(
            request.ObserverKoreId, request.SubjectKoreId, ct);
        var entAuthorises = ent is not null && ent.IsEffective(DateTimeOffset.UtcNow)
            && ent.RelationshipType is EntanglementRelationshipType.MayObserve
                or EntanglementRelationshipType.MayDiscloseTo
                or EntanglementRelationshipType.MayAccessLedger
                or EntanglementRelationshipType.MayAccessNostro;
        var mandateDirect = string.Equals(mandate.GrantedTo, request.ObserverKoreId, StringComparison.Ordinal)
            || string.Equals(mandate.GrantedTo, request.InstitutionId, StringComparison.Ordinal)
            || string.Equals(mandate.GrantedTo, "*", StringComparison.Ordinal);
        if (!entAuthorises && !mandateDirect)
            return "no-trust-relationship";

        return null;
    }

    private static bool IsFacetDisclosable(
        KoreIdFacet facet, KorePassportAccessRequest request, IReadOnlySet<KoreIdFacetType> entAllowed)
    {
        if (PublicFacets.Contains(facet.FacetType))
            return true;
        return facet.Visibility switch
        {
            FacetVisibility.Public => true,
            FacetVisibility.Ecosystem => true, // mandate already validated
            FacetVisibility.Tenant => request.TenantId is not null
                && string.Equals(request.TenantId, facet.Authority, StringComparison.Ordinal),
            FacetVisibility.MandatedObservers => entAllowed.Contains(facet.FacetType),
            FacetVisibility.InstitutionalOnly =>
                string.Equals(request.InstitutionId, facet.Issuer, StringComparison.Ordinal),
            _ => false
        };
    }

    private ValueTask Emit(string type, string correlationId, params (string Key, string Value)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = type,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Key, a => a.Value)
        });
}
