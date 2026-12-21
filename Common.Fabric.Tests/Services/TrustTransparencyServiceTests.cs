using Common.Fabric.Services;
using Xunit;

namespace Common.Fabric.Tests.Services;

public sealed class TrustTransparencyServiceTests
{
    private readonly TrustTransparencyService _service = new();

    [Fact]
    public void PublicViewExcludesRestrictedEvidenceAndRedactsSensitiveFields()
    {
        var catalogue = _service.BuildCatalogue("corr", "cause", "public",
            [Item("PUB", EvidenceDisclosureClass.Public), Item("REG", EvidenceDisclosureClass.Regulator)]);
        Assert.Single(catalogue.Items);
        Assert.Equal("[REDACTED]", catalogue.Items[0].Attributes["token"]);
    }

    [Fact]
    public void RegulatorViewIncludesPartnerAndRegulatorButNotInternal()
    {
        var catalogue = _service.BuildCatalogue("corr", "cause", "regulator",
            [Item("PART", EvidenceDisclosureClass.Partner), Item("REG", EvidenceDisclosureClass.Regulator),
             Item("INT", EvidenceDisclosureClass.Internal)]);
        Assert.Equal(2, catalogue.Items.Count);
    }

    [Fact]
    public void CatalogueIsDeterministicAndRejectsInvalidHashes()
    {
        var items = new[] { Item("B", EvidenceDisclosureClass.Public), Item("A", EvidenceDisclosureClass.Public) };
        var first = _service.BuildCatalogue("corr", "cause", "public", items);
        var second = _service.BuildCatalogue("corr", "cause", "public", items.Reverse().ToArray());
        Assert.Equal(first.CatalogueSha256, second.CatalogueSha256);
        Assert.Throws<ArgumentException>(() => _service.BuildCatalogue("corr", "cause", "public",
            [Item("BAD", EvidenceDisclosureClass.Public) with { EvidenceSha256 = "bad" }]));
    }

    private static TransparencyEvidenceItem Item(string id, EvidenceDisclosureClass classification) => new()
    {
        EvidenceId = id, EvidenceType = "control-attestation", Status = "PASS",
        GeneratedAtUtc = new DateTime(2026, 7, 11, 12, 0, 0, DateTimeKind.Utc),
        EvidenceSha256 = new string('a', 64), DisclosureClass = classification,
        Attributes = new Dictionary<string, string> { ["summary"] = "verified", ["token"] = "sensitive" }
    };
}