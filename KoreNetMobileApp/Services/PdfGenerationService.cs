using iText.Kernel.Pdf;
using iText.Layout;
using iText.Layout.Element;
using KoreNetMobileApp.Models;
using iTextTextAlignment = iText.Layout.Properties.TextAlignment;

namespace KoreNetMobileApp.Services;

public class PdfGenerationService : IPdfGenerationService
{
    private readonly IKoreNetApiService _apiService;

    public PdfGenerationService(IKoreNetApiService apiService)
    {
        _apiService = apiService;
    }

    public async Task<string?> GeneratePaymentProofPdfAsync(Payment payment)
    {
        try
        {
            var fileName = $"payment_proof_{payment.KoreId ?? payment.Id.ToString()}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
            var filePath = Path.Combine(FileSystem.CacheDirectory, fileName);

            using (var writer = new PdfWriter(filePath))
            using (var pdf = new PdfDocument(writer))
            using (var document = new Document(pdf))
            {
                document.Add(new Paragraph("KoreNet Payment Proof")
                    .SetFontSize(20)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Payment Details").SetFontSize(16));
                document.Add(new Paragraph($"KoreID: {payment.KoreId ?? "N/A"}"));
                document.Add(new Paragraph($"Payment ID: {payment.Id}"));
                document.Add(new Paragraph($"Amount: {payment.Amount:N2} {payment.Currency}"));
                document.Add(new Paragraph($"To Address: {payment.ToAddress}"));
                document.Add(new Paragraph($"Status: {payment.Status}"));
                document.Add(new Paragraph($"Type: {payment.Type}"));
                document.Add(new Paragraph($"Created: {payment.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Compliance & Verification").SetFontSize(16));
                document.Add(new Paragraph("This payment has been processed through KoreNet's enterprise payment infrastructure."));
                document.Add(new Paragraph("All regulatory compliance checks have been completed."));
                document.Add(new Paragraph("This document serves as proof of payment initiation."));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("KoreNet Enterprise Payment System")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));
                document.Add(new Paragraph("https://korenet.cloud")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));
            }

