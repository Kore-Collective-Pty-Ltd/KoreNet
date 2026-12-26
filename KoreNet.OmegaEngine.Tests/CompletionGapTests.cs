using System.Security.Cryptography;
using KoreNet.OmegaEngine.Engines;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.InfinityMesh;
using KoreNet.OmegaEngine.Orchestration;
using KoreNet.OmegaEngine.Capabilities;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public sealed class JubileeWorkflowTests
{
    private static JubileeWorkflow.RestitutionCase CaseAt(JubileeWorkflow.Stage stage) =>
        new("CASE-1", JubileeWorkflow.Track.Jubilee, "OBL-1", "DEBTOR-1", "CREDITOR-1",
            1000m, "ZAR", stage, Array.Empty<string>());

    private static readonly JubileeWorkflow.CreditorApproval Approval = new(
        "APR-1", "CASE-1", "CREDITOR-1", "LEGAL-AUTH-2026-001", DateTimeOffset.UtcNow, "sig:abc");

    [Fact]
    public void Advance_requires_identity_evidence_for_verify()
    {
        var wf = new JubileeWorkflow();
        var r = wf.Advance(CaseAt(JubileeWorkflow.Stage.Discover), Array.Empty<string>());
        Assert.False(r.Advanced);
        Assert.Equal(JubileeWorkflow.Stage.Halted, r.NewStage);
    }

    [Fact]
    public void Advance_walks_full_path_with_evidence()
    {
        var wf = new JubileeWorkflow();
        var stage = JubileeWorkflow.Stage.Discover;
        var evidencePerStage = new Dictionary<JubileeWorkflow.Stage, string[]>
        {
            [JubileeWorkflow.Stage.Verify] = new[] { "identity:doc-1" },
            [JubileeWorkflow.Stage.Reconcile] = new[] { "reconciliation:rec-1" },
            [JubileeWorkflow.Stage.Eligibility] = Array.Empty<string>(),
            [JubileeWorkflow.Stage.Approve] = Array.Empty<string>(),
            [JubileeWorkflow.Stage.Execute] = new[] { "operator-execution:op-1" },
            [JubileeWorkflow.Stage.Update] = new[] { "ledger-posting:lp-1" },
            [JubileeWorkflow.Stage.FinalVerify] = new[] { "verification:v-1" },
            [JubileeWorkflow.Stage.Seal] = new[] { "harmonic-seal:hs-1" },
        };
        var eligibility = new JubileeEngine.EligibilityDecision("OBL-1", true, "meets criterion");
        while (stage != JubileeWorkflow.Stage.Seal)
        {
            var next = ForwardPath(stage);
            var r = wf.Advance(CaseAt(stage), evidencePerStage[next], Approval, eligibility);
            Assert.True(r.Advanced, r.Reason);
            stage = r.NewStage;
        }
        Assert.Equal(JubileeWorkflow.Stage.Seal, stage);
    }

    private static JubileeWorkflow.Stage ForwardPath(JubileeWorkflow.Stage s) => s switch
    {
        JubileeWorkflow.Stage.Discover => JubileeWorkflow.Stage.Verify,
        JubileeWorkflow.Stage.Verify => JubileeWorkflow.Stage.Reconcile,
        JubileeWorkflow.Stage.Reconcile => JubileeWorkflow.Stage.Eligibility,
        JubileeWorkflow.Stage.Eligibility => JubileeWorkflow.Stage.Approve,
        JubileeWorkflow.Stage.Approve => JubileeWorkflow.Stage.Execute,
        JubileeWorkflow.Stage.Execute => JubileeWorkflow.Stage.Update,
        JubileeWorkflow.Stage.Update => JubileeWorkflow.Stage.FinalVerify,
        _ => JubileeWorkflow.Stage.Seal,
    };

    [Fact]
    public void Approve_stage_fails_closed_without_creditor_approval()
    {
        var wf = new JubileeWorkflow();
        var eligibility = new JubileeEngine.EligibilityDecision("OBL-1", true, "ok");
        var r = wf.Advance(CaseAt(JubileeWorkflow.Stage.Eligibility), Array.Empty<string>(),
            creditorApproval: null, eligibility);
        Assert.False(r.Advanced);
        Assert.Equal(JubileeWorkflow.Stage.Halted, r.NewStage);
        Assert.Contains("creditor-approval", r.Reason);
    }

    [Fact]
    public void RecordRelief_refuses_before_execute()
    {
        var wf = new JubileeWorkflow();
        Assert.Throws<InvalidOperationException>(() =>
            wf.RecordRelief(CaseAt(JubileeWorkflow.Stage.Approve), Approval, DateTimeOffset.UtcNow));
    }

    [Fact]
    public void Track_separation_detects_cross_track_and_duplicates()
    {
        var wf = new JubileeWorkflow();
        var at = DateTimeOffset.UtcNow;
        var entries = new[]
        {
            new JubileeWorkflow.RestitutionLedgerEntry("CASE-1", JubileeWorkflow.Track.Jubilee, 100m, "ZAR", "LA-1", at),
            new JubileeWorkflow.RestitutionLedgerEntry("CASE-1", JubileeWorkflow.Track.Getback, 100m, "ZAR", "LA-1", at),
            new JubileeWorkflow.RestitutionLedgerEntry("CASE-2", JubileeWorkflow.Track.Rrr, 50m, "ZAR", "LA-1", at),
            new JubileeWorkflow.RestitutionLedgerEntry("CASE-2", JubileeWorkflow.Track.Rrr, 50m, "ZAR", "LA-1", at),
        };
        var findings = wf.VerifyTrackSeparation(entries);
        Assert.Equal(2, findings.Count);
    }
}

