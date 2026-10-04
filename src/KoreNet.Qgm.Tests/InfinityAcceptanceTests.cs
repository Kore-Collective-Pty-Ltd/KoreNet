using FluentAssertions;
using KoreNet.Qgm.Cognitive;
using KoreNet.Qgm.Convergence;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;
using KoreNet.Qgm.Genesis;
using KoreNet.Qgm.Identity;
using KoreNet.Qgm.Passport;
using KoreNet.Qgm.Presence;
using KoreNet.Qgm.Truth;
using KoreNet.Qgm.Unification;
using Xunit;

namespace KoreNet.Qgm.Tests;

/// <summary>Spec §80 — QGM Infinity acceptance tests.</summary>
public class InfinityAcceptanceTests : IClassFixture<QgmFixture>
{
    private readonly QgmFixture _f;
    public InfinityAcceptanceTests(QgmFixture f) => _f = f;

    [Fact]
    public async Task KoreId_multiple_external_identifiers_resolve_to_one_koreid()
    {
        var facets = _f.Get<IKoreIdFacetRegistry>();
        var kid = QgmFixture.Kid("BANK");
        var c = QgmFixture.Correlation();
        await facets.RegisterKoreIdAsync(kid, "bank", c);
        await facets.RegisterFacetAsync(QgmFixture.Facet(kid, KoreIdFacetType.Bic, "ABSAZAJJ"), c);
        await facets.RegisterFacetAsync(QgmFixture.Facet(kid, KoreIdFacetType.Lei, "LEI-123"), c);
        await facets.RegisterFacetAsync(QgmFixture.Facet(kid, KoreIdFacetType.ApNumber, "AP-77"), c);

        (await facets.ResolveKoreIdAsync(KoreIdFacetType.Bic, "ABSAZAJJ")).Should().Be(kid);
        (await facets.ResolveKoreIdAsync(KoreIdFacetType.Lei, "LEI-123")).Should().Be(kid);
        (await facets.ResolveKoreIdAsync(KoreIdFacetType.ApNumber, "AP-77")).Should().Be(kid);
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.KoreIdCreated);
        _f.Events.Events.Count(e => e.EventType == QgmKrptEvents.KoreIdFacetRegistered
            && e.CorrelationId == c).Should().Be(3);
    }

    [Fact]
    public async Task Facet_value_cannot_be_bound_to_two_koreids()
    {
        var facets = _f.Get<IKoreIdFacetRegistry>();
        var a = QgmFixture.Kid("A"); var b = QgmFixture.Kid("B");
        await facets.RegisterFacetAsync(QgmFixture.Facet(a, KoreIdFacetType.Uetr, "U-1"), "c");
        var act = () => facets.RegisterFacetAsync(QgmFixture.Facet(b, KoreIdFacetType.Uetr, "U-1"), "c");
        await act.Should().ThrowAsync<InvalidOperationException>(); // no competing roots (§3)
    }

    [Fact]
    public async Task KorePassport_different_observers_receive_different_facets()
    {
        var facets = _f.Get<IKoreIdFacetRegistry>();
        var passport = _f.Get<IKorePassportPolicyEngine>();
        var ent = _f.Get<IKoreEntanglementFabric>();
        var subject = QgmFixture.Kid("SUBJECT");
        var bankObserver = QgmFixture.Kid("OBS-BANK");
        var c = QgmFixture.Correlation();

        await facets.RegisterFacetAsync(QgmFixture.Facet(subject, KoreIdFacetType.Iban, "ZA12-IBAN",
            FacetVisibility.MandatedObservers), c);
        await facets.RegisterFacetAsync(QgmFixture.Facet(subject, KoreIdFacetType.BankAccountNumber,
            "1234567890", FacetVisibility.InstitutionalOnly, issuer: "BANK-ZA-01"), c);
        await facets.RegisterFacetAsync(QgmFixture.Facet(subject, KoreIdFacetType.Bic, "PUBBIC",
            FacetVisibility.Public), c);

        // Mandate granted to the bank observer, covering the purpose.
        var mandate = QgmFixture.ObserverMandate("M-ACC-1", bankObserver, "payments");
        await _f.Registries.Mandate.PutAsync(mandate.MandateId, mandate, c);

        // Entanglement allows the bank observer to see IBAN only.
        await ent.CreateEntanglementAsync(
            QgmFixture.Entanglement(bankObserver, subject,
                EntanglementRelationshipType.MayObserve, "payments", mandate.MandateId,
                KoreIdFacetType.Iban), c);

        var decision = await passport.EvaluateAccessAsync(new KorePassportAccessRequest
        {
            ObserverKoreId = bankObserver,
            ObserverType = ObserverClass.BankNode,
            SubjectKoreId = subject,
            RequestedFacets = new HashSet<KoreIdFacetType>
                { KoreIdFacetType.Iban, KoreIdFacetType.BankAccountNumber, KoreIdFacetType.Bic },
            Purpose = "payments",
            MandateId = mandate.MandateId,
            Jurisdiction = "ZA",
            InstitutionId = "OTHER-BANK" // not the facet issuer
        }, c);

        decision.Granted.Should().BeTrue();
        decision.DisclosedFacets.Select(f => f.FacetType).Should()
            .BeEquivalentTo(new[]{KoreIdFacetType.Iban, KoreIdFacetType.Bic});
        decision.DeniedFacetTypes.Should().Contain(KoreIdFacetType.BankAccountNumber);
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.PassportDisclosurePerformed);
    }

    [Fact]
    public async Task Passport_denies_without_mandate_and_on_jurisdiction_mismatch()
    {
        var passport = _f.Get<IKorePassportPolicyEngine>();
        var subject = QgmFixture.Kid("S2");
        var observer = QgmFixture.Kid("O2");

        var noMandate = await passport.EvaluateAccessAsync(new KorePassportAccessRequest
        {
            ObserverKoreId = observer, ObserverType = ObserverClass.BankNode,
            SubjectKoreId = subject, Purpose = "payments"
        }, "c");
        noMandate.Granted.Should().BeFalse();
        noMandate.DenialReason.Should().Be("no-mandate");

        // Sovereignty: mandate for ZA does not carry a request framed in ZW.
        var mandate = QgmFixture.ObserverMandate("M-JUR-1", observer, "payments");
        await _f.Registries.Mandate.PutAsync(mandate.MandateId, mandate, "c");
        var crossBorder = await passport.EvaluateAccessAsync(new KorePassportAccessRequest
        {
            ObserverKoreId = observer, ObserverType = ObserverClass.BankNode,
            SubjectKoreId = subject, Purpose = "payments",
            MandateId = mandate.MandateId, Jurisdiction = "ZW"
        }, "c");
        crossBorder.Granted.Should().BeFalse();
        crossBorder.DenialReason.Should().Be("jurisdiction-mismatch");
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.PassportAccessDenied);
    }

    [Fact]
    public void Pii_firewall_blocks_customer_pii_but_passes_proof_tuples()
    {
        var firewall = _f.Get<IPiiFirewall>();

        var export = firewall.CheckExport(new Dictionary<string, string>
        {
            ["koreId"] = "KID-1", ["evidenceHash"] = "abc",
            ["customerName"] = "Jane", ["accountNumber"] = "123"
        }, "settlement-proof", "ZA", "ZA");
        export.Permitted.Should().BeFalse();
        export.BlockedFields.Should().Contain("customerName").And.Contain("accountNumber");

        var clean = firewall.CheckExport(new Dictionary<string, string>
        {
            ["koreId"] = "KID-1", ["evidenceHash"] = "abc",
            ["postingState"] = "POSTED", ["bankNodeSignature"] = "sig"
        }, "settlement-proof", "ZA", "ZA");
        clean.Permitted.Should().BeTrue();

        var tuple = firewall.BuildProofTuple("KID-1", BankTruthView.CoreLedger, "POSTED",
            "h", "core", "ref", "sig");
        tuple.EvidenceHash.Should().Be("h");
        tuple.Classification.Should().Be(TruthClassification.Observed);
    }

    [Fact]
    public async Task Privacy_alias_resolves_only_inside_its_scope()
    {
        var facets = _f.Get<IKoreIdFacetRegistry>();
        var kid = QgmFixture.Kid("ALIAS-SRC");
        var alias = await facets.CreateScopedAliasAsync(kid, "bank:BANK-ZA-01", null, "c");

        alias.AliasKoreId.Should().StartWith("KID-ALIAS-");
        alias.AliasKoreId.Should().NotContain(kid); // no raw KoreID leakage (§29)
        (await facets.ResolveAliasAsync(alias.AliasKoreId, "bank:BANK-ZA-01")).Should().Be(kid);
        (await facets.ResolveAliasAsync(alias.AliasKoreId, "edge:other")).Should().BeNull();
    }

    [Fact]
    public async Task Entanglement_creates_first_class_relationship_koreid()
    {
        var ent = _f.Get<IKoreEntanglementFabric>();
        var a = QgmFixture.Kid("EA"); var b = QgmFixture.Kid("EB");
        var record = await ent.CreateEntanglementAsync(
            QgmFixture.Entanglement(a, b, EntanglementRelationshipType.IsTrustedBy, "trust"), "c");

        record.EntanglementKoreId.Should().StartWith("KID-E-");
        (await ent.FindBetweenAsync(a, b)).Should().NotBeNull();
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.EntanglementCreated);
    }

    [Fact]
    public async Task Observation_creates_observation_and_genesis_records()
    {
        var loop = _f.Get<IKoreInfinityLoop>();
        var genesis = _f.Get<IKoreInformationGenesisFabric>();
        var subject = QgmFixture.Kid("TXN");
        var result = await loop.RunPassAsync(
            QgmFixture.Observation(QgmFixture.Kid("OBS"), subject, "ledger", "POSTED"), "c");

        result.Observation!.ObservationKoreId.Should().StartWith("OBS-");
        result.Genesis.Should().NotBeNull();
        (await genesis.ForKoreIdAsync(subject)).Should().NotBeEmpty(); // §57
        result.UnifiedState.Should().NotBeNull();
        result.Certificate.Should().NotBeNull();
    }

    [Fact]
    public async Task Presence_transitions_on_node_appearance_and_loss()
    {
        var presence = _f.Get<IKorePresenceFabric>();
        var kid = QgmFixture.Kid("NODE");

        await presence.ReportPresenceAsync(kid, PresenceKind.Node, PresenceState.Active,
            "c", nodeId: "BANKNODE-01");
        (await presence.CurrentAsync(kid, PresenceKind.Node))!.State.Should().Be(PresenceState.Active);

        var swept = await presence.SweepStaleAsync(TimeSpan.Zero, "c");
        swept.Should().Contain(p => p.KoreId == kid);
        (await presence.CurrentAsync(kid, PresenceKind.Node))!.State.Should().Be(PresenceState.Offline);
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.PresenceLost);
    }

    [Fact]
    public async Task Awareness_is_scope_bounded_to_authorised_facets()
    {
        var awareness = _f.Get<IKoreAwarenessEngine>();
        var ent = _f.Get<IKoreEntanglementFabric>();
        var subject = QgmFixture.Kid("AW-SUB");
        var observer = QgmFixture.Kid("AW-OBS");

        await ent.CreateEntanglementAsync(QgmFixture.Entanglement(observer, subject,
            EntanglementRelationshipType.MayObserve, "payments", null, KoreIdFacetType.Iban), "c");

        var ctx = new ObservationContext
        {
            ObserverKoreId = observer, ObserverType = ObserverClass.BankNode,
            RequestedFacets = new HashSet<KoreIdFacetType>
                { KoreIdFacetType.Iban, KoreIdFacetType.BankAccountNumber }, // asks for more than granted
            Timestamp = DateTimeOffset.UtcNow
        };
        var snap = await awareness.AwarenessForAsync(subject, ctx, "c");
        snap.VisibleFacetTypes.Should().BeEquivalentTo(new[]{KoreIdFacetType.Iban}); // scope-bounded (§11)
    }

    /// <summary>Seeds every ingredient needed for a fully CONVERGED verdict.</summary>
    private async Task<string> SeedConvergedSubjectAsync(string tag)
    {
        var kid = QgmFixture.Kid(tag);
        var facets = _f.Get<IKoreIdFacetRegistry>();
        var genesis = _f.Get<IKoreInformationGenesisFabric>();
        var ent = _f.Get<IKoreEntanglementFabric>();
        var presence = _f.Get<IKorePresenceFabric>();
        var truth = _f.Get<IBankTruthRoot>();
        var c = QgmFixture.Correlation();

        await facets.RegisterKoreIdAsync(kid, "transaction", c);
        await facets.RegisterFacetAsync(QgmFixture.Facet(kid, KoreIdFacetType.Uetr, $"UETR-{tag}"), c);
        await genesis.CreateGenesisAsync(kid, "auth", "inst", "sys", "actor", "hash", c);
        await presence.ReportPresenceAsync(kid, PresenceKind.Transaction, PresenceState.Active,
            c, nodeId: "NODE-1");

        // Mandated entanglement so Authority/Trust converge.
        var mandate = QgmFixture.ObserverMandate($"M-{tag}", "BANK-ZA-01", "payments");
        await _f.Registries.Mandate.PutAsync(mandate.MandateId, mandate, c);
        await ent.CreateEntanglementAsync(QgmFixture.Entanglement(
            kid, QgmFixture.Kid(tag + "-PEER"),
            EntanglementRelationshipType.IsSettlementFor, "settlement", mandate.MandateId), c);

        // Two independent observers agree.
        await ent.RecordObservationAsync(
            QgmFixture.Observation(QgmFixture.Kid(tag + "-O1"), kid, "ledger", "POSTED"), c);
        await ent.RecordObservationAsync(
            QgmFixture.Observation(QgmFixture.Kid(tag + "-O2"), kid, "ledger", "POSTED"), c);

        // Full §26 evidence chain.
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.CoreLedger, "POSTED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.CustomerAccount, "CREDITED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.Settlement, "SETTLED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.ExternalRailEvidence, "SETTLED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.Nostro, "MATCHED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.Statement, "CONFIRMED"), CancellationToken.None);
        return kid;
    }

    [Fact]
    public async Task Convergence_independent_evidence_agrees_converged()
    {
        var kid = await SeedConvergedSubjectAsync("CONV");
        var cert = await _f.Get<IKoreConvergenceEngine>().EvaluateAsync(kid, "c");
        cert.ConvergenceState.Should().Be(ConvergenceState.Converged);
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.ConvergenceConverged);
    }

    [Fact]
    public async Task Divergence_payment_hub_and_core_ledger_disagree()
    {
        var kid = await SeedConvergedSubjectAsync("DIV");
        var truth = _f.Get<IBankTruthRoot>();
        // Payment hub accepted; core ledger NOT_POSTED — disagree, no direct contradiction pair.
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.CoreLedger, "NOT_POSTED"), CancellationToken.None);

        // Remove ambiguity: only evaluate the ledger leg by itself.
        var engine = _f.Get<IKoreConvergenceEngine>();
        var cert = await engine.EvaluateAsync(kid, "c");
        cert.Verdicts[ConvergenceDomain.Ledger].State.Should().Be(ConvergenceState.Contradicted);
        cert.ConvergenceState.Should().Be(ConvergenceState.Contradicted);
    }

    [Fact]
    public async Task Divergence_partial_chain_is_partial_or_divergent_not_converged()
    {
        var kid = QgmFixture.Kid("PART");
        var truth = _f.Get<IBankTruthRoot>();
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.PaymentLifecycle, "ACCEPTED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.CoreLedger, "NOT_POSTED"), CancellationToken.None);

        var cert = await _f.Get<IKoreConvergenceEngine>().EvaluateAsync(kid, "c");
        // Payment Hub says ACCEPTED, Core Ledger says NOT_POSTED → DIVERGENT (§80).
        cert.Verdicts[ConvergenceDomain.Ledger].State.Should().Be(ConvergenceState.Divergent);
        cert.ConvergenceState.Should().Be(ConvergenceState.Divergent);
    }

    [Fact]
    public async Task Contradiction_statement_contradicts_posting()
    {
        var kid = QgmFixture.Kid("CNTR");
        var truth = _f.Get<IBankTruthRoot>();
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.Statement, "POSTED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.CoreLedger, "NOT_POSTED"), CancellationToken.None);

        var cert = await _f.Get<IKoreConvergenceEngine>().EvaluateAsync(kid, "c");
        cert.ConvergenceState.Should().Be(ConvergenceState.Contradicted);
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.ConvergenceContradicted);
    }

    [Fact]
    public async Task Temporal_impossible_sequence_flagged_contradicted()
    {
        var kid = QgmFixture.Kid("TEMP");
        var ent = _f.Get<IKoreEntanglementFabric>();
        var genesis = _f.Get<IKoreInformationGenesisFabric>();
        // Observation "SETTLED" BEFORE the subject's genesis record exists (§40).
        var early = QgmFixture.Observation(QgmFixture.Kid("O"), kid, "settlement", "SETTLED")
            with { ObservedAt = DateTimeOffset.UtcNow.AddHours(-2) };
        await ent.RecordObservationAsync(early, "c");
        await genesis.CreateGenesisAsync(kid, "auth", "inst", "sys", "actor", "h", "c");

        var cert = await _f.Get<IKoreConvergenceEngine>().EvaluateAsync(kid, "c");
        cert.Verdicts[ConvergenceDomain.Temporal].State.Should().Be(ConvergenceState.Contradicted);
    }

    [Fact]
    public async Task Reattestation_certificate_revocation_propagates()
    {
        var ent = _f.Get<IKoreEntanglementFabric>();
        var impact = _f.Get<IKoreImpactResolver>();
        var nodeKid = QgmFixture.Kid("BANKNODE");
        var txnKid = QgmFixture.Kid("TXN2");
        var e = await ent.CreateEntanglementAsync(QgmFixture.Entanglement(
            nodeKid, txnKid, EntanglementRelationshipType.MayAttestFor, "attestation"), "c");

        var report = await impact.ResolveAsync(nodeKid, "certificate-revoked", "c");

        report.AffectedKoreIds.Should().Contain(txnKid);
        report.RequiringReattestation.Should().Contain(e.EntanglementKoreId);
        (await ent.GetAsync(e.EntanglementKoreId))!.CurrentState
            .Should().Be(EntanglementState.RequiresReattestation); // §43 — history preserved, state marked
    }

    [Fact]
    public async Task Evidence_gap_detector_finds_missing_beneficiary_credit()
    {
        var truth = _f.Get<IBankTruthRoot>();
        var detector = _f.Get<IEvidenceGapDetector>();
        var kid = QgmFixture.Kid("GAP");
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.CoreLedger, "POSTED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.Settlement, "SETTLED"), CancellationToken.None);
        await truth.RecordAssertionAsync(QgmFixture.Assertion(kid, BankTruthView.Nostro, "MATCHED"), CancellationToken.None);
        // beneficiary credit deliberately absent

        var gap = await detector.DetectAsync(kid, "c");
        gap.Should().NotBeNull();
        gap!.Classification.Should().Be(TruthClassification.Predicted); // §54
        gap.Recommendation.Should().Contain("beneficiary");
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.CognitionEvidenceGapDetected);
    }

    [Fact]
    public async Task Cognitive_output_can_never_be_authoritative()
    {
        var fabric = _f.Get<IKoreCognitiveFeedbackFabric>();
        var hostile = new CognitiveAssessment
        {
            AssessmentId = "A-1", KoreId = "KID-X", Producer = "test",
            Classification = TruthClassification.Authoritative, // attempt to claim truth
            Statement = "test", Confidence = 1.0
        };
        var recorded = fabric.Record(hostile);
        recorded.Classification.Should().Be(TruthClassification.Predicted); // clamped (§47)
        CognitiveInferenceClassifier.MayPromoteToAuthoritative(
            TruthClassification.Authoritative, hasIndependentEvidence: false).Should().BeFalse();
    }

    [Fact]
    public async Task Unification_produces_coherent_state_without_copying_sources()
    {
        var kid = await SeedConvergedSubjectAsync("UNI");
        var unified = await _f.Get<IKoreUnificationFabric>().UnifyAsync(kid, "c");
        unified.KoreId.Should().Be(kid);
        unified.IdentityState.Should().Be(TruthClassification.Corroborated);
        unified.EvidenceState.Should().Be("bank-truth-candidate");
        unified.SourcePointers.Should().NotBeEmpty(); // references, not copied records (§32)
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.UnificationCompleted);
    }

    [Fact]
    public async Task Entanglement_anomaly_flags_new_jurisdiction_path()
    {
        var ent = _f.Get<IKoreEntanglementFabric>();
        var detector = _f.Get<IEntanglementAnomalyDetector>();
        var a = QgmFixture.Kid("AN-A");
        var baseline = QgmFixture.Entanglement(a, QgmFixture.Kid("AN-B1"),
            EntanglementRelationshipType.IsParticipantOf, "settlement")
            with { Jurisdiction = "ZA", LogicalPath = new[] { "edge-1", "hub-1" } };
        await ent.CreateEntanglementAsync(baseline, "c");

        var novel = QgmFixture.Entanglement(a, QgmFixture.Kid("AN-B2"),
            EntanglementRelationshipType.IsParticipantOf, "settlement")
            with { Jurisdiction = "ZZ", LogicalPath = new[] { "edge-9", "unknown-endpoint" } };
        var anomaly = await detector.EvaluateAsync(novel, "c");

        anomaly.Should().NotBeNull();
        anomaly!.Statement.Should().Contain("new-jurisdiction");
        anomaly.Classification.Should().Be(TruthClassification.Predicted);
        _f.Events.Events.Should().Contain(e => e.EventType == QgmKrptEvents.EntanglementAnomaly);
    }

    [Fact]
    public async Task Policy_recommendation_is_advisory_and_governance_gated()
    {
        var engine = _f.Get<IPolicyRecommendationEngine>();
        var rec = await engine.RecommendAsync("KID-P", "repeated divergent settlement",
            "tighten route policy", "c");
        rec.RequiresGovernanceReview.Should().BeTrue(); // §79 — never auto-applied
        rec.Classification.Should().Be(TruthClassification.Predicted);
    }
}
