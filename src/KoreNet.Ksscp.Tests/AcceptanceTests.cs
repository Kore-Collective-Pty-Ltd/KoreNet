using FluentAssertions;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Finality;
using KoreNet.Ksscp.Policy;
using KoreNet.Ksscp.Registry;
using KoreNet.Ksscp.Trust;
using KoreNet.Ksscp.Delegation;
using Xunit;

namespace KoreNet.Ksscp.Tests;

/// <summary>
/// Spec §56 acceptance tests — each maps to a named acceptance criterion.
/// </summary>
public class AcceptanceTests : IClassFixture<KsscpFixture>
{
    private readonly KsscpFixture _f;
    public AcceptanceTests(KsscpFixture f) => _f = f;

    private static PolicyEvaluationRequest Policy(string requestedBy, string corr) => new()
    {
        PolicyId = $"POL-{Guid.NewGuid():N}",
        PolicyKind = "policy",
        CorrelationId = corr,
        RequestedBy = requestedBy
    };

    // --- §56.1 Sovereignty preservation -------------------------------------

    [Fact]
    public async Task Policy_beyond_country_delegated_scope_is_denied()
    {
        var reg = _f.Get<KsscpRegistries>();
        await reg.Country.PutAsync("ZA", KsscpFixture.ZaCountry("messaging"), KsscpFixture.Correlation());
        var guardrail = _f.Get<IKoreNationConstitutionalGuardrail>();

        var request = Policy("KSSCP", KsscpFixture.Correlation()) with
        {
            TargetCountryId = "ZA",
            RequestedPowers = new HashSet<string> { "monetary-policy" } // reserved
        };

        var verdict = await guardrail.EvaluateAsync(request);

        verdict.Allowed.Should().BeFalse();
        verdict.Violations.Should().Contain(v => v.Code == DenialCodes.SovereigntyBoundary);
    }

    [Fact]
    public async Task Unlisted_power_is_denied_fail_closed()
    {
        var reg = _f.Get<KsscpRegistries>();
        await reg.Country.PutAsync("ZA", KsscpFixture.ZaCountry("messaging"), KsscpFixture.Correlation());
        var guardrail = _f.Get<IKoreNationConstitutionalGuardrail>();

        var request = Policy("KSSCP", KsscpFixture.Correlation()) with
        {
            TargetCountryId = "ZA",
            RequestedPowers = new HashSet<string> { "tax-collection" } // never delegated
        };

        var verdict = await guardrail.ValidateNationalAuthorityBoundaryAsync(request);

        verdict.Allowed.Should().BeFalse();
        verdict.Violations.Should().Contain(v => v.Code == DenialCodes.NationalAuthorityBoundary);
    }

    // --- §56.2 Currency authority -------------------------------------------

    [Fact]
    public async Task Internal_token_as_legal_tender_is_denied()
    {
        var guardrail = _f.Get<IKoreNationConstitutionalGuardrail>();
        var request = Policy("KSSCP", KsscpFixture.Correlation()) with
        {
            ClaimsLegalTender = true,
            ClaimsSovereignCurrency = true
        };

        var verdict = await guardrail.EvaluateAsync(request);

        verdict.Allowed.Should().BeFalse();
        verdict.Violations.Should().Contain(v => v.Code == DenialCodes.NoSovereignCurrencyAuthority);
    }

    // --- §56.3 Kingdom authority ----------------------------------------------

    [Fact]
    public async Task Overriding_protected_kingdom_function_is_denied()
    {
        var reg = _f.Get<KsscpRegistries>();
        await reg.Kingdom.PutAsync("ROYAL-SIKHOMO", KsscpFixture.RoyalKingdom("community-payments"), KsscpFixture.Correlation());
        var guardrail = _f.Get<IKoreNationConstitutionalGuardrail>();

        var request = Policy("KSSCP", KsscpFixture.Correlation()) with
        {
            TargetKingdomId = "ROYAL-SIKHOMO",
            RequestedFunctions = new HashSet<string> { "succession" } // protected
        };

        var verdict = await guardrail.EvaluateAsync(request);

        verdict.Allowed.Should().BeFalse();
        verdict.Violations.Should().Contain(v => v.Code == DenialCodes.KingdomAuthorityBoundary);
    }

    // --- §56.4 Delegation -----------------------------------------------------

    [Fact]
    public async Task Valid_bank_mandate_permits_action()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Mandate.PutAsync("M-1", KsscpFixture.BankMandate("M-1", "BANK-ZA-01", "payments"), corr);
        var framework = _f.Get<IMultiPartyTrustedDelegateFramework>();
        await framework.IssueDelegationAsync(
            KsscpFixture.BankDelegation("D-1", "M-1", "BANK-ZA-01", "BANKNODE-01", ["payment_receive"], ["payments"]), corr);