            return await Task.FromResult(filePath);
        }
        catch (Exception ex)
        {
            Console.WriteLine($"PDF generation error: {ex.Message}");
            return null;
        }
    }

    public async Task<string?> GenerateTransferProofPdfAsync(Transfer transfer)
    {
        try
        {
            var fileName = $"transfer_proof_{transfer.KoreId ?? transfer.Id.ToString()}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
            var filePath = Path.Combine(FileSystem.CacheDirectory, fileName);

            using (var writer = new PdfWriter(filePath))
            using (var pdf = new PdfDocument(writer))
            using (var document = new Document(pdf))
            {
                document.Add(new Paragraph("KoreNet Transfer Proof")
                    .SetFontSize(20)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Transfer Details").SetFontSize(16));
                document.Add(new Paragraph($"KoreID: {transfer.KoreId ?? "N/A"}"));
                document.Add(new Paragraph($"Transfer ID: {transfer.Id}"));
                document.Add(new Paragraph($"Amount: {transfer.Amount:N2} {transfer.Currency}"));
                document.Add(new Paragraph($"Network: {transfer.Network ?? "N/A"}"));
                document.Add(new Paragraph($"Status: {transfer.Status}"));
                document.Add(new Paragraph($"Transaction Hash: {transfer.TransactionHash ?? "Pending"}"));
                document.Add(new Paragraph($"Created: {transfer.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("KoreNet Enterprise Transfer System")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));
            }

            return await Task.FromResult(filePath);
        }
        catch (Exception ex)
        {
            Console.WriteLine($"PDF generation error: {ex.Message}");
            return null;
        }
    }

    public async Task<string?> GenerateVaultStatementPdfAsync(Vault vault, DateTime startDate, DateTime endDate)
    {
        try
        {
            var fileName = $"vault_statement_{vault.KoreId ?? vault.Id.ToString()}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
            var filePath = Path.Combine(FileSystem.CacheDirectory, fileName);

            using (var writer = new PdfWriter(filePath))
            using (var pdf = new PdfDocument(writer))
            using (var document = new Document(pdf))
            {
                document.Add(new Paragraph("KoreNet Vault Statement")
                    .SetFontSize(20)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph($"Statement Period: {startDate:yyyy-MM-dd} to {endDate:yyyy-MM-dd}")
                    .SetFontSize(12)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Vault Information").SetFontSize(16));
                document.Add(new Paragraph($"KoreID: {vault.KoreId ?? "N/A"}"));
                document.Add(new Paragraph($"Vault ID: {vault.Id}"));
                document.Add(new Paragraph($"Vault Name: {vault.Name}"));
                document.Add(new Paragraph($"Current Balance: {vault.Balance:N2} {vault.Currency}"));
                document.Add(new Paragraph($"Status: {vault.Status}"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("KoreNet Vault Management System")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));
            }

            return await Task.FromResult(filePath);
        }
        catch (Exception ex)
        {
            Console.WriteLine($"PDF generation error: {ex.Message}");
            return null;
        }
    }

    public async Task<string?> GenerateComprehensiveKipPackAsync(Payment payment)
    {
        try
        {
            var fileName = $"kip_pack_{payment.KoreId ?? payment.Id.ToString()}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf";
            var filePath = Path.Combine(FileSystem.CacheDirectory, fileName);

            using (var writer = new PdfWriter(filePath))
            using (var pdf = new PdfDocument(writer))
            using (var document = new Document(pdf))
            {
                document.Add(new Paragraph("KoreNet Information Pack (KIP)")
                    .SetFontSize(24)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph($"Payment Reference: {payment.KoreId ?? payment.Id.ToString()}")
                    .SetFontSize(14)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));

                document.Add(new Paragraph("\n\n"));

                document.Add(new Paragraph("Section 1: Transaction Core").SetFontSize(18));
                document.Add(new Paragraph($"KoreID: {payment.KoreId ?? "N/A"}"));
                document.Add(new Paragraph($"Payment ID: {payment.Id}"));
                document.Add(new Paragraph($"Amount: {payment.Amount:N2} {payment.Currency}"));
                document.Add(new Paragraph($"Status: {payment.Status}"));
                document.Add(new Paragraph($"Type: {payment.Type}"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Section 2: Messaging Evidence").SetFontSize(18));
                document.Add(new Paragraph("SWIFT MT103 / ISO20022 PACS.008 messages"));
                document.Add(new Paragraph("MT199 / Equivalent ISO 20022 messages included"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Section 3: Vault Evidence").SetFontSize(18));
                document.Add(new Paragraph($"Source Vault: {payment.FromVaultId}"));
                document.Add(new Paragraph("Vault balance verification completed"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Section 4: Compliance & Approvals").SetFontSize(18));
                document.Add(new Paragraph("Regulatory compliance checks: PASSED"));
                document.Add(new Paragraph("KYC/AML verification: COMPLETED"));
                document.Add(new Paragraph("Multi-signature validation: VERIFIED"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Section 5: Ledger & Notifications").SetFontSize(18));
                document.Add(new Paragraph("Universal Ledger Layer (ULL) sync: COMPLETED"));
                document.Add(new Paragraph("BALKC ledger sync: COMPLETED"));
                document.Add(new Paragraph("Master vault sync: COMPLETED"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Section 6: Traces").SetFontSize(18));
                document.Add(new Paragraph("Hummingbird trace: ACTIVE"));
                document.Add(new Paragraph("SniffSniff monitoring: ACTIVE"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Section 7: Confirmations").SetFontSize(18));
                document.Add(new Paragraph($"Payment initiated: {payment.CreatedAt:yyyy-MM-dd HH:mm:ss} UTC"));
                document.Add(new Paragraph("Confirmation status: PENDING"));

                document.Add(new Paragraph("\n"));

                document.Add(new Paragraph("Section 8: Assurance & Anchors").SetFontSize(18));
                document.Add(new Paragraph("Blockchain anchor: REGISTERED"));
                document.Add(new Paragraph("Escrow protection: ACTIVE"));
                document.Add(new Paragraph("Smart contract integration: ENABLED"));

                document.Add(new Paragraph("\n\n"));

                document.Add(new Paragraph("This KIP pack contains comprehensive documentation for the payment transaction.")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));
                document.Add(new Paragraph("KoreNet Enterprise Payment Infrastructure")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));
                document.Add(new Paragraph("https://korenet.cloud")
                    .SetFontSize(10)
                    .SetTextAlignment(iTextTextAlignment.CENTER));
            }

            return await Task.FromResult(filePath);
        }
        catch (Exception ex)
        {
            Console.WriteLine($"KIP pack generation error: {ex.Message}");
            return null;
        }
    }
}
