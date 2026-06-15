using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public interface IEscrowService
{
    Task<bool> CreateEscrowAsync(Guid transactionId, decimal amount, string currency);
    Task<bool> ReleaseEscrowAsync(Guid escrowId);
    Task<bool> RefundEscrowAsync(Guid escrowId);
    Task<string> GetEscrowStatusAsync(Guid escrowId);
}
