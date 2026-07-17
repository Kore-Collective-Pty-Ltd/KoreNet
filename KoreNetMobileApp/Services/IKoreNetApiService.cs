using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public interface IKoreNetApiService
{
    Task<ApiResponse<List<Vault>>> GetVaultsAsync();
    Task<ApiResponse<Vault>> GetVaultByIdAsync(Guid vaultId);
    Task<ApiResponse<List<Payment>>> GetPaymentsAsync();
    Task<ApiResponse<Payment>> CreatePaymentAsync(Payment payment);
    Task<ApiResponse<Payment>> UpdatePaymentAsync(Payment payment);
    Task<ApiResponse<Transfer>> CreateTransferAsync(Transfer transfer);
    Task<ApiResponse<List<BlockchainTransaction>>> GetBlockchainTransactionsAsync(string network);
    Task<ApiResponse<UserProfile>> GetUserProfileAsync();
    Task<byte[]> DownloadPdfAsync(string pdfUrl);
}
