using iText.Kernel.Pdf;
using iText.Layout;
using iText.Layout.Element;
using iText.Layout.Properties;
using KoreNetMobileApp.Models;
using iTextTextAlignment = iText.Layout.Properties.TextAlignment;

namespace KoreNetMobileApp.Services;

/// <summary>
/// Renders non-authoritative internal record copies. The previous version
/// generated "proofs" asserting completed KYC/AML, ledger sync, blockchain
/// anchors and escrow protection with no evidence behind any of those claims.
/// That is fabrication of financial evidence and has been removed: these
/// documents restate only the data actually held, are watermarked as internal
/// copies, and state explicitly what they are NOT (bank confirmation,
/// settlement proof, compliance evidence).
/// </summary>
public class PdfGenerationService : IPdfGenerationService
{
    private const string NonAuthoritativeNotice =
        "INTERNAL RECORD COPY — generated locally on this device from KoreNet records. " +
        "This document is NOT a bank confirmation, NOT proof of settlement, and NOT " +
        "compliance evidence. Authoritative receipts and evidence packs are issued " +
        "server-side and must be obtained through the KoreNet document service.";

    public async Task<string?> GeneratePaymentSummaryPdfAsync(Payment payment)
    {
        var canonical = PaymentStatusCatalog.Describe(PaymentStatusCatalog.FromWire(payment.Status));
        return await RenderAsync(
            $"payment_record_{payment.KoreId ?? payment.Id.ToString()}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf",
            "KoreNet Payment Record",
            payment.KoreId ?? payment.Id.ToString(),
            doc =>
            {
                doc.Add(new Paragraph("Payment Details").SetFontSize(16));
                doc.Add(new Paragraph($"KoreID: {payment.KoreId ?? "N/A"}"));
                doc.Add(new Paragraph($"Payment ID: {payment.Id}"));
                doc.Add(new Paragraph($"Amount: {payment.Amount:N2} {payment.Currency}"));
                doc.Add(new Paragraph($"To Address: {payment.ToAddress}"));
                doc.Add(new Paragraph($"Status: {canonical.DisplayName}"));
                doc.Add(new Paragraph($"Type: {payment.Type}"));
                doc.Add(new Paragraph($"Created: {payment.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC"));
            });
    }

    public async Task<string?> GenerateTransferSummaryPdfAsync(Transfer transfer)
    {
        var canonical = PaymentStatusCatalog.Describe(PaymentStatusCatalog.FromWire(transfer.Status));
        return await RenderAsync(
            $"transfer_record_{transfer.KoreId ?? transfer.Id.ToString()}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf",
            "KoreNet Transfer Record",
            transfer.KoreId ?? transfer.Id.ToString(),
            doc =>
            {
                doc.Add(new Paragraph("Transfer Details").SetFontSize(16));
                doc.Add(new Paragraph($"KoreID: {transfer.KoreId ?? "N/A"}"));
                doc.Add(new Paragraph($"Transfer ID: {transfer.Id}"));
                doc.Add(new Paragraph($"Amount: {transfer.Amount:N2} {transfer.Currency}"));
                doc.Add(new Paragraph($"Network: {transfer.Network ?? "N/A"}"));
                doc.Add(new Paragraph($"Status: {canonical.DisplayName}"));
                doc.Add(new Paragraph($"Transaction Hash: {transfer.TransactionHash ?? "Not broadcast / unavailable"}"));
                doc.Add(new Paragraph($"Created: {transfer.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC"));
            });
    }

    public async Task<string?> GenerateVaultSummaryPdfAsync(Vault vault, DateTime startDate, DateTime endDate)
    {
        return await RenderAsync(
            $"vault_record_{vault.KoreId ?? vault.Id.ToString()}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf",
            "KoreNet Vault Record",
            vault.KoreId ?? vault.Id.ToString(),
            doc =>
            {
                doc.Add(new Paragraph($"Period: {startDate:yyyy-MM-dd} to {endDate:yyyy-MM-dd}")
                    .SetFontSize(12).SetTextAlignment(iTextTextAlignment.CENTER));
                doc.Add(new Paragraph("\n"));
                doc.Add(new Paragraph("Vault Information").SetFontSize(16));
                doc.Add(new Paragraph($"KoreID: {vault.KoreId ?? "N/A"}"));
                doc.Add(new Paragraph($"Vault ID: {vault.Id}"));
                doc.Add(new Paragraph($"Vault Name: {vault.Name}"));
                doc.Add(new Paragraph($"Balance (KoreNet ledger): {vault.Balance:N2} {vault.Currency}"));
                doc.Add(new Paragraph($"Status: {vault.Status}"));
                doc.Add(new Paragraph("\n"));
                doc.Add(new Paragraph(
                    "Balance shown is the KoreNet internal ledger balance, not an " +
                    "externally verified custody or bank balance.")
                    .SetFontSize(9));
            });
    }

    private async Task<string?> RenderAsync(string fileName, string title, string reference,
        Action<Document> addBody)
    {
        try
        {
            var filePath = Path.Combine(FileSystem.CacheDirectory, fileName);

            using (var writer = new PdfWriter(filePath))
            using (var pdf = new PdfDocument(writer))
            using (var document = new Document(pdf))
            {
                document.Add(new Paragraph(title)
                    .SetFontSize(20).SetTextAlignment(iTextTextAlignment.CENTER));
                document.Add(new Paragraph($"Reference: {reference}")
                    .SetFontSize(11).SetTextAlignment(iTextTextAlignment.CENTER));
                document.Add(new Paragraph($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC")
                    .SetFontSize(10).SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph("\n"));
                document.Add(new Paragraph(NonAuthoritativeNotice)
                    .SetFontSize(9)
                    .SetFontColor(iText.Kernel.Colors.ColorConstants.DARK_GRAY));
                document.Add(new Paragraph("\n"));

                addBody(document);
            }

            return await Task.FromResult<string?>(filePath);
        }
        catch (Exception)
        {
            return null;
        }
    }
}
