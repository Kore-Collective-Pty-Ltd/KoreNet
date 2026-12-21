using FluentAssertions;
using KoreNet.OmegaEngine.Harmonic;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class HarmonicSealTests
{
    private static readonly HarmonicSealService Seals = new();
    private static readonly DateTimeOffset Now = new(2026, 10, 29, 12, 0, 0, TimeSpan.Zero);

    [Fact]
    public void Seal_commits_to_all_fields_and_verifies()
    {
        var seal = Seals.Create(
            SealTier.H1_Evidence, ["ev-1", "ev-2"], ["l-1"], ["dep-1"],
            "policy-x", "authority-y", ["sig-1"], "tx:1", ["scope-limited"], null, Now);

        seal.EvidenceRoot.Should().HaveLength(64);
        seal.Commitment.Should().HaveLength(64);
        Seals.Verify(seal).Should().BeTrue();
        Seals.Verify(seal with { Scope = "tampered" }).Should().BeFalse();
    }

    [Fact]
    public void Alignment_requires_all_twelve_dimensions_aligned()
    {
        var dims = AlignmentVector.Required.ToDictionary(d => d, _ => AlignmentState.Aligned);
        new AlignmentVector(dims).FullyAligned.Should().BeTrue();

        dims["settlement"] = AlignmentState.Unknown;
        var v = new AlignmentVector(dims);
        v.FullyAligned.Should().BeFalse("unknown is not alignment");
        v.Misaligned.Should().Contain("settlement");
    }

    [Fact]
    public void Recursive_seal_preserves_constituent_evidence_and_limitations()
    {
        var h0 = Seals.Create(SealTier.H0_Observation, ["ev-a"], ["l-a"], [],
            "p", "a", ["s1"], "tx:1", ["obs-only"], null, Now);
        var h1 = Seals.Create(SealTier.H1_Evidence, ["ev-b"], ["l-b"], [],
            "p", "a", ["s1"], "tx:1", ["no-external-conf"], null, Now);

        var parent = Seals.Compose([h0, h1], SealTier.H2_Reconciliation,
            "account:1", ["s1", "s2"], null, Now);

        parent.ConstituentSealIds.Should().BeEquivalentTo([h0.SealId, h1.SealId]);
        parent.Limitations.Should().BeEquivalentTo(["obs-only", "no-external-conf"],
            "limitations propagate upward — a parent seal never hides them");
        parent.EvidenceRoot.Should().Be(HarmonicSealService.Root([h0.Commitment, h1.Commitment]));
    }

    [Fact]
    public void Homega_requires_the_complete_h0_to_h5_set()
    {
        var h0 = Seals.Create(SealTier.H0_Observation, ["e"], ["l"], [], "p", "a", ["s"], "t", [], null, Now);
        var h1 = Seals.Create(SealTier.H1_Evidence, ["e"], ["l"], [], "p", "a", ["s"], "t", [], null, Now);

        var act = () => Seals.Compose([h0, h1], SealTier.HOmega_Composite, "t", ["s"], null, Now);
        act.Should().Throw<InvalidOperationException>().WithMessage("*H0*");
    }

    [Fact]
    public void Homega_composes_over_complete_constituents()
    {
        var tiers = Enum.GetValues<SealTier>().Where(t => t != SealTier.HOmega_Composite).ToList();
        var constituents = tiers.Select(t =>
            Seals.Create(t, ["e"], ["l"], [], "p", "a", ["s"], "scope", [], null, Now)).ToList();

        var omega = Seals.Compose(constituents, SealTier.HOmega_Composite, "network", ["s"], null, Now);
        omega.Tier.Should().Be(SealTier.HOmega_Composite);
        Seals.Verify(omega).Should().BeTrue();
    }

    [Fact]
    public void Compose_rejects_tampered_constituents()
    {
        var h0 = Seals.Create(SealTier.H0_Observation, ["e"], ["l"], [], "p", "a", ["s"], "t", [], null, Now);
        var tampered = h0 with { Scope = "forged" };
        var act = () => Seals.Compose([tampered], SealTier.H1_Evidence, "t", ["s"], null, Now);
        act.Should().Throw<InvalidOperationException>();
    }
}
