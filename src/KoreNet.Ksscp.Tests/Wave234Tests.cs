using FluentAssertions;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Finality;
using KoreNet.Ksscp.Monetary;
using KoreNet.Ksscp.Onboarding;
using KoreNet.Ksscp.Registry;
using KoreNet.Ksscp.Security;
using KoreNet.Ksscp.Trust;
using Xunit;

namespace KoreNet.Ksscp.Tests;

public class Wave234Tests : IClassFixture<KsscpFixture>
{
    private readonly KsscpFixture _f;
    public Wave234Tests(KsscpFixture f) => _f = f;

    private static TruthObservation Obs(string koreId, EvidenceClass cls,
        EvidenceObservation state = EvidenceObservation.Confirmed) => new()
    {
        KoreId = koreId, InstitutionId = "BANK-ZA-01", SourceSystem = "test",
        AuthorityClass = cls, ObservedState = state, ObservedAt = DateTimeOffset.UtcNow,
        Jurisdiction = "ZA", Signature = "sig", ReferenceId = "REF-1"
    };

    private async Task<(string nodeId, string pairingId, string delegationId)> SeedTrustedNode()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        var node = KsscpFixture.BankNode() with
        {
            Capabilities = new HashSet<string> { "payment_receive", "ledger_observation", "grpc" }
        };
        await reg.Node.PutAsync(node.NodeId, node, corr);
        await reg.Mandate.PutAsync("M-1",
            KsscpFixture.BankMandate("M-1", "BANK-ZA-01", "payments", "ledger", "ops", "nostro"), corr);
        await reg.Delegation.PutAsync("D-1",
            KsscpFixture.BankDelegation("D-1", "M-1", "BANK-ZA-01", node.NodeId,
                ["payment_receive", "ledger_observation", "ops_comms", "send", "nostro_access"],
                ["payments", "ledger", "ops", "nostro"]), corr);
        var pairing = new NodePairingIdentity
        {
            PairingId = "P-1", BankNodeId = node.NodeId, EdgeNodeId = "EDGE-1",
            BankTenantId = node.TenantId, KoreTenantId = "korenet",
            TrustAnchorId = "KORENATION-TRUST-ANCHOR-1",
            MandateId = "M-1", DelegationId = "D-1", PairingCertificate = "thumb-bank-node",
            AllowedOperations = new HashSet<string> { "payment_receive", "ledger_observation" },
            AllowedCommunicationScopes = new HashSet<string> { "ops", "send", "receive" },
            AllowedLedgerScopes = new HashSet<string> { "ledger_observation", "nostro" },
            AllowedSettlementScopes = new HashSet<string>(),
            Jurisdiction = "ZA",
            ExpiresAt = DateTimeOffset.UtcNow.AddDays(30)
        };
        await reg.Trust.PutAsync(pairing.PairingId, pairing, corr);
        return (node.NodeId, pairing.PairingId, "D-1");
    }

    // --- §28 Security abstraction layer --------------------------------------

    [Fact]
    public async Task Security_layer_permits_delegated_observation_and_denies_undelegated()
    {
        var (nodeId, pairingId, _) = await SeedTrustedNode();
        var sal = _f.Get<IKoreSecurityAbstractionLayer>();

        (await sal.CanObserveLedgerAsync(nodeId, pairingId, "ledger_observation")).Should().BeTrue();
        (await sal.CanAccessNostroAsync(nodeId, pairingId)).Should().BeTrue();
        (await sal.CanRequestSettlementAsync(nodeId, pairingId)).Should().BeFalse(); // not delegated
        (await sal.CanCommunicateWithTreasuryAsync(nodeId, pairingId)).Should().BeFalse(); // ops only
    }

    // --- §29/§30 Cross-tenant trust + local veto -------------------------------

    [Fact]
    public async Task Cross_tenant_trust_is_scope_bound_and_vetoable()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Mandate.PutAsync("M-X", KsscpFixture.BankMandate("M-X", "BANK-ZA-01", "settlement"), corr);
        await reg.Delegation.PutAsync("D-X", KsscpFixture.BankDelegation(
            "D-X", "M-X", "BANK-ZA-01", "KORENATION", ["settlement_request"], ["settlement"]), corr);

        var fabric = _f.Get<ICrossTenantTrustFabric>();
        await fabric.GrantTrustAsync(new TenantTrustRelationship
        {
            RelationshipId = "TTR-1",
            GrantorTenantId = "tenant-bank-za-01",
            GranteeTenantId = "korenet",
            GrantorInstitutionId = "BANK-ZA-01",
            GranteeInstitutionId = "KORENATION",
            Scopes = new HashSet<string> { "settlement" },
            MandateId = "M-X",
            DelegationId = "D-X",
            CreatedAt = DateTimeOffset.UtcNow,
            ExpiresAt = DateTimeOffset.UtcNow.AddDays(30)
        }, corr);

        (await fabric.IsTrustedAsync("tenant-bank-za-01", "korenet", "settlement")).Should().BeTrue();
        (await fabric.IsTrustedAsync("tenant-bank-za-01", "korenet", "payments")).Should().BeFalse();

        // Local veto suspends immediately.
        await fabric.ExerciseLocalVetoAsync("TTR-1", "tenant-bank-za-01", corr);
        (await fabric.IsTrustedAsync("tenant-bank-za-01", "korenet", "settlement")).Should().BeFalse();
    }

    [Fact]
    public async Task Trust_scope_beyond_delegation_is_rejected()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Mandate.PutAsync("M-Y", KsscpFixture.BankMandate("M-Y", "BANK-ZA-01", "payments"), corr);
        await reg.Delegation.PutAsync("D-Y", KsscpFixture.BankDelegation(
            "D-Y", "M-Y", "BANK-ZA-01", "KORENATION", ["payment_receive"], ["payments"]), corr);

        var fabric = _f.Get<ICrossTenantTrustFabric>();
        var act = () => fabric.GrantTrustAsync(new TenantTrustRelationship
        {
            RelationshipId = "TTR-2",
            GrantorTenantId = "t1", GranteeTenantId = "korenet",
            GrantorInstitutionId = "BANK-ZA-01", GranteeInstitutionId = "KORENATION",
            Scopes = new HashSet<string> { "settlement" }, // beyond delegation
            MandateId = "M-Y", DelegationId = "D-Y",
            CreatedAt = DateTimeOffset.UtcNow,
            ExpiresAt = DateTimeOffset.UtcNow.AddDays(30)
        }, corr);

        await act.Should().ThrowAsync<InvalidOperationException>();
    }

    // --- §31/§32 Whitelist + bootstrap ------------------------------------------

    [Fact]
    public async Task Whitelist_pipeline_fails_closed_on_revoked_certificate()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Institution.PutAsync("BANK-ZA-01", new Participant
        {
            ParticipantId = "BANK-ZA-01", Kind = ParticipantKind.Bank,
            DisplayName = "Bank ZA", Jurisdiction = "ZA"
        }, corr);
        await reg.Mandate.PutAsync("M-1", KsscpFixture.BankMandate("M-1", "BANK-ZA-01", "payments"), corr);
        await reg.ApNumber.PutAsync("AP-77", new ApNumberRecord
        { ApNumber = "AP-77", ParticipantId = "BANK-ZA-01", Scheme = "KORENET-AP" }, corr);
        await reg.Certificate.PutAsync("thumb-bank-node", new CertificateRecord
        {
            Thumbprint = "thumb-bank-node", Subject = "CN=bn1", Issuer = "CA",
            NotBefore = DateTimeOffset.UtcNow.AddDays(-1),
            NotAfter = DateTimeOffset.UtcNow.AddDays(365), Revoked = true
        }, corr);

        var svc = _f.Get<IWhitelistAutomationService>();
        var result = await svc.ProcessAsync(new BankOnboardingRequest
        {
            InstitutionId = "BANK-ZA-01", Jurisdiction = "ZA", TenantId = "t1",
            ApNumber = "AP-77", CertificateThumbprint = "thumb-bank-node",
            MandateId = "M-1", BankConsentReference = "CONSENT-1",
            EdgeNodeId = "EDGE-1"
        }, corr);

        result.FailedAtStage.Should().Be("certificate-validated");
        result.Activated.Should().BeFalse();
    }

    [Fact]
    public async Task Bank_bootstrap_reaches_activation_with_full_authority_chain()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Institution.PutAsync("BANK-ZA-01", new Participant
        {
            ParticipantId = "BANK-ZA-01", Kind = ParticipantKind.Bank,
            DisplayName = "Bank ZA", Jurisdiction = "ZA"
        }, corr);
        await reg.Mandate.PutAsync("M-B", KsscpFixture.BankMandate("M-B", "BANK-ZA-01", "payments", "ledger"), corr);
        await reg.ApNumber.PutAsync("AP-88", new ApNumberRecord
        { ApNumber = "AP-88", ParticipantId = "BANK-ZA-01", Scheme = "KORENET-AP" }, corr);
        await reg.Certificate.PutAsync("thumb-bank-node", new CertificateRecord
        {
            Thumbprint = "thumb-bank-node", Subject = "CN=bn1", Issuer = "CA",
            NotBefore = DateTimeOffset.UtcNow.AddDays(-1),
            NotAfter = DateTimeOffset.UtcNow.AddDays(365)
        }, corr);
        await reg.Delegation.PutAsync("D-BANK-ZA-01-NODE",
            KsscpFixture.BankDelegation("D-BANK-ZA-01-NODE", "M-B", "BANK-ZA-01", "BN-BANK-ZA-01",
                ["payment_receive", "ledger_observation"], ["payments", "ledger"]), corr);

        var bootstrap = _f.Get<IBankNodeBootstrap>();
        var result = await bootstrap.BootstrapAsync(new BankOnboardingRequest
        {
            InstitutionId = "BANK-ZA-01", Jurisdiction = "ZA", TenantId = "tenant-bank-za-01",
            ApNumber = "AP-88", CertificateThumbprint = "thumb-bank-node",
            MandateId = "M-B", BankConsentReference = "CONSENT-1",
            RequestedCapabilities = new HashSet<string> { "payment_receive", "ledger_observation" },
            EdgeNodeId = "EDGE-1"
        }, corr);

        result.Activated.Should().BeTrue(result.FailedAtStage ?? "");
        result.PairingId.Should().NotBeNull();
        _f.Events.Events.Should().Contain(e => e.EventType == KrptEvents.TrustNodePaired);
    }

    // --- §23/§24 Monetary layer dispatch ----------------------------------------

    private sealed class RecordingTransport : IMonetaryTransport
    {
        public string TransportName { get; init; } = "servicebus";
        public List<MonetaryLayerEnvelope> Sent { get; } = new();
        public Task<TransportReceipt> SendAsync(MonetaryLayerEnvelope e, CancellationToken ct = default)
        {
            Sent.Add(e);
            return Task.FromResult(new TransportReceipt
            {
                Transport = TransportName,
                Reference = $"SB-{Guid.NewGuid():N}",
                AcceptedAt = DateTimeOffset.UtcNow
            });
        }
    }

    private static MonetaryLayerEnvelope Envelope(string koreId) => new()
    {
        EnvelopeId = $"ENV-{Guid.NewGuid():N}", KoreId = koreId,
        MandateId = "M-1", DelegationId = "D-1",
        SenderInstitution = "BANK-ZA-01", ReceiverInstitution = "KORENATION",
        SenderNode = "BANKNODE-01", ReceiverNode = "EDGE-1",
        SenderTenant = "tenant-bank-za-01", ReceiverTenant = "korenet",
        Jurisdiction = "ZA", MessageClass = MessageClass.Payment,
        InstructionType = "pacs.008", PayloadHash = "hash",
        Signature = "sig", CertificateThumbprint = "thumb-bank-node",
        TrustAnchorId = "KORENATION-TRUST-ANCHOR-1"
    };

    [Fact]
    public async Task Dispatch_produces_proof_of_dispatch_and_event()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Mandate.PutAsync("M-1", KsscpFixture.BankMandate("M-1", "BANK-ZA-01", "payments"), corr);
        await reg.Delegation.PutAsync("D-1", KsscpFixture.BankDelegation(
            "D-1", "M-1", "BANK-ZA-01", "BANKNODE-01", ["payment_send"], ["payments"]), corr);

        var transport = new RecordingTransport();
        var router = _f.Get<IMonetaryLayerRouter>();
        var proof = await router.DispatchAsync(Envelope("KORE-X"), [transport], corr);

        proof.TransportReceipt.Should().NotBeNull();
        transport.Sent.Should().HaveCount(1);
        _f.Events.Events.Should().Contain(e => e.EventType == KrptEvents.CommsDispatched);
    }

    [Fact]
    public async Task Dispatch_without_authority_fails_closed()
    {
        var router = _f.Get<IMonetaryLayerRouter>();
        var act = () => router.DispatchAsync(
            Envelope("KORE-NOAUTH") with { MandateId = "M-MISSING", DelegationId = "D-MISSING" },
            [new RecordingTransport()], KsscpFixture.Correlation());
        await act.Should().ThrowAsync<InvalidOperationException>();
        _f.Events.Events.Should().Contain(e => e.EventType == KrptEvents.CommsFailed);
    }

    // --- §25/§26 Delivery + consumption -----------------------------------------

    [Fact]
    public async Task Viewed_consumption_requires_evidence()
    {
        var svc = _f.Get<IDeliveryEvidenceService>();
        var corr = KsscpFixture.Correlation();

        var act = () => svc.RecordConsumptionAsync(
            "ENV-1", ConsumptionLevel.ViewedByAuthorisedUser, null, null, corr);
        await act.Should().ThrowAsync<InvalidOperationException>();

        var ok = await svc.RecordConsumptionAsync(
            "ENV-1", ConsumptionLevel.ViewedByAuthorisedUser, "audit-session-1", "user-1", corr);
        ok.Level.Should().Be(ConsumptionLevel.ViewedByAuthorisedUser);
    }

    // --- §27 Channel isolation ----------------------------------------------------

    [Fact]
    public async Task Treasury_message_on_ops_channel_is_denied()
    {
        var (nodeId, pairingId, _) = await SeedTrustedNode();
        var authz = _f.Get<IInstitutionalChannelAuthorizer>();

        (await authz.AuthorizeAsync(nodeId, pairingId, InstitutionalChannel.Ops, MessageClass.Treasury))
            .Should().BeFalse();
        (await authz.AuthorizeAsync(nodeId, pairingId, InstitutionalChannel.Ops, MessageClass.Ops))
            .Should().BeTrue();
        // Treasury channel itself requires treasury scope the pairing lacks.
        (await authz.AuthorizeAsync(nodeId, pairingId, InstitutionalChannel.Treasury, MessageClass.Payment))
            .Should().BeFalse();
    }

    // --- §14 Trust anchor ----------------------------------------------------------

    [Fact]
    public async Task Trust_anchor_answers_the_eight_questions()
    {
        var (nodeId, _, delegationId) = await SeedTrustedNode();
        var anchor = _f.Get<IKoreTrustAnchor>();

        var answer = await anchor.InterrogateAsync(nodeId, delegationId, KsscpFixture.Correlation());

        answer.IdentityResolved.Should().BeTrue();
        answer.WhoAreYou.Should().Be(nodeId);
        answer.WhomDoYouRepresent.Should().Be("BANK-ZA-01");
        answer.WhoAuthorisedYou.Should().Be("BANK-ZA-01");
        answer.WhatWereYouAuthorisedToDo.Should().Contain("payment_receive");
        answer.Jurisdiction.Should().Be("ZA");
        answer.DelegationExpires.Should().NotBeNull();
    }

    // --- §37 Canonical identity ------------------------------------------------------

    [Fact]
    public async Task Any_identifier_resolves_to_canonical_identity()
    {
        var svc = _f.Get<ICanonicalTransactionIdentityService>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        await svc.RegisterAsync(new CanonicalTransactionIdentity
        {
            KoreId = koreId, Uetr = "uetr-1", ServiceBusMessageId = "sbm-9"
        }, corr);
        await svc.AmendAsync(koreId, i => i with { CoreJournalId = "CJ-42" }, corr);

        (await svc.CorrelateAsync("uetr-1"))!.CoreJournalId.Should().Be("CJ-42");
        (await svc.CorrelateAsync("sbm-9"))!.KoreId.Should().Be(koreId);
        (await svc.CorrelateAsync("unknown")).Should().BeNull();
    }

    [Fact]
    public async Task Canonical_identifiers_cannot_be_reassigned_or_changed()
    {
        var svc = _f.Get<ICanonicalTransactionIdentityService>();
        var corr = KsscpFixture.Correlation();
        var a = Guid.NewGuid().ToString();
        var b = Guid.NewGuid().ToString();
        var first = new CanonicalTransactionIdentity { KoreId = "KORE-" + a, Uetr = a };
        var second = new CanonicalTransactionIdentity { KoreId = "KORE-" + b, Uetr = b };
        await svc.RegisterAsync(first, corr);
        await svc.RegisterAsync(second, corr);

        Func<Task> duplicate = async () => { await svc.RegisterAsync(second with { Uetr = a }, corr); };
        await duplicate.Should().ThrowAsync<InvalidOperationException>();
        Func<Task> collision = async () => { await svc.AmendAsync(second.KoreId,
            x => x with { ExternalReference = a }, corr); };
        await collision.Should().ThrowAsync<InvalidOperationException>();
        Func<Task> changed = async () => { await svc.AmendAsync(first.KoreId,
            x => x with { Uetr = Guid.NewGuid().ToString() }, corr); };
        await changed.Should().ThrowAsync<InvalidOperationException>();

        (await svc.CorrelateAsync(a))!.Should().Be(first);
        (await svc.CorrelateAsync(b))!.Should().Be(second);
    }

    // --- §43 Suspense + §46 contradiction + §47 certificate -----------------------------

    [Fact]
    public async Task Unverified_adapter_cannot_assert_institutional_credit()
    {
        var adapter = _f.Get<BeneficiaryCreditProofService>();
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var koreId = $"KORE-{Guid.NewGuid():N}";
        var corr = KsscpFixture.Correlation();
        Func<Task> act = async () => { await adapter.SubmitAsync(Obs(koreId, EvidenceClass.B), corr); };
        await act.Should().ThrowAsync<InvalidOperationException>();
        (await graph.GetChainAsync(koreId)).Should().BeEmpty();
        KsscpFixture.Evidence(koreId, TruthDimension.BeneficiaryCredit, (EvidenceClass)999)
            .IsExternal.Should().BeFalse();
    }

    [Fact]
    public async Task Suspense_item_blocks_finality_and_emits_alert()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var suspense = _f.Get<SuspenseLedgerService>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        await suspense.RecordSuspenseItemAsync(Obs(koreId, EvidenceClass.H), "sanctions-hold", corr);

        var verdict = await _f.Get<IFinalityConsensusEngine>().EvaluateAsync(koreId);
        verdict.EligibleState.Should().NotBe(OmegaFinalityState.IrrevocablyFinal);
        _f.Events.Events.Should().Contain(e => e.EventType == KrptEvents.PaymentSuspenseDetected);
    }

    [Fact]
    public async Task Finality_certificate_requires_irrevocably_final_and_chains_merkle()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        foreach (var (dim, cls) in new[]
        {
            (TruthDimension.SourceFunds, EvidenceClass.B), (TruthDimension.Debit, EvidenceClass.B),
            (TruthDimension.RailTransport, EvidenceClass.E), (TruthDimension.DestinationReception, EvidenceClass.F),
            (TruthDimension.BankAcceptance, EvidenceClass.F), (TruthDimension.DestinationLedger, EvidenceClass.B),
            (TruthDimension.CorePosting, EvidenceClass.B), (TruthDimension.BeneficiaryCredit, EvidenceClass.C),
            (TruthDimension.SettlementAssetMovement, EvidenceClass.A), (TruthDimension.Nostro, EvidenceClass.D),
            (TruthDimension.SuspenseClear, EvidenceClass.B), (TruthDimension.Reconciliation, EvidenceClass.C)
        })
            await graph.AppendAsync(KsscpFixture.Evidence(koreId, dim, cls), corr);

        var certSvc = _f.Get<IFinalityCertificateService>();
        var cert = await certSvc.IssueAsync(koreId, "1000000.00", "ZAR", "ZA", "RTGS");

        cert.MerkleRoot.Should().HaveLength(64);
        cert.EvidenceHashes.Should().HaveCount(12);
        cert.KoreNationTrustAnchorId.Should().Be("KORENATION-TRUST-ANCHOR-1");
        _f.Events.Events.Should().Contain(e => e.EventType == KrptEvents.TruthFinalityCertificateIssued);

        // Refuses when evidence is incomplete.
        var koreId2 = $"KORE-{Guid.NewGuid():N}";
        await graph.AppendAsync(KsscpFixture.Evidence(koreId2, TruthDimension.Debit, EvidenceClass.B), corr);
        var act = () => certSvc.IssueAsync(koreId2, "1.00", "ZAR", "ZA", "RTGS");
        await act.Should().ThrowAsync<InvalidOperationException>();
    }

    [Fact]
    public async Task Certificate_proof_references_external_not_internal_evidence()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";
        var internalCredit = await graph.AppendAsync(KsscpFixture.Evidence(koreId,
            TruthDimension.BeneficiaryCredit, EvidenceClass.H), corr);
        foreach (var (dim, cls) in new[]
        {
            (TruthDimension.SourceFunds, EvidenceClass.B), (TruthDimension.Debit, EvidenceClass.B),
            (TruthDimension.RailTransport, EvidenceClass.E), (TruthDimension.DestinationReception, EvidenceClass.F),
            (TruthDimension.BankAcceptance, EvidenceClass.F), (TruthDimension.DestinationLedger, EvidenceClass.B),
            (TruthDimension.CorePosting, EvidenceClass.B), (TruthDimension.BeneficiaryCredit, EvidenceClass.C),
            (TruthDimension.SettlementAssetMovement, EvidenceClass.A), (TruthDimension.Nostro, EvidenceClass.D),
            (TruthDimension.SuspenseClear, EvidenceClass.B), (TruthDimension.Reconciliation, EvidenceClass.C)
        })
            await graph.AppendAsync(KsscpFixture.Evidence(koreId, dim, cls), corr);
        var chain = await graph.GetChainAsync(koreId);
        var externalCredit = chain.Single(e => e.Dimension == TruthDimension.BeneficiaryCredit && e.IsExternal);
        var certificate = await _f.Get<IFinalityCertificateService>()
            .IssueAsync(koreId, "1.00", "ZAR", "ZA", "RTGS");
        certificate.BeneficiaryCreditProof.Should().Be(externalCredit.EvidenceHash);
        certificate.BeneficiaryCreditProof.Should().NotBe(internalCredit.EvidenceHash);
    }

    [Fact]
    public async Task Ledger_observation_and_late_reconciliation_do_not_prove_account_delivery()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";
        foreach (var (dim, cls) in new[]
        {
            (TruthDimension.RailTransport, EvidenceClass.E),
            (TruthDimension.DestinationLedger, EvidenceClass.B),
            (TruthDimension.SettlementAssetMovement, EvidenceClass.A),
            (TruthDimension.Reconciliation, EvidenceClass.C)
        })
            await graph.AppendAsync(KsscpFixture.Evidence(koreId, dim, cls), corr);

        var verdict = await _f.Get<IFinalityConsensusEngine>().EvaluateAsync(koreId);
        verdict.DeliveryWithoutPosting.Should().BeTrue();
        verdict.EligibleState.Should().Be(OmegaFinalityState.DestinationLedgerObserved);
        verdict.MissingDimensions.Should().Contain(TruthDimension.CorePosting);
        verdict.MissingDimensions.Should().Contain(TruthDimension.BeneficiaryCredit);
    }

    // --- §44 Multi-path reconciliation ------------------------------------------------

    [Fact]
    public async Task Multipath_reports_only_evidence_backed_paths()
    {
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var corr = KsscpFixture.Correlation();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        await graph.AppendAsync(KsscpFixture.Evidence(koreId, TruthDimension.SourceFunds, EvidenceClass.B), corr);
        await graph.AppendAsync(KsscpFixture.Evidence(koreId, TruthDimension.Debit, EvidenceClass.B), corr);
        await graph.AppendAsync(KsscpFixture.Evidence(koreId, TruthDimension.RailTransport, EvidenceClass.E), corr);

        var engine = _f.Get<IMultiPathReconciliationEngine>();
        var report = await engine.EvaluateAsync(koreId);

        report.Should().Contain(r => r.Path == "Instruction → Debit" && r.Evidenced);
        report.Should().Contain(r => r.Path == "Instruction → Rail" && r.Evidenced);
        report.Should().Contain(r => r.Path == "Rail → Destination" && !r.Evidenced);
        report.Should().Contain(r => r.Path == "Everything → Finality" && !r.Evidenced);
    }
}