public sealed class EcdsaSealSignerTests
{
    [Fact]
    public void Sign_and_verify_roundtrip()
    {
        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var signer = new EcdsaP256SealSigner(key, "auditor-1");
        var hash = SHA256.HashData(new byte[] { 1, 2, 3 });
        var sig = signer.Sign(hash);
        Assert.True(signer.Verify(hash, sig));
    }

    [Fact]
    public void Verify_rejects_wrong_hash_and_garbage()
    {
        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var signer = new EcdsaP256SealSigner(key, "auditor-1");
        var hash = SHA256.HashData(new byte[] { 1, 2, 3 });
        var sig = signer.Sign(hash);
        var other = SHA256.HashData(new byte[] { 9, 9, 9 });
        Assert.False(signer.Verify(other, sig));
        Assert.False(signer.Verify(hash, "nothex"));
        Assert.False(signer.Verify(hash, "00"));
    }

    [Fact]
    public void Public_key_only_verifier_verifies_signatures()
    {
        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var signer = new EcdsaP256SealSigner(key, "auditor-1");
        var pubPem = signer.ExportPublicKeyPem();
        using var pubOnly = ECDsa.Create();
        pubOnly.ImportFromPem(pubPem);
        var verifier = new EcdsaP256SealSigner(key, "auditor-1", pubOnly);
        var hash = SHA256.HashData(new byte[] { 4, 5, 6 });
        Assert.True(verifier.Verify(hash, signer.Sign(hash)));
    }
}

public sealed class MeshCustodyTests
{
    private static MeshCustody.Claim Ownership(decimal q) =>
        new("OWN-1", MeshCustody.ClaimKind.Ownership, "ASSET-X", "owner-1", "cust-1", q, "ZAR", null, DateTimeOffset.UtcNow);
    private static MeshCustody.Claim Custody(decimal q) =>
        new("CUS-1", MeshCustody.ClaimKind.Custody, "ASSET-X", "owner-1", "cust-1", q, "ZAR", null, DateTimeOffset.UtcNow);
    private static MeshCustody.Claim Encumbrance(decimal q, string id = "ENC-1") =>
        new(id, MeshCustody.ClaimKind.Encumbrance, "ASSET-X", "owner-1", "cust-1", q, "ZAR", "lien:ref-1", DateTimeOffset.UtcNow);

    [Fact]
    public void Clean_position_holds_invariant()
    {
        var mesh = new MeshCustody();
        mesh.Register(Ownership(1000m));
        mesh.Register(Custody(1000m));
        mesh.Register(Encumbrance(400m));
        var inv = Assert.Single(mesh.VerifyInvariants());
        Assert.True(inv.Holds);
        Assert.Equal(600m, inv.Unencumbered);
        Assert.Empty(mesh.DetectDoubleCounting());
    }

    [Fact]
    public void Over_encumbrance_is_a_violation()
    {
        var mesh = new MeshCustody();
        mesh.Register(Ownership(1000m));
        mesh.Register(Custody(1000m));
        mesh.Register(Encumbrance(1200m));
        var inv = Assert.Single(mesh.VerifyInvariants());
        Assert.False(inv.Holds);
        Assert.Contains("exceed", inv.Violation);
    }

    [Fact]
    public void Missing_ownership_classification_is_not_attestable()
    {
        var mesh = new MeshCustody();
        mesh.Register(Custody(1000m));
        var inv = Assert.Single(mesh.VerifyInvariants());
        Assert.False(inv.Holds);
        Assert.Contains("ownership", inv.Violation);
    }

    [Fact]
    public void Multi_owner_same_asset_flagged_as_double_counting()
    {
        var mesh = new MeshCustody();
        mesh.Register(Ownership(1000m));
        mesh.Register(new MeshCustody.Claim("OWN-2", MeshCustody.ClaimKind.Ownership, "ASSET-X",
            "owner-2", "cust-1", 1000m, "ZAR", null, DateTimeOffset.UtcNow));
        var findings = mesh.DetectDoubleCounting();
        Assert.Single(findings);
        Assert.Contains("double-counting", findings[0]);
    }

    [Fact]
    public void Encumbrance_without_reference_refused()
    {
        var mesh = new MeshCustody();
        Assert.Throws<ArgumentException>(() => mesh.Register(
            new MeshCustody.Claim("ENC-9", MeshCustody.ClaimKind.Encumbrance, "ASSET-X",
                "owner-1", "cust-1", 1m, "ZAR", null, DateTimeOffset.UtcNow)));
    }
}

public sealed class ConvergenceGovernanceTests
{
    private static OmegaTranscendentalService.ArchitectureAssessment AssessmentWith(params (string kind, string detail)[] gaps) =>
        new(gaps.Select(g => new OmegaTranscendentalService.ConvergenceGap(g.kind, g.detail)).ToList(), gaps.Length == 0);

    [Fact]
    public void Propose_classifies_severity_by_gap_kind()
    {
        var gov = new ConvergenceGovernance();
        var actions = gov.Propose(AssessmentWith(
            ("MISSING_ACTUAL", "x absent"), ("DRIFTED", "y drifted"),
            ("DUPLICATE", "z dup"), ("MISSING_DESIRED", "w undesired")));
        Assert.Equal(ConvergenceGovernance.GapSeverity.Critical, actions[0].Severity);
        Assert.Equal(ConvergenceGovernance.GapSeverity.High, actions[1].Severity);
        Assert.Equal(ConvergenceGovernance.GapSeverity.Medium, actions[2].Severity);
        Assert.Equal(ConvergenceGovernance.GapSeverity.Low, actions[3].Severity);
        Assert.All(actions, a => Assert.Equal(ConvergenceGovernance.ActionState.Proposed, a.State));
    }

    [Fact]
    public void Critical_actions_require_signed_approval()
    {
        var gov = new ConvergenceGovernance();
        var action = gov.Propose(AssessmentWith(("MISSING_ACTUAL", "x absent"))).Single();
        var unsigned = new ConvergenceGovernance.GovernanceApproval("REF-1", "approver-1", DateTimeOffset.UtcNow, "");
        Assert.Throws<InvalidOperationException>(() => gov.Approve(action, unsigned));
        var signed = unsigned with { SignatureRef = "sig:1" };
        Assert.Equal(ConvergenceGovernance.ActionState.Approved, gov.Approve(action, signed).State);
    }

    [Fact]
    public void Execution_requires_prior_approval()
    {
        var gov = new ConvergenceGovernance();
        var action = gov.Propose(AssessmentWith(("DRIFTED", "y drifted"))).Single();
        Assert.Throws<InvalidOperationException>(() => gov.BeginExecution(action));
    }

    [Fact]
    public void Full_governed_lifecycle_closes()
    {
        var gov = new ConvergenceGovernance();
        var action = gov.Propose(AssessmentWith(("DRIFTED", "y drifted"))).Single();
        action = gov.Approve(action, new ConvergenceGovernance.GovernanceApproval("REF-1", "approver-1", DateTimeOffset.UtcNow, "sig:1"));
        action = gov.BeginExecution(action);
        action = gov.ExecutionComplete(action, "exec:evidence-1");
        Assert.Equal(ConvergenceGovernance.ActionState.VerificationPending, action.State);
        action = gov.Close(action, AssessmentWith(), "verify:evidence-1");
        Assert.Equal(ConvergenceGovernance.ActionState.Closed, action.State);
    }

