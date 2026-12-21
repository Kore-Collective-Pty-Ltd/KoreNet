using FluentAssertions;
using KoreNet.OmegaEngine.TruthMesh;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class TruthMeshTests
{
    private static TruthObject Sample() => new(
        Version: 1, EventId: "ev-1", TransactionId: "tx-1",
        InstitutionId: "fnb", AccountRef: "acc-1", LedgerRef: "ledger-1",
        Asset: "ZAR", Currency: "ZAR", Amount: 1000.50m,
        Jurisdiction: "ZA", SourceAuthority: "bank-statement",
        EvidenceRefs: ["e2", "e1"], Provenance: ["ingest-1"],
        IdentityRefs: ["koreid-1"],
        ValidFrom: new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero),
        RecordedAt: new DateTimeOffset(2026, 1, 1, 0, 0, 1, TimeSpan.Zero),
        Reconciliation: ReconciliationStatus.Unreconciled,
        Finality: FinalityStatus.Instructed,
        LiquidityClassification: "unverified",
        DependencyRefs: [], CascadeRefs: [], SealRefs: [], GenesisAnchorRefs: []);

    [Fact]
    public void Canonical_serialization_is_deterministic_and_order_insensitive_for_lists()
    {
        var a = Sample();
        var b = a with { EvidenceRefs = ["e1", "e2"] }; // same set, different order
        TruthObjectCommitment.Canonical(a).Should().Be(TruthObjectCommitment.Canonical(b));
        TruthObjectCommitment.Of(a).Should().Be(TruthObjectCommitment.Of(b));
    }

    [Fact]
    public void Commitment_changes_when_any_field_changes()
    {
        var original = TruthObjectCommitment.Of(Sample());
        TruthObjectCommitment.Of(Sample() with { Amount = 1000.51m })
            .Should().NotBe(original);
        TruthObjectCommitment.Of(Sample() with { Version = 2 })
            .Should().NotBe(original);
    }

    [Fact]
    public void Commitment_verifies_against_the_record()
    {
        var t = Sample();
        TruthObjectCommitment.Verify(t, TruthObjectCommitment.Of(t)).Should().BeTrue();
        TruthObjectCommitment.Verify(t, new string('0', 64)).Should().BeFalse();
    }

    [Fact]
    public void Truth_promotion_follows_the_evidence_chain_and_never_skips()
    {
        var t = Sample();
        var observed = t.Promote(TruthClass.Observed, "stmt-ingest");
        observed.Classification.Should().Be(TruthClass.Observed);
        observed.Version.Should().Be(2);
        observed.EvidenceRefs.Should().Contain("stmt-ingest");

        var act = () => t.Promote(TruthClass.SettlementFinal, "fake");
        act.Should().Throw<InvalidOperationException>(
            "finality cannot be reached from Asserted — evidence states may not be skipped");
    }

    [Fact]
    public void Contested_records_can_return_to_reconciled_but_not_jump_to_final()
    {
        var contested = Sample().Promote(TruthClass.Contested, "mismatch-flag");
        contested.Classification.Should().Be(TruthClass.Contested);

        var act = () => contested.Promote(TruthClass.SettlementFinal, "x");
        act.Should().Throw<InvalidOperationException>();
    }

    [Fact]
    public void Json_round_trip_preserves_the_record_and_its_commitment()
    {
        // SqlTruthStore persists object_json and reloads it on startup — the
        // deserialised record must re-verify against its own commitment.
        var t = Sample().Promote(TruthClass.Observed, "stmt-ingest");
        var json = System.Text.Json.JsonSerializer.Serialize(t);
        var back = System.Text.Json.JsonSerializer.Deserialize<TruthObject>(json)!;

        back.EventId.Should().Be(t.EventId);
        back.Version.Should().Be(t.Version);
        back.Classification.Should().Be(t.Classification);
        back.Finality.Should().Be(t.Finality);
        back.EvidenceRefs.Should().Equal(t.EvidenceRefs);
        TruthObjectCommitment.Of(back).Should().Be(TruthObjectCommitment.Of(t));
    }
}
