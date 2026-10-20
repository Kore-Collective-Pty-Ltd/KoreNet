using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

public interface IEscrowService
{
    Task<ApiResult<object>> CreateEscrowAsync(Guid transactionId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default);
    Task<ApiResult<object>> ReleaseEscrowAsync(Guid escrowId, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<ApiResult<object>> RefundEscrowAsync(Guid escrowId, string idempotencyScope,
        CancellationToken cancellationToken = default);
    Task<string?> GetEscrowStatusAsync(Guid escrowId, CancellationToken cancellationToken = default);
}
