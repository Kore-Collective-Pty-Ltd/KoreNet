using Common.Fabric.BankAcceptance.Interfaces;
using Common.Fabric.BankAcceptance.Models;
using Common.Fabric.BankAcceptance.Services;
using Xunit;

namespace Common.Fabric.Tests.BankAcceptance;

public sealed class AcceptancePackageBuilderTests
{
    private sealed class FakeSectionProvider : IAcceptancePackageSectionProvider
    {
        private readonly IReadOnlyList<AcceptancePackageSection> _sections;

        public FakeSectionProvider(IReadOnlyList<AcceptancePackageSection> sections) => _sections = sections;

        public Task<IReadOnlyList<AcceptancePackageSection>> GetSectionsAsync(
            string institutionId, CancellationToken ct = default) =>
            Task.FromResult(_sections);
    }

    private static AcceptancePackageSection Section(
        AcceptancePackageSectionType type,
        bool included = true,
        string? contentRef = "content/section",
        string? evidenceRef = null) =>
        new()
        {
            Type = type,
            Title = type.ToString(),
            Included = included,
            ContentRef = contentRef,
            EvidenceRef = evidenceRef
        };

    [Fact]
    public async Task EvidenceRequiredSection_WithoutEvidence_IsNotPublishable()
    {
        var sections = new List<AcceptancePackageSection>
        {
            Section(AcceptancePackageSectionType.Introduction),
            Section(AcceptancePackageSectionType.VerifiedLicenses, evidenceRef: null)
        };
        var builder = new AcceptancePackageBuilder(new FakeSectionProvider(sections), () =>
            new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero));

        var result = await builder.BuildAsync("BANK_ZA");

        Assert.False(result.IsPublishable);
        Assert.False(result.Validation.IsValid);
        var gap = Assert.Single(result.Validation.Gaps);
        Assert.Equal(AcceptancePackageSectionType.VerifiedLicenses, gap.Section);
        Assert.Contains("EvidenceRef", gap.Reason);
    }

    [Fact]
    public async Task EvidenceRequiredSection_WithEvidence_IsPublishable()
    {
        var sections = new List<AcceptancePackageSection>
        {
            Section(AcceptancePackageSectionType.Introduction),
            Section(AcceptancePackageSectionType.VerifiedLicenses, evidenceRef: "fsb-license-4711"),
            Section(AcceptancePackageSectionType.SecurityArchitecture, evidenceRef: "iso27001-cert-2025")
        };
        var builder = new AcceptancePackageBuilder(new FakeSectionProvider(sections));

        var result = await builder.BuildAsync("BANK_ZA");

        Assert.True(result.IsPublishable);
        Assert.Empty(result.Validation.Gaps);
        Assert.Equal("BANK_ZA", result.Package.InstitutionId);
        Assert.Equal(3, result.Package.Sections.Count);
    }

    [Fact]
    public async Task IncludedSection_WithoutContent_IsAGap()
    {
        var sections = new List<AcceptancePackageSection>
        {
            Section(AcceptancePackageSectionType.ProductOverview, contentRef: null)
        };
        var builder = new AcceptancePackageBuilder(new FakeSectionProvider(sections));

        var result = await builder.BuildAsync("BANK_ZA");

        Assert.False(result.IsPublishable);
        var gap = Assert.Single(result.Validation.Gaps);
        Assert.Contains("ContentRef", gap.Reason);
    }

    [Fact]
    public async Task ExcludedEvidenceSection_DoesNotRequireEvidence()
    {
        var sections = new List<AcceptancePackageSection>
        {
            Section(AcceptancePackageSectionType.VerifiedLicenses, included: false, contentRef: null)
        };
        var builder = new AcceptancePackageBuilder(new FakeSectionProvider(sections));

        var result = await builder.BuildAsync("BANK_ZA");

        Assert.True(result.IsPublishable);
    }

    [Fact]
    public async Task MissingSectionTypes_AreReportedInformationally()
    {
        var sections = new List<AcceptancePackageSection>
        {
            Section(AcceptancePackageSectionType.Introduction)
        };
        var builder = new AcceptancePackageBuilder(new FakeSectionProvider(sections));

        var result = await builder.BuildAsync("BANK_ZA");

        Assert.True(result.IsPublishable);
        Assert.DoesNotContain(AcceptancePackageSectionType.Introduction, result.Validation.MissingSectionTypes);
        Assert.Contains(AcceptancePackageSectionType.GoLiveChecklist, result.Validation.MissingSectionTypes);
    }

    [Fact]
    public async Task Sections_AreOrderedByCanonicalTypeOrder()
    {
        var sections = new List<AcceptancePackageSection>
        {
            Section(AcceptancePackageSectionType.GoLiveChecklist),
            Section(AcceptancePackageSectionType.Introduction)
        };
        var builder = new AcceptancePackageBuilder(new FakeSectionProvider(sections));

        var result = await builder.BuildAsync("BANK_ZA");

        Assert.Equal(AcceptancePackageSectionType.Introduction, result.Package.Sections[0].Type);
        Assert.Equal(AcceptancePackageSectionType.GoLiveChecklist, result.Package.Sections[1].Type);
    }
}
