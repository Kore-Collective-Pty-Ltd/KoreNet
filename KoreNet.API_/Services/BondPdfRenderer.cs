using System;
using System.IO;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace KoreNet.API.Services
{
    public interface IBondPdfRenderer
    {
        Task<(string pathOrUrl, string sha256Hex)> RenderMarkdownAsync(string koreId, string title, string markdown, string? qrDataUri, CancellationToken ct);
        Task<(string pathOrUrl, string sha256Hex)> RenderCompositeAsync(string koreId, string title, string bondMarkdown, string insuranceMarkdown, string callGuideMarkdown, string verifyGuideMarkdown, string? qrDataUri, CancellationToken ct);
    }

    public sealed class BondPdfRenderer : IBondPdfRenderer
    {
        private readonly IBlobStorageService _blob;
        private readonly IVerificationCacheService _cache;
        private readonly IBrandAssets _assets;

        public BondPdfRenderer(IBlobStorageService blob, IVerificationCacheService cache, IBrandAssets assets)
        {
            _blob = blob;
            _cache = cache;
            _assets = assets;
        }

        public async Task<(string pathOrUrl, string sha256Hex)> RenderMarkdownAsync(string koreId, string title, string markdown, string? qrDataUri, CancellationToken ct)
        {
            var baseDir = AppContext.BaseDirectory;
            var outDir = Path.Combine(baseDir, "bond_certificates");
            Directory.CreateDirectory(outDir);
            var fileName = $"{title}_{DateTime.UtcNow:yyyyMMdd_HHmmss}.pdf";
            var filePath = Path.Combine(outDir, fileName);

            var document = Document.Create(container =>
            {
                container.Page(page =>
                {
                    page.Margin(25);
                    page.Header().Text(title).SemiBold().FontSize(18).FontColor(Colors.Blue.Medium);
                    page.Content().Column(col =>
                    {
                        if (!string.IsNullOrWhiteSpace(qrDataUri))
                        {
                            col.Item().Image(qrDataUri, ImageScaling.FitArea);
                        }
                        col.Item().Text(markdown);
                    });
                    page.Footer().AlignRight().Text($"Generated at (UTC): {DateTime.UtcNow:O}");
                });
            });

            using var ms = new MemoryStream();
            document.GeneratePdf(ms);
            var bytes = ms.ToArray();
            var sha = Convert.ToHexString(SHA256.HashData(bytes));
            await _cache.SavePdfAsync(koreId, bytes, sha);

            await File.WriteAllBytesAsync(filePath, bytes, ct);

            if (_blob.IsConfigured)
            {
                await using var read = File.OpenRead(filePath);
                var url = await _blob.UploadAsync(_blob.GetContainer(), Path.GetFileName(filePath), read, "application/pdf", ct);
                return (!string.IsNullOrWhiteSpace(url) ? url : filePath, sha);
            }

            return (filePath, sha);
        }

        public async Task<(string pathOrUrl, string sha256Hex)> RenderCompositeAsync(string koreId, string title, string bondMarkdown, string insuranceMarkdown, string callGuideMarkdown, string verifyGuideMarkdown, string? qrDataUri, CancellationToken ct)
        {
            var baseDir = AppContext.BaseDirectory;
            var outDir = Path.Combine(baseDir, "bond_certificates");
            Directory.CreateDirectory(outDir);
            var fileName = $"{title}_{DateTime.UtcNow:yyyyMMdd_HHmmss}_COMPOSITE.pdf";
            var filePath = Path.Combine(outDir, fileName);

            var logo = _assets.GetLogoDataUri();
            var callFlow = _assets.GetCallFlowDataUri();
            var verifyFlow = _assets.GetVerifyFlowDataUri();

            var document = Document.Create(container =>
            {
                container.Page(page =>
                {
                    page.Margin(25);
                    page.Header().Row(row =>
                    {
                        if (!string.IsNullOrWhiteSpace(logo))
                            row.ConstantItem(64).Image(logo, ImageScaling.FitArea);
                        row.RelativeItem().Column(col =>
                        {
                            col.Item().Text("Kore Collective Pty Ltd").SemiBold().FontSize(16).FontColor("#0B0F1A");
                            col.Item().Text("info@korecollective.korenet.cloud • www.korecollective.korenet.cloud").FontSize(10);
                        });
                    });
                    page.Content().Column(col =>
                    {
                        col.Item().Text($"{title} — Certificate").SemiBold().FontSize(18).FontColor(Colors.Blue.Medium);
                        col.Item().Row(r =>
                        {
                            r.RelativeItem().Text(bondMarkdown);
                            if (!string.IsNullOrWhiteSpace(qrDataUri))
                                r.ConstantItem(96).Image(qrDataUri, ImageScaling.FitArea);
                        });
                    });
                    page.Footer().AlignCenter().Text(t =>
                    {
                        t.Span("Kore Collective Pty Ltd • Confidential • ");
                        t.CurrentPageNumber();
                        t.Span(" / ");
                        t.TotalPages();
                    });
                });

                container.Page(page =>
                {
                    page.Margin(25);
                    page.Header().Row(row =>
                    {
                        if (!string.IsNullOrWhiteSpace(logo))
                            row.ConstantItem(64).Image(logo, ImageScaling.FitArea);
                        row.RelativeItem().Column(col =>
                        {
                            col.Item().Text("Kore Collective Pty Ltd").SemiBold().FontSize(16).FontColor("#0B0F1A");
                            col.Item().Text("info@korecollective.korenet.cloud • www.korecollective.korenet.cloud").FontSize(10);
                        });
                    });
                    page.Content().Column(col =>
                    {
                        col.Item().Text("Insurance Certificate (Lloyd’s Verification-Format)").SemiBold().FontSize(18);
                        col.Item().Text(insuranceMarkdown);
                    });
                    page.Footer().AlignCenter().Text(t =>
                    {
                        t.Span("Kore Collective Pty Ltd • Confidential • ");
                        t.CurrentPageNumber();
                        t.Span(" / ");
                        t.TotalPages();
                    });
                });

                container.Page(page =>
                {
                    page.Margin(25);
                    page.Header().Row(row =>
                    {
                        if (!string.IsNullOrWhiteSpace(logo))
                            row.ConstantItem(64).Image(logo, ImageScaling.FitArea);
                        row.RelativeItem().Column(col =>
                        {
                            col.Item().Text("Kore Collective Pty Ltd").SemiBold().FontSize(16).FontColor("#0B0F1A");
                            col.Item().Text("info@korecollective.korenet.cloud • www.korecollective.korenet.cloud").FontSize(10);
                        });
                    });
                    page.Content().Column(col =>
                    {
                        col.Item().Text("How to Call the Bond").SemiBold().FontSize(18);
                        col.Item().Text(callGuideMarkdown);
                        if (!string.IsNullOrWhiteSpace(callFlow))
                            col.Item().PaddingTop(8).Image(callFlow, ImageScaling.FitArea);
                    });
                    page.Footer().AlignCenter().Text(t =>
                    {
                        t.Span("Kore Collective Pty Ltd • Confidential • ");
                        t.CurrentPageNumber();
                        t.Span(" / ");
                        t.TotalPages();
                    });
                });

                container.Page(page =>
                {
                    page.Margin(25);
                    page.Header().Row(row =>
                    {
                        if (!string.IsNullOrWhiteSpace(logo))
                            row.ConstantItem(64).Image(logo, ImageScaling.FitArea);
                        row.RelativeItem().Column(col =>
                        {
                            col.Item().Text("Kore Collective Pty Ltd").SemiBold().FontSize(16).FontColor("#0B0F1A");
                            col.Item().Text("info@korecollective.korenet.cloud • www.korecollective.korenet.cloud").FontSize(10);
                        });
                    });
                    page.Content().Column(col =>
                    {
                        col.Item().Text("How to Verify the Bond & Funds").SemiBold().FontSize(18);
                        col.Item().Text(verifyGuideMarkdown);
                        if (!string.IsNullOrWhiteSpace(verifyFlow))
                            col.Item().PaddingTop(8).Image(verifyFlow, ImageScaling.FitArea);
                    });
                    page.Footer().AlignCenter().Text(t =>
                    {
                        t.Span("Kore Collective Pty Ltd • Confidential • ");
                        t.CurrentPageNumber();
                        t.Span(" / ");
                        t.TotalPages();
                    });
                });
            });

            using var ms = new MemoryStream();
            document.GeneratePdf(ms);
            var bytes = ms.ToArray();
            var sha = Convert.ToHexString(SHA256.HashData(bytes));
            await _cache.SavePdfAsync(koreId, bytes, sha);

            await File.WriteAllBytesAsync(filePath, bytes, ct);

            if (_blob.IsConfigured)
            {
                await using var read = File.OpenRead(filePath);
                var url = await _blob.UploadAsync(_blob.GetContainer(), Path.GetFileName(filePath), read, "application/pdf", ct);
                return (!string.IsNullOrWhiteSpace(url) ? url : filePath, sha);
            }

            return (filePath, sha);
        }
    }
}