        var guardrail = _f.Get<IKoreNationConstitutionalGuardrail>();
        var request = Policy("BANKNODE-01", corr) with
        {
            RequestedOperations = new HashSet<string> { "payment_receive" },
            MandateId = "M-1",
            DelegationId = "D-1"
        };

        var verdict = await guardrail.EvaluateAsync(request);

        verdict.Allowed.Should().BeTrue();
    }

    [Fact]
    public async Task Same_action_without_delegation_is_denied()
    {
        var guardrail = _f.Get<IKoreNationConstitutionalGuardrail>();
        var request = Policy("BANKNODE-01", KsscpFixture.Correlation()) with
        {
            RequestedOperations = new HashSet<string> { "payment_receive" }
        };

        var verdict = await guardrail.ValidateDelegatedAuthorityAsync(request);

        verdict.Allowed.Should().BeFalse();
        verdict.Violations.Should().Contain(v => v.Code == DenialCodes.UndelegatedAuthority);
    }

    [Fact]
    public async Task Delegation_is_never_inferred_across_parties()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Mandate.PutAsync("M-1", KsscpFixture.BankMandate("M-1", "BANK-ZA-01", "payments"), corr);
        var framework = _f.Get<IMultiPartyTrustedDelegateFramework>();
        await framework.IssueDelegationAsync(
            KsscpFixture.BankDelegation("D-1", "M-1", "BANK-ZA-01", "BANKNODE-01", ["payment_receive"], ["payments"]), corr);

        // BANK-ZA-02 delegated nothing — party A's delegation must not leak to party B.
        var allowed = await framework.IsDelegatedAsync(
            "BANK-ZA-02", "BANKNODE-01", "payment_receive", "payments", DateTimeOffset.UtcNow);

        allowed.Should().BeFalse();
    }

    // --- §56.5 Trust handshake --------------------------------------------------

    [Fact]
    public async Task Valid_certificate_ap_and_mandate_establish_trust()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Node.PutAsync("BANKNODE-01", KsscpFixture.BankNode(), corr);
        await reg.Certificate.PutAsync("thumb-bank-node", new CertificateRecord
        {
            Thumbprint = "thumb-bank-node",
            Subject = "CN=banknode-01",
            Issuer = "KoreNet Issuing CA",
            NotBefore = DateTimeOffset.UtcNow.AddDays(-1),
            NotAfter = DateTimeOffset.UtcNow.AddDays(365)
        }, corr);
        await reg.ApNumber.PutAsync("AP-77", new ApNumberRecord
        {
            ApNumber = "AP-77",
            ParticipantId = "BANK-ZA-01",
            Scheme = "KORENET-AP"
        }, corr);
        await reg.Mandate.PutAsync("M-1", KsscpFixture.BankMandate("M-1", "BANK-ZA-01", "payments"), corr);
        await reg.Delegation.PutAsync("D-1",
            KsscpFixture.BankDelegation("D-1", "M-1", "BANK-ZA-01", "BANKNODE-01", ["payment_receive"], ["payments"]), corr);

        var handshake = _f.Get<IKoreQuantumHandshake>();
        var verdict = await handshake.ExecuteAsync(new HandshakeContext
        {
            CorrelationId = corr,
            InstitutionId = "BANK-ZA-01",
            Jurisdiction = "ZA",
            TenantId = "tenant-bank-za-01",
            NodeId = "BANKNODE-01",
            CertificateThumbprint = "thumb-bank-node",
            TrustAnchorId = "KORENATION-TA-1",
            MandateId = "M-1",
            DelegationId = "D-1",
            ApNumber = "AP-77",
            ParticipantId = "BANK-ZA-01",
            RequestedOperations = new HashSet<string> { "payment_receive" }
        });

        verdict.Result.Should().Be(HandshakeResult.Trusted);
        _f.Events.Events.Should().Contain(e => e.EventType == KrptEvents.TrustHandshakeCompleted);
    }

    [Fact]
    public async Task Ap_number_of_another_participant_is_rejected()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Node.PutAsync("BANKNODE-01", KsscpFixture.BankNode(), corr);
        await reg.ApNumber.PutAsync("AP-99", new ApNumberRecord
        {
            ApNumber = "AP-99",
            ParticipantId = "BANK-ZA-02", // different participant
            Scheme = "KORENET-AP"
        }, corr);

        var handshake = _f.Get<IKoreQuantumHandshake>();
        var verdict = await handshake.ExecuteAsync(new HandshakeContext
        {
            CorrelationId = corr,
            InstitutionId = "BANK-ZA-01",
            Jurisdiction = "ZA",
            TenantId = "tenant-bank-za-01",
            NodeId = "BANKNODE-01",
            CertificateThumbprint = "thumb-bank-node",
            TrustAnchorId = "KORENATION-TA-1",
            ApNumber = "AP-99",
            ParticipantId = "BANK-ZA-01"
        });

        verdict.Result.Should().Be(HandshakeResult.ParticipantIdMismatch);
    }

    // --- §56.6 Payment — delivery never equals posting --------------------------

    [Fact]
    public async Task Transport_delivery_without_posting_is_not_final()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        await graph.AppendAsync(KsscpFixture.Evidence(koreId, TruthDimension.RailTransport, EvidenceClass.G), corr);

        var consensus = _f.Get<IFinalityConsensusEngine>();
        var verdict = await consensus.EvaluateAsync(koreId);

        verdict.DeliveryWithoutPosting.Should().BeTrue();
        ((int)verdict.EligibleState).Should().BeLessThan((int)OmegaFinalityState.FinalityCandidate);
        verdict.EligibleState.Should().NotBe(OmegaFinalityState.IrrevocablyFinal);
    }

    // --- §56.7 Settlement — full evidence chain reaches finality ------------------

    [Fact]
    public async Task Full_external_evidence_chain_is_irrevocably_final()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        var chain = new[]
        {
            (TruthDimension.SourceFunds, EvidenceClass.B),
            (TruthDimension.Debit, EvidenceClass.B),
            (TruthDimension.RailTransport, EvidenceClass.E),
            (TruthDimension.DestinationReception, EvidenceClass.F),
            (TruthDimension.BankAcceptance, EvidenceClass.F),
            (TruthDimension.DestinationLedger, EvidenceClass.B),
            (TruthDimension.CorePosting, EvidenceClass.B),
            (TruthDimension.BeneficiaryCredit, EvidenceClass.C),
            (TruthDimension.SettlementAssetMovement, EvidenceClass.A),
            (TruthDimension.Nostro, EvidenceClass.D),
            (TruthDimension.SuspenseClear, EvidenceClass.B),
            (TruthDimension.Reconciliation, EvidenceClass.C)
        };
        foreach (var (dim, cls) in chain)
            await graph.AppendAsync(KsscpFixture.Evidence(koreId, dim, cls), corr);

        var consensus = _f.Get<IFinalityConsensusEngine>();
        var verdict = await consensus.EvaluateAsync(koreId);

        verdict.EligibleState.Should().Be(OmegaFinalityState.IrrevocablyFinal);
        verdict.Contradictions.Should().BeEmpty();
        verdict.MissingDimensions.Should().BeEmpty();
        (await graph.VerifyChainAsync(koreId)).Should().BeTrue();
    }

    [Fact]
    public async Task Returned_evidence_cannot_mutate_stored_chain()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";
        var item = await graph.AppendAsync(KsscpFixture.Evidence(koreId,
            TruthDimension.RailTransport, EvidenceClass.H), corr);
        item.EvidenceHash = "caller-mutation";
        var snapshot = await graph.GetChainAsync(koreId);
        snapshot[0].PreviousEvidenceHash = "caller-mutation";
        (await graph.VerifyChainAsync(koreId)).Should().BeTrue();
        (await graph.GetChainAsync(koreId))[0].PreviousEvidenceHash.Should().Be("GENESIS");
    }

    [Fact]
    public async Task Internal_evidence_alone_never_produces_finality()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        // H-class (KoreNet internal) confirmation of every dimension still cannot be final.
        foreach (var dim in Enum.GetValues<TruthDimension>())
            await graph.AppendAsync(KsscpFixture.Evidence(koreId, dim, EvidenceClass.H), corr);

        var consensus = _f.Get<IFinalityConsensusEngine>();
        var verdict = await consensus.EvaluateAsync(koreId);

        verdict.EligibleState.Should().NotBe(OmegaFinalityState.IrrevocablyFinal);
        verdict.EligibleState.Should().NotBe(OmegaFinalityState.FinalityCandidate);
    }

    // --- §56.8 Contradiction -----------------------------------------------------

    [Fact]
    public async Task Internal_final_conflicting_with_core_ledger_blocks_finality()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        // Internal system claims core posting happened...
        await graph.AppendAsync(KsscpFixture.Evidence(koreId, TruthDimension.CorePosting, EvidenceClass.H), corr);
        // ...but the authoritative destination core ledger contradicts it.
        await graph.AppendAsync(KsscpFixture.Evidence(koreId, TruthDimension.CorePosting, EvidenceClass.B, EvidenceObservation.Contradicted), corr);

        var consensus = _f.Get<IFinalityConsensusEngine>();
        var verdict = await consensus.EvaluateAsync(koreId);

        verdict.Contradictions.Should().NotBeEmpty();
        ((int)verdict.EligibleState).Should().BeLessThan((int)OmegaFinalityState.CorePostingObserved);
        _f.Events.Events.Should().Contain(e => e.EventType == KrptEvents.TruthContradictionDetected);
    }
}
