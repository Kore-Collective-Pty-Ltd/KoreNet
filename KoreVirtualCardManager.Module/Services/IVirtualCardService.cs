using KoreVirtualCardManager.Module.Models;

namespace KoreVirtualCardManager.Module.Services;

public interface IVirtualCardService
{
    Task<CreateVirtualCardResponse> CreateVirtualCardAsync(CreateVirtualCardRequest request, CancellationToken cancellationToken = default);
    Task<VirtualCard?> GetVirtualCardAsync(string cardId, CancellationToken cancellationToken = default);
    Task<List<VirtualCard>> GetUserCardsAsync(string userId, CancellationToken cancellationToken = default);
    Task<bool> SuspendCardAsync(string cardId, CancellationToken cancellationToken = default);
    Task<bool> ActivateCardAsync(string cardId, CancellationToken cancellationToken = default);
    Task<bool> CancelCardAsync(string cardId, CancellationToken cancellationToken = default);
    Task<bool> UpdateSpendingLimitAsync(string cardId, decimal newLimit, CancellationToken cancellationToken = default);
}