    [Fact]
    public void Close_refused_when_gap_still_present()
    {
        var gov = new ConvergenceGovernance();
        var action = gov.Propose(AssessmentWith(("DRIFTED", "y drifted"))).Single();
        action = gov.Approve(action, new ConvergenceGovernance.GovernanceApproval("REF-1", "a", DateTimeOffset.UtcNow, "sig:1"));
        action = gov.BeginExecution(action);
        action = gov.ExecutionComplete(action, "exec:e");
        Assert.Throws<InvalidOperationException>(() =>
            gov.Close(action, AssessmentWith(("DRIFTED", "y drifted")), "verify:e"));
    }
}

public sealed class SealFederationTests
{
    private sealed class FakePeer : SealFederationOrchestrator.IFederationPeer
    {
        private readonly bool _ok;
        public string PeerId { get; }
        public FakePeer(string id, bool ok) { PeerId = id; _ok = ok; }
        public Task<bool> ReceiveAsync(KoreNet.OmegaEngine.Harmonic.HarmonicSeal seal, string? anchorTxHash, CancellationToken ct)
            => Task.FromResult(_ok);
    }

    private static SealFederationOrchestrator Orchestrator(params SealFederationOrchestrator.IFederationPeer[] peers) =>
        new(new HarmonicSealService(), new NullChainAnchorSubmitter(), peers);

    private static Task<SealFederationOrchestrator.FederationReceipt> Run(SealFederationOrchestrator o) =>
        o.OrchestrateAsync("tx-1", new[] { "ev:1" }, new[] { "le:1" }, new[] { "sig:1" },
            "test-scope", "pol", "auth", DateTimeOffset.UtcNow);

    [Fact]
    public async Task All_peers_ack_is_federated()
    {
        var receipt = await Run(Orchestrator(new FakePeer("p1", true), new FakePeer("p2", true)));
        Assert.Equal(SealFederationOrchestrator.FederationOutcome.Federated, receipt.Outcome);
        Assert.Equal(2, receipt.AcknowledgedPeers.Count);
        Assert.Null(receipt.AnchorTxHash); // NullChainAnchorSubmitter — honestly unanchored
    }

    [Fact]
    public async Task One_failing_peer_is_partial_and_named()
    {
        var receipt = await Run(Orchestrator(new FakePeer("p1", true), new FakePeer("p2", false)));
        Assert.Equal(SealFederationOrchestrator.FederationOutcome.Partial, receipt.Outcome);
        Assert.Contains("p2", receipt.FailedPeers);
    }

    [Fact]
    public async Task All_peers_failing_is_failed()
    {
        var receipt = await Run(Orchestrator(new FakePeer("p1", false)));
        Assert.Equal(SealFederationOrchestrator.FederationOutcome.Failed, receipt.Outcome);
    }

    [Fact]
    public async Task Seal_is_integrity_verifiable()
    {
        var seals = new HarmonicSealService();
        KoreNet.OmegaEngine.Harmonic.HarmonicSeal? captured = null;
        var capturing = new DelegatingPeer("cap", s => captured = s);
        var o = new SealFederationOrchestrator(seals, new NullChainAnchorSubmitter(), new[] { capturing });
        await Run(o);
        Assert.NotNull(captured);
        Assert.True(seals.Verify(captured!));
    }

    private sealed class DelegatingPeer : SealFederationOrchestrator.IFederationPeer
    {
        private readonly Action<KoreNet.OmegaEngine.Harmonic.HarmonicSeal> _capture;
        public string PeerId { get; }
        public DelegatingPeer(string id, Action<KoreNet.OmegaEngine.Harmonic.HarmonicSeal> capture) { PeerId = id; _capture = capture; }
        public Task<bool> ReceiveAsync(KoreNet.OmegaEngine.Harmonic.HarmonicSeal seal, string? anchorTxHash, CancellationToken ct)
        { _capture(seal); return Task.FromResult(true); }
    }
}
