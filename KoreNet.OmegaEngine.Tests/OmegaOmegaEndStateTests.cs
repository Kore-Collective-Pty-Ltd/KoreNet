using FluentAssertions;
using KoreNet.OmegaEngine.Capabilities;
using KoreNet.OmegaEngine.EndState;
using KoreNet.OmegaEngine.Extensions;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

/// <summary>
/// §1/§3: the canonical catalogue must cover the full directive functional
/// set, preserve approved numbering, and the OMEGAOMEGA evaluator must never
/// classify beyond presented evidence.
/// </summary>
public class OmegaOmegaEndStateTests
{
    private static readonly OmegaOmegaEvaluator Evaluator = new();

    // ---------- canonical catalogue integrity (§1) ----------

    [Fact]
    public void Catalogue_covers_all_fifty_numbered_capabilities_and_the_advanced_register()
    {
        var catalogue = OmegaCapabilityCatalogue.All();

        catalogue.Select(e => e.CatalogueId).Should().OnlyHaveUniqueItems();
        for (var i = 1; i <= 50; i++)
            catalogue.Should().Contain(e => e.CatalogueId == $"OMEGA-{i:D2}",
                $"directive entry OMEGA-{i:D2} must be registered");

        catalogue.Count(e => e.Tier == OmegaTier.Advanced).Should().BeGreaterThanOrEqualTo(16,
            "the §4 advanced capabilities plus OMEGAOMEGA and OMEGA∞ are separately registered");
    }

    [Fact]
    public void Catalogue_covers_every_tier20_functional_requirement()
    {
        var required =
            new[] { "OmegaTranscendental", "OmegaCelestial", "OmegaUltra", "OmegaPrime", "Omega777",
                    "OmegaUnification", "OmegaConvergence", "OmegaGenesis", "OmegaContinuum", "OmegaAutonomy",
                    "OmegaIntelligence", "OmegaTrust", "OmegaSecurity", "OmegaGovernance", "OmegaLedger",
                    "OmegaSettlement", "OmegaLiquidity", "OmegaOrchestration", "OmegaAssurance" };

        var tier20 = OmegaCapabilityCatalogue.All().Where(e => e.Tier == OmegaTier.Omega20).ToList();
        foreach (var name in required)
            tier20.Should().Contain(e => e.Name == name, $"§1 tier-20 requires {name}");

        // OMEGAFULL and OMEGAFINAL are separately implemented and certified.
        tier20.Should().Contain(e => e.Name == "OmegaFull" && e.ImplementedBy == "OMEGA-19");
        tier20.Should().Contain(e => e.Name == "OmegaFinal" && e.ImplementedBy == "OMEGA-20");
    }

    [Fact]
    public void Catalogue_preserved_numbering_resolves_to_registered_capability_services()
    {
        var services = new ServiceCollection();
        services.AddOmegaCapabilities();
        var implemented = services.BuildServiceProvider()
            .GetServices<IOmegaCapabilityService>()
            .Select(c => c.Descriptor.CapabilityId)
            .ToHashSet(StringComparer.Ordinal);

        var claimed = OmegaCapabilityCatalogue.All()
            .Where(e => e.ImplementedBy is not null)
            .Select(e => e.ImplementedBy!);

        claimed.Should().OnlyContain(id => implemented.Contains(id),
            "an ImplementedBy claim must resolve to a real registered capability — " +
            "the catalogue never cites an implementation that does not exist");
    }

    [Fact]
    public void Catalogue_entries_claim_only_registered_implementations()
    {
        var catalogue = OmegaCapabilityCatalogue.All();
        catalogue.Should().HaveCount(94);
        catalogue.Select(e => e.CatalogueId).Should().OnlyHaveUniqueItems();
        catalogue.Should().OnlyContain(e => e.ImplementedBy == e.CatalogueId);
        foreach (var entry in catalogue.Where(e => e.ImplementedBy == null))
            Evaluator.Evaluate(entry, null).State.Should().Be(OmegaEndState.Discovered);
        OmegaCapabilityCatalogue.All().Should().OnlyContain(
            e => !string.IsNullOrWhiteSpace(e.Scope),
            "every registered requirement must state what it covers");
    }

    // ---------- evaluator ladder (§3/§29) ----------

    private static OmegaEndStateEvidence Evidence(
        OmegaImplementationStatus impl = OmegaImplementationStatus.Complete,
        OmegaAcceptance? acceptance = null,
        string[]? blockers = null,
        string[]? compliance = null,
        string[]? failures = null,
        OmegaEvidenceVerification verification = OmegaEvidenceVerification.Asserted,
        string? mqsgaAuditId = null) =>
        new("X", Assessed: true, impl, acceptance ?? OmegaAcceptance.None,
            blockers ?? [], compliance ?? [], failures ?? [])
        { Verification = verification, MqsgaAuditId = mqsgaAuditId };

