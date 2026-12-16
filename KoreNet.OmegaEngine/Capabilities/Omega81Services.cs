using KoreNet.OmegaEngine.EndState;

namespace KoreNet.OmegaEngine.Capabilities;

// These services assess supplied data only. They do not authenticate a bank,
// approve a facility, create a lien, move funds, or issue a release certificate.
internal static class Omega81Checks
{
    internal static bool Ref(string? value) => !string.IsNullOrWhiteSpace(value);
    internal static bool Currency(string? value) => value is { Length: 3 } &&
        value.All(c => c >= 'A' && c <= 'Z');
    internal static OmegaCapabilityProbe Probe(string id, params (string Name, bool Pass)[] checks)
    {
        var metrics = checks.ToDictionary(x => x.Name, x => x.Pass.ToString());
        var findings = checks.Where(x => !x.Pass).Select(x => x.Name).ToArray();
        return new(id, findings.Length == 0, metrics, findings,
            OmegaProbeDigest.Of(metrics.Select(x => x.Key + "=" + x.Value)));
    }
}

public sealed class OmegaSupremeService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A18", "OmegaSupreme",
        "Dependency closure and governed convergence planning", ["OMEGA-A15", "OMEGA-A14"],
        new Dictionary<string, string> { ["supreme.v1"] = "read-only dependency plan" });
    public sealed record Plan(IReadOnlyList<string> Ordered, IReadOnlyList<string> Findings);
    public Plan Assess(string target, IReadOnlyDictionary<string, IReadOnlyList<string>> graph,
        IReadOnlySet<string> independentlyVerified)
    {
        var ordered = new List<string>();
        var findings = new SortedSet<string>(StringComparer.Ordinal);
        var active = new HashSet<string>(StringComparer.Ordinal);
        var visited = new HashSet<string>(StringComparer.Ordinal);
        void Visit(string id)
        {
            if (visited.Contains(id)) return;
            if (!active.Add(id)) { findings.Add("cycle:" + id); return; }
            if (!graph.TryGetValue(id, out var dependencies))
                findings.Add("unknown:" + id);
            else
                foreach (var dependency in dependencies.OrderBy(x => x, StringComparer.Ordinal))
                    Visit(dependency);
            active.Remove(id);
            visited.Add(id);
            if (!independentlyVerified.Contains(id)) findings.Add("unverified:" + id);
            ordered.Add(id);
        }
        Visit(target);
        return new(ordered, findings.ToArray());
    }
    public Plan AssessCanonical(string target, IReadOnlySet<string> independentlyVerified) =>
        Assess(target, OmegaCapabilityCatalogue.All().ToDictionary(x => x.CatalogueId, x => x.Dependencies,
            StringComparer.Ordinal), independentlyVerified);
    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var graph = new Dictionary<string, IReadOnlyList<string>> { ["A"] = ["B"], ["B"] = ["C"], ["C"] = [] };
        var plan = Assess("A", graph, new HashSet<string> { "C" });
        var cycle = Assess("A", new Dictionary<string, IReadOnlyList<string>> { ["A"] = ["A"] }, new HashSet<string>());
        return Task.FromResult(Omega81Checks.Probe(Descriptor.CapabilityId,
            ("transitive_order", plan.Ordered.SequenceEqual(new[] { "C", "B", "A" })),
            ("unverified_preserved", plan.Findings.Contains("unverified:B")),
            ("cycle_detected", cycle.Findings.Contains("cycle:A")),
            ("unknown_detected", Assess("Z", graph, new HashSet<string>()).Findings.Contains("unknown:Z"))));
    }
}

