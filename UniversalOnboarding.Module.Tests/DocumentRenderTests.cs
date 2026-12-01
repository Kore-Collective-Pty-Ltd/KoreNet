using System.Text;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// §58 binary artifacts: deterministic PDF bytes, valid PDF structure,
/// content-addressed hashing and tamper detection.
/// </summary>
public class DocumentRenderTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly DocumentRenderService _svc;

    public DocumentRenderTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"doc-render-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _svc = new DocumentRenderService(_db, new AuditFabric(_db, new DsmHasher()));
    }

    public void Dispose() => _db.Dispose();

    private async Task<GeneratedDocumentEntity> SeedDocAsync(string content = "{\"name\":\"Evidence Bank\",\"tier\":\"gold\"}")
    {
        var doc = new GeneratedDocumentEntity
        {
            OnboardingId = "OB-1",
            TenantId = "TEN-1",
            DocType = "application_summary",
            Title = "Application Summary — Evidence Bank",
            Content = content,
            Hash = "abc123",
            Signature = "kv://signing/onboarding-docs"
        };
        _db.Set<GeneratedDocumentEntity>().Add(doc);
        await _db.SaveChangesAsync();
        return doc;
    }

    // ---------------- PdfWriter ----------------

    [Fact]
    public void Write_ProducesValidPdfEnvelope()
    {
        var bytes = PdfWriter.Write("Test Doc", new[] { "line one", "line two" }, "deadbeef");

        Encoding.ASCII.GetString(bytes[..8]).Should().Be("%PDF-1.4");
        Encoding.ASCII.GetString(bytes[^7..]).Should().Contain("%%EOF");
        Encoding.Latin1.GetString(bytes).Should().Contain("startxref");
    }

    [Fact]
    public void Write_IsDeterministic()
    {
        var a = PdfWriter.Write("Doc", new[] { "alpha", "beta" }, "feedcafe");
        var b = PdfWriter.Write("Doc", new[] { "alpha", "beta" }, "feedcafe");
        a.Should().Equal(b);
    }

    [Fact]
    public void Write_Paginates()
    {
        var lines = Enumerable.Range(1, 200).Select(i => $"line {i}").ToList();
        var pdf = Encoding.Latin1.GetString(PdfWriter.Write("Big", lines, "00"));
        pdf.Should().Contain("Page 1 of ");
        pdf.Should().Contain("Page 2 of ");
    }

    // ---------------- render service ----------------

    [Fact]
    public async Task Render_StoresArtifact_WithMatchingHash()
    {
        var doc = await SeedDocAsync();

        var artifact = await _svc.RenderAsync(doc.DocumentId, "tester");

        artifact.Content[..4].Should().Equal("%PDF"u8.ToArray());
        artifact.ContentType.Should().Be("application/pdf");
        artifact.PageCount.Should().BeGreaterThanOrEqualTo(1);
        (await _svc.VerifyHashAsync(artifact.ArtifactId)).Should().BeTrue();
    }

    [Fact]
    public async Task Render_SameDocument_IsByteIdentical()
    {
        var doc = await SeedDocAsync();

        var a = await _svc.RenderAsync(doc.DocumentId, "tester");
        var b = await _svc.RenderAsync(doc.DocumentId, "tester");

        a.Hash.Should().Be(b.Hash);
        a.Content.Should().Equal(b.Content);
    }

    [Fact]
    public async Task Verify_DetectsTamper()
    {
        var doc = await SeedDocAsync();
        var artifact = await _svc.RenderAsync(doc.DocumentId, "tester");

        artifact.Content[100] ^= 0xFF;
        await _db.SaveChangesAsync();

        (await _svc.VerifyHashAsync(artifact.ArtifactId)).Should().BeFalse();
    }

    [Fact]
    public async Task Render_MissingDocument_FailsClosed()
    {
        var act = () => _svc.RenderAsync(Guid.NewGuid(), "tester");
        await act.Should().ThrowAsync<KeyNotFoundException>();
    }
}