    /// Verified evidence carrying a sealed-audit reference — the only honest path to Certified.
    private static OmegaEndStateEvidence VerifiedEvidence(
        OmegaImplementationStatus impl = OmegaImplementationStatus.Complete,
        OmegaAcceptance? acceptance = null,
        string[]? blockers = null,
        string[]? compliance = null,
        string[]? failures = null) =>
        Evidence(impl, acceptance, blockers, compliance, failures,
            OmegaEvidenceVerification.Verified, "mqsga-audit-1");

    private static readonly OmegaAcceptance Full = new(
        true, true, true, true, true, true, true, true, true, true, true, true);

    private static readonly OmegaCatalogueEntry Entry = new(
        "X", "TestCapability", OmegaTier.Omega20, "test", "X", [], []);

    [Fact]
    public void Unassessed_entries_are_discovered_never_incomplete()
    {
        var report = Evaluator.Evaluate(Entry, OmegaEndStateEvidence.Unassessed("X"));
        report.State.Should().Be(OmegaEndState.Discovered);
        report.State.Should().Be(report.InternalAttainment);
    }

    [Fact]
    public void Missing_implementation_is_incomplete_and_partial_is_remediation()
    {
        Evaluator.Evaluate(Entry, Evidence(OmegaImplementationStatus.None))
            .State.Should().Be(OmegaEndState.Incomplete);

        var partial = Evaluator.Evaluate(Entry, Evidence(OmegaImplementationStatus.Partial));
        partial.State.Should().Be(OmegaEndState.RemediationRequired);
        partial.UnmetCriteria.Should().Contain("implementation_complete");
    }

    [Fact]
    public void Full_verified_evidence_with_audit_reference_reaches_certified()
    {
        var report = Evaluator.Evaluate(Entry, VerifiedEvidence(acceptance: Full));
        report.State.Should().Be(OmegaEndState.Certified);
        report.InternalAttainment.Should().Be(OmegaEndState.Certified);
        report.UnmetCriteria.Should().BeEmpty();
    }

    [Fact]
    public void Asserted_evidence_cannot_certify_no_matter_how_complete()
    {
        var report = Evaluator.Evaluate(Entry, Evidence(acceptance: Full, mqsgaAuditId: "a-1"));

        report.State.Should().Be(OmegaEndState.Verified,
            "no certification without verifiable evidence — assertions cap at Verified");
        report.InternalAttainment.Should().Be(OmegaEndState.Certified,
            "the claims still show their ladder position");
        report.UnmetCriteria.Should().Contain("evidence_unverified");
    }

    [Fact]
    public void Rejected_evidence_earns_no_credit()
    {
        var rejected = VerifiedEvidence(acceptance: Full) with
        {
            Verification = OmegaEvidenceVerification.Rejected,
            VerificationReason = "deployment proof was fabricated",
        };
        var report = Evaluator.Evaluate(Entry, rejected);

        report.State.Should().Be(OmegaEndState.RemediationRequired);
        report.InternalAttainment.Should().Be(OmegaEndState.Incomplete);
        report.UnmetCriteria.Should().ContainSingle(c => c.StartsWith("evidence_rejected"));
    }

    [Fact]
    public void Mqsga_flag_without_audit_reference_is_unmet()
    {
        var report = Evaluator.Evaluate(Entry, VerifiedEvidence(acceptance: Full) with { MqsgaAuditId = null });

        report.State.Should().Be(OmegaEndState.Verified);
        report.UnmetCriteria.Should().Contain("mqsga_audit_reference",
            "a flag is an assertion, an audit id is evidence");
    }

    [Fact]
    public void Missing_mqsga_caps_at_verified_and_names_the_gap()
    {
        var acceptance = Full with { MqsgaRequirementsSatisfied = false };
        var report = Evaluator.Evaluate(Entry, VerifiedEvidence(acceptance: acceptance));

        report.State.Should().Be(OmegaEndState.Verified,
            "no certification without verifiable MQSGA evidence");
        report.UnmetCriteria.Should().ContainSingle("mqsga_requirements_satisfied");
    }

    [Fact]
    public void Missing_deployment_stops_the_ladder_at_integrated()
    {
        var acceptance = Full with
        {
            DeploymentConfirmed = false,
            MonitoringOperational = false,
            AuditEvidencePresent = false,
            MqsgaRequirementsSatisfied = false,
        };
        var report = Evaluator.Evaluate(Entry, Evidence(acceptance: acceptance));

        report.State.Should().Be(OmegaEndState.Integrated);
        report.UnmetCriteria.Should().ContainSingle("deployment_confirmed");
    }

    [Fact]
    public void Failures_and_compliance_findings_dominate_the_ladder()
    {
        Evaluator.Evaluate(Entry, Evidence(acceptance: Full, failures: ["svc-down"]))
            .State.Should().Be(OmegaEndState.Failed);

        Evaluator.Evaluate(Entry, Evidence(acceptance: Full, compliance: ["segregation-breach"]))
            .State.Should().Be(OmegaEndState.Noncompliant);

        Evaluator.Evaluate(Entry, Evidence(acceptance: Full,
                failures: ["svc-down"], compliance: ["segregation-breach"]))
            .State.Should().Be(OmegaEndState.Failed,
                "a live failure takes precedence over a compliance finding");
    }

    [Fact]
    public void External_blockers_cap_state_without_erasing_internal_attainment()
    {
        var report = Evaluator.Evaluate(Entry, VerifiedEvidence(
            acceptance: Full, blockers: ["bank-confirmation-outstanding"]));

        report.State.Should().Be(OmegaEndState.ExternalDependencyBlocked,
            "external financial finality requires authoritative external evidence");
        report.InternalAttainment.Should().Be(OmegaEndState.Certified,
            "the internal evidence is complete — the report must say so, not hide it");
        report.ExternalBlockers.Should().ContainSingle("bank-confirmation-outstanding");
    }

    [Fact]
    public void External_blockers_do_not_upgrade_unfinished_internal_work()
    {
        var report = Evaluator.Evaluate(Entry, Evidence(
            OmegaImplementationStatus.Partial, blockers: ["waiting-on-vendor"]));

        report.State.Should().Be(OmegaEndState.RemediationRequired,
            "an internally incomplete capability is remediated, not 'externally blocked'");
        report.InternalAttainment.Should().Be(OmegaEndState.RemediationRequired);
        report.ExternalBlockers.Should().ContainSingle("waiting-on-vendor");
    }

    // ---------- convergence (§3) ----------

    [Fact]
    public void Convergence_requires_every_entry_certified()
    {
        var requirements = OmegaCapabilityCatalogue.All();
        var catalogue = requirements.Select(e => e with { ImplementedBy = e.CatalogueId }).ToList();
        var allCertified = catalogue.ToDictionary(
            e => e.CatalogueId,
            e => VerifiedEvidence(acceptance: Full) with { CatalogueId = e.CatalogueId });

        Evaluator.EvaluateAll(catalogue, allCertified).Converged.Should().BeTrue();
        var missingImplementation = requirements.Select(e => e.CatalogueId == "OMEGA-A31" ? e with { ImplementedBy = null } : e).ToList();
        Evaluator.EvaluateAll(missingImplementation, allCertified).Converged.Should().BeFalse();
    }

    [Fact]
    public void Convergence_is_never_claimed_while_any_entry_is_unevaluated()
    {
        var catalogue = OmegaCapabilityCatalogue.All().Select(e => e with { ImplementedBy = e.CatalogueId }).ToList();
        var almostAll = catalogue.Skip(1).ToDictionary(
            e => e.CatalogueId,
            e => VerifiedEvidence(acceptance: Full) with { CatalogueId = e.CatalogueId });

        var report = Evaluator.EvaluateAll(catalogue, almostAll);

        report.Converged.Should().BeFalse(
            "one unassessed capability prevents end-state convergence");
        report.CertifiedCount.Should().Be(catalogue.Count - 1);
        report.Entries.Should().Contain(r => r.State == OmegaEndState.Discovered);
    }

    [Fact]
    public void Convergence_report_surfaces_open_blockers_and_failures()
    {
        var catalogue = OmegaCapabilityCatalogue.All().Select(e => e with { ImplementedBy = e.CatalogueId }).ToList();
        var evidence = catalogue.ToDictionary(
            e => e.CatalogueId,
            e => VerifiedEvidence(acceptance: Full, blockers: ["external-authority-pending"])
                with { CatalogueId = e.CatalogueId });

        var report = Evaluator.EvaluateAll(catalogue, evidence);

        report.Converged.Should().BeFalse();
        report.OpenBlockers.Should().ContainSingle("external-authority-pending");
        report.Entries.Should().OnlyContain(r => r.State == OmegaEndState.ExternalDependencyBlocked);
    }
}
