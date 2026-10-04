using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.Services;

public class EscrowService : IEscrowService
{
    private readonly IKoreNetApiService _apiService;

    public EscrowService(IKoreNetApiService apiService)
    {
        _apiService = apiService;
    }

    public Task<ApiResult<object>> CreateEscrowAsync(Guid transactionId, decimal amount, string currency,
        string idempotencyScope, CancellationToken cancellationToken = default) =>
        _apiService.CreateEscrowAsync(transactionId, amount, currency, idempotencyScope, cancellationToken);

    public Task<ApiResult<object>> ReleaseEscrowAsync(Guid escrowId, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _apiService.ReleaseEscrowAsync(escrowId, idempotencyScope, cancellationToken);

    public Task<ApiResult<object>> RefundEscrowAsync(Guid escrowId, string idempotencyScope,
        CancellationToken cancellationToken = default) =>
        _apiService.RefundEscrowAsync(escrowId, idempotencyScope, cancellationToken);

    /// <summary>Null = status unavailable; never guessed.</summary>
    public async Task<string?> GetEscrowStatusAsync(Guid escrowId, CancellationToken cancellationToken = default)
    {
        var result = await _apiService.GetEscrowStatusAsync(escrowId, cancellationToken);
        return result.Success ? result.Data : null;
    }
}
