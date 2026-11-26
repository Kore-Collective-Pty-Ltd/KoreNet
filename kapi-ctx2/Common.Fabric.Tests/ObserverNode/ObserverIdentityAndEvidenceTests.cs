using Common.Fabric.ObserverNode.Models;
using Xunit;

namespace Common.Fabric.Tests.ObserverNode;

public sealed class ObserverIdentityAndEvidenceTests
{
    private static readonly DateTimeOffset Now = new(2026, 8, 18, 12, 0, 0, TimeSpan.Zero);

    private static ObserverIdentity Identity(
        string observer = "obs-1",
        string node = "node-za-01",
        string trustDomain = "korenet-observer-za") =>
        new(observer, node, "SBZAZAJJ/ZA", trustDomain,
            new ObserverAttestation(Now, "mtls-workload-identity", "attestation-ref-1"),
            "kv://service/obs-1", "kv://endpoint/obs-1");

    private static ObservedEvidence Evidence(
        string id,
        string subject,
        string observer,
        ProvenanceClass provenance,
        EvidenceKind kind = EvidenceKind.PaymentStatusMessage) =>
        new(id, observer, subject, kind, "SRCBBIC0", provenance, new string('c', 64),
            Now, Now.AddSeconds(5), "iso20022-pacs", $"raw://{id}");

    [Fact]
    public void Identity_Valid_WhenAllRequiredFieldsPresent()
    {
        Assert.True(Identity().IsValid);
        Assert.Empty(Identity().Validate());
    }

    [Fact]
    public void Identity_Invalid_WithoutNodeId()
    {
        var identity = Identity() with { NodeId = "" };
        Assert.False(identity.IsValid);
        Assert.Contains(identity.Validate(), e => e.Contains("NodeId"));
        Assert.Throws<ArgumentException>(identity.EnsureValid);
    }

    [Fact]
    public void Identity_Invalid_WithoutTrustDomain()
    {
        var identity = Identity() with { TrustDomain = " " };
        Assert.False(identity.IsValid);
        Assert.Contains(identity.Validate(), e => e.Contains("TrustDomain"));
    }

    [Fact]
    public void Identity_Invalid_WhenAttestationLacksEvidenceRef()
    {
        var identity = Identity() with
        {
            Attestation = new ObserverAttestation(Now, "mtls-workload-identity", ""),
        };
        Assert.False(identity.IsValid);
    }

    [Fact]
    public void Corroborates_DifferentProvenanceAndObserver_SameSubject_CompatibleKind()
    {
        var bank = Evidence("a", "uetr-1", "bank-feed", ProvenanceClass.BankOriginated);
        var observer = Evidence("b", "uetr-1", "observer-1", ProvenanceClass.IndependentObserver,
            EvidenceKind.SettlementStatus);

        Assert.True(bank.Corroborates(observer));
        Assert.True(observer.Corroborates(bank));
    }

    [Fact]
    public void Corroborates_SameProvenanceClass_NeverCorroborates()
    {
        var first = Evidence("a", "uetr-1", "observer-1", ProvenanceClass.IndependentObserver);
        var second = Evidence("b", "uetr-1", "observer-2", ProvenanceClass.IndependentObserver);

        Assert.False(first.Corroborates(second));
    }

    [Fact]
    public void Corroborates_SameObserver_NeverCorroborates()
    {
        // Same observer node, different provenance classes is still one origin.
        var first = Evidence("a", "uetr-1", "observer-1", ProvenanceClass.BankOriginated);
        var second = Evidence("b", "uetr-1", "observer-1", ProvenanceClass.IndependentObserver);

        Assert.False(first.Corroborates(second));
    }

    [Fact]
    public void Corroborates_DifferentSubject_NeverCorroborates()
    {
        var first = Evidence("a", "uetr-1", "bank-feed", ProvenanceClass.BankOriginated);
        var second = Evidence("b", "uetr-2", "observer-1", ProvenanceClass.IndependentObserver);

        Assert.False(first.Corroborates(second));
    }

    [Fact]
    public void Corroborates_IncompatibleKinds_NeverCorroborates()
    {
        // A statement line and a heartbeat describe different dimensions.
        var statement = Evidence("a", "uetr-1", "bank-feed", ProvenanceClass.BankOriginated,
            EvidenceKind.BankStatementLine);
        var heartbeat = Evidence("b", "uetr-1", "observer-1", ProvenanceClass.IndependentObserver,
            EvidenceKind.NodeHeartbeat);

        Assert.False(statement.Corroborates(heartbeat));
        Assert.False(ObservedEvidence.AreKindsCompatible(
            EvidenceKind.BankStatementLine, EvidenceKind.NodeHeartbeat));
        Assert.True(ObservedEvidence.AreKindsCompatible(
            EvidenceKind.PaymentStatusMessage, EvidenceKind.SettlementStatus));
    }

    [Fact]
    public void Evidence_Validate_RequiresNamedSourceAndHash()
    {
        var noSource = Evidence("a", "uetr-1", "observer-1", ProvenanceClass.BankOriginated)
            with { Source = "" };
        Assert.Contains(noSource.Validate(), e => e.Contains("Source"));

        var badHash = Evidence("a", "uetr-1", "observer-1", ProvenanceClass.BankOriginated)
            with { PayloadHash = "xyz" };
        Assert.Contains(badHash.Validate(), e => e.Contains("PayloadHash"));

        Assert.Empty(Evidence("a", "uetr-1", "observer-1", ProvenanceClass.BankOriginated).Validate());
    }

    [Fact]
    public void ObservationScope_ChannelRestriction_IsHonoured()
    {
        var scoped = new ObservationScope("SBZAZAJJ", "ZA", ["swift-mt", "sftp-statement"]);
        Assert.True(scoped.CoversChannel("swift-mt"));
        Assert.False(scoped.CoversChannel("internal-bus"));

        var unrestricted = new ObservationScope("SBZAZAJJ");
        Assert.True(unrestricted.CoversChannel("internal-bus"));
    }
}
