using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public interface IPdfGenerationService
{
    Task<string?> GeneratePaymentProofPdfAsync(Payment payment);
    Task<string?> GenerateTransferProofPdfAsync(Transfer transfer);
    Task<string?> GenerateVaultStatementPdfAsync(Vault vault, DateTime startDate, DateTime endDate);
    Task<string?> GenerateComprehensiveKipPackAsync(Payment payment);
}