public sealed class OmegaCreditService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A19", "OmegaCredit",
        "Mandate and facility evidence consistency", ["OMEGAGOVERNANCE", "OMEGALIQUIDITY", "OMEGA-A08"],
        new Dictionary<string, string> { ["credit.v1"] = "read-only facility evidence assessment" });
    public sealed record Facility(string Id, string Lender, string Borrower, string Currency, decimal Limit,
        decimal Drawn, DateTimeOffset ExpiresAt, string? MandateRef, string? BorrowerAcceptanceRef,
        string? InstitutionConfirmationRef);
    public sealed record Assessment(bool ReferencesAndInputsConsistent, IReadOnlyList<string> Findings);
    public Assessment Assess(Facility f, DateTimeOffset asOf)
    {
        var issues = new List<string>();
        if (!Omega81Checks.Ref(f.Id) || !Omega81Checks.Ref(f.Lender) || !Omega81Checks.Ref(f.Borrower)
            || string.Equals(f.Lender.Trim(), f.Borrower.Trim(), StringComparison.OrdinalIgnoreCase))
            issues.Add("invalid_parties_or_facility");
        if (!Omega81Checks.Currency(f.Currency) || f.Limit <= 0 || f.Drawn < 0 || f.Drawn > f.Limit)
            issues.Add("invalid_currency_or_amounts");
        if (f.ExpiresAt <= asOf) issues.Add("expired_facility");
        var refs = new[] { f.MandateRef, f.BorrowerAcceptanceRef, f.InstitutionConfirmationRef };
        if (refs.Any(x => !Omega81Checks.Ref(x)) || refs.Select(x => x?.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).Count() != 3)
            issues.Add("distinct_evidence_references_required");
        return new(issues.Count == 0, issues);
    }
    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var now = DateTimeOffset.UnixEpoch;
        var f = new Facility("test", "lender", "borrower", "ZAR", 100, 40, now.AddDays(1), "mandate", "acceptance", "institution");
        return Task.FromResult(Omega81Checks.Probe(Descriptor.CapabilityId,
            ("consistent_input", Assess(f, now).ReferencesAndInputsConsistent),
            ("overlimit_rejected", !Assess(f with { Drawn = 101 }, now).ReferencesAndInputsConsistent),
            ("missing_confirmation_rejected", !Assess(f with { InstitutionConfirmationRef = null }, now).ReferencesAndInputsConsistent),
            ("expired_rejected", !Assess(f, now.AddDays(1)).ReferencesAndInputsConsistent),
            ("duplicate_reference_rejected", !Assess(f with { InstitutionConfirmationRef = "mandate" }, now).ReferencesAndInputsConsistent)));
    }
}

public sealed class OmegaCollateralService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A20", "OmegaCollateral",
        "Title, valuation and encumbrance evidence consistency", ["OMEGALEDGER", "OMEGATRUST"],
        new Dictionary<string, string> { ["collateral.v1"] = "read-only encumbrance assessment" });
    public sealed record Asset(string Id, string Owner, string Currency, decimal Valuation, decimal Encumbered,
        DateTimeOffset ValuedAt, string? TitleRef, string? ValuationRef, string? LienSearchRef);
    public sealed record Assessment(decimal? UnencumberedReportedValue, IReadOnlyList<string> Findings);
    public Assessment Assess(Asset asset, DateTimeOffset asOf, TimeSpan maximumAge)
    {
        var issues = new List<string>();
        if (!Omega81Checks.Ref(asset.Id) || !Omega81Checks.Ref(asset.Owner) ||
            !Omega81Checks.Currency(asset.Currency) || asset.Valuation <= 0 ||
            asset.Encumbered < 0 || asset.Encumbered > asset.Valuation) issues.Add("invalid_asset_or_amounts");
        if (maximumAge <= TimeSpan.Zero || asset.ValuedAt > asOf || asOf - asset.ValuedAt > maximumAge)
            issues.Add("valuation_stale_or_future");
        var refs = new[] { asset.TitleRef, asset.ValuationRef, asset.LienSearchRef };
        if (refs.Any(x => !Omega81Checks.Ref(x)) || refs.Select(x => x?.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).Count() != 3)
            issues.Add("distinct_evidence_references_required");
        return new(issues.Count == 0 ? asset.Valuation - asset.Encumbered : null, issues);
    }
    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var now = DateTimeOffset.UnixEpoch.AddDays(3);
        var a = new Asset("test", "owner", "ZAR", 100, 25, now.AddDays(-1), "title", "valuation", "lien-search");
        var age = TimeSpan.FromDays(2);
        return Task.FromResult(Omega81Checks.Probe(Descriptor.CapabilityId,
            ("reported_residual", Assess(a, now, age).UnencumberedReportedValue == 75),
            ("stale_rejected", Assess(a, now.AddDays(3), age).UnencumberedReportedValue is null),
            ("overencumbered_rejected", Assess(a with { Encumbered = 101 }, now, age).UnencumberedReportedValue is null),
            ("missing_title_rejected", Assess(a with { TitleRef = null }, now, age).UnencumberedReportedValue is null)));
    }
}

