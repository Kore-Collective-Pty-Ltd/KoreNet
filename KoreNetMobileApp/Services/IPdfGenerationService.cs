using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

/// <summary>
/// Local document rendering. Everything produced here is a NON-AUTHORITATIVE
/// internal record copy — it restates data the app already holds and carries a
/// watermark to that effect. It is never proof of bank credit, settlement or
/// compliance: authoritative receipts and evidence packs are server-issued and
/// fetched through the document service.
/// </summary>
public interface IPdfGenerationService
{
    /// <summary>Internal record copy of a payment's currently-known state.</summary>
    Task<string?> GeneratePaymentSummaryPdfAsync(Payment payment);

    /// <summary>Internal record copy of a transfer's currently-known state.</summary>
    Task<string?> GenerateTransferSummaryPdfAsync(Transfer transfer);

    /// <summary>Internal record copy of a vault's currently-known state.</summary>
    Task<string?> GenerateVaultSummaryPdfAsync(Vault vault, DateTime startDate, DateTime endDate);
}
