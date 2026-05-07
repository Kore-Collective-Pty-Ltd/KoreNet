using System;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IPdfConfirmationService
    {
        Task<string> GenerateMt103PdfAsync(Mt103Document doc, string refId, DateTime utcNow);
        Task<string?> GetPdfPathForTransferAsync(string transferId);
        Task<bool> IsGenerationInProgressAsync(string transferId);
        Task<(bool enqueued, string message)> EnqueueRegenerationAsync(string transferId);
        Task GenerateOrRegenerateAsync(string transferId, CancellationToken ct);
        Task RegisterGeneratedAsync(string transferId, string pdfPath);
        Task<string> GenerateComprehensiveEscrowPackAsync(string escrowId, string uetr, string koreId, decimal amount, string currency, string beneficiaryName, string beneficiaryAccount, string mt103Message, CancellationToken ct = default);
    }
}