public sealed class OmegaExposureService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new("OMEGA-A21", "OmegaExposure",
        "Consolidated exposure, limits and concentration assessment", ["OMEGA-A19", "OMEGA-A20", "OMEGALIQUIDITY"],
        new Dictionary<string, string> { ["exposure.v1"] = "read-only exposure aggregation" });
    public sealed record Position(string Id, string Lender, string Borrower, string Group, string Currency,
        decimal Drawn, decimal Undrawn, decimal IndependentContingent, string? EvidenceRef);
    public sealed record Total(string Lender, string Group, string Currency, decimal Drawn, decimal Undrawn,
        decimal Contingent, decimal Gross);
    public sealed record Assessment(IReadOnlyList<Total> Totals, IReadOnlyList<string> Findings);
    public Assessment Assess(IReadOnlyList<Position> positions)
    {
        var issues = new List<string>();
        if (positions.Count == 0) issues.Add("no_positions");
        if (positions.Select(p => p.Id?.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).Count() != positions.Count)
            issues.Add("duplicate_position");
        if (positions.Select(p => p.EvidenceRef?.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).Count() != positions.Count)
            issues.Add("duplicate_evidence");
        if (positions.Any(p => !Omega81Checks.Ref(p.Id) || !Omega81Checks.Ref(p.Lender) ||
            !Omega81Checks.Ref(p.Borrower) || !Omega81Checks.Ref(p.Group) || !Omega81Checks.Ref(p.EvidenceRef)
            || !Omega81Checks.Currency(p.Currency) || p.Drawn < 0 || p.Undrawn < 0 || p.IndependentContingent < 0
            || (p.IndependentContingent > 0 && (p.Drawn > 0 || p.Undrawn > 0))))
            issues.Add("invalid_position_or_overlapping_contingent");
        if (issues.Count > 0) return new([], issues);
        try
        {
            var totals = positions.GroupBy(p => (Lender: p.Lender.Trim().ToUpperInvariant(),
                Group: p.Group.Trim().ToUpperInvariant(), p.Currency))
                .Select(g => new Total(g.Key.Lender, g.Key.Group, g.Key.Currency,
                    g.Sum(p => p.Drawn), g.Sum(p => p.Undrawn), g.Sum(p => p.IndependentContingent),
                    g.Sum(p => p.Drawn + p.Undrawn + p.IndependentContingent)))
                .OrderBy(t => t.Lender, StringComparer.Ordinal).ThenBy(t => t.Group, StringComparer.Ordinal)
                .ThenBy(t => t.Currency, StringComparer.Ordinal).ToArray();
            return new(totals, issues);
        }
        catch (OverflowException) { return new([], ["amount_overflow"]); }
    }
    public sealed record LimitReview(decimal Gross, decimal Limit, decimal Utilization, decimal StressedGross, bool ExceedsLimit);
    // Caller supplies the applicable limit and stress multiplier; no approval or credit allocation.
    public LimitReview? ReviewLimit(Total total, decimal limit, decimal stressMultiplier)
    {
        if (limit <= 0 || stressMultiplier < 1 || total.Gross < 0) return null;
        try
        {
            var stressed = total.Gross * stressMultiplier;
            return new(total.Gross, limit, total.Gross / limit, stressed, stressed > limit);
        }
        catch (OverflowException) { return null; }
    }
    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        var p = new Position("one", "lender", "borrower", "group", "ZAR", 40, 60, 0, "evidence-one");
        var q = p with { Id = "two", Currency = "USD", EvidenceRef = "evidence-two" };
        var r = Assess([p, q]);
        return Task.FromResult(Omega81Checks.Probe(Descriptor.CapabilityId,
            ("currency_separated", r.Totals.Count == 2 && r.Totals.All(t => t.Gross == 100)),
            ("duplicate_rejected", Assess([p, p]).Totals.Count == 0),
            ("overlap_rejected", Assess([p with { IndependentContingent = 10 }]).Totals.Count == 0),
            ("negative_rejected", Assess([p with { Undrawn = -1 }]).Totals.Count == 0),
            ("stress_limit", r.Totals.Count == 2 && ReviewLimit(r.Totals[0], 120, 1.5m) is { ExceedsLimit: true, StressedGross: 150 })));
    }
}
