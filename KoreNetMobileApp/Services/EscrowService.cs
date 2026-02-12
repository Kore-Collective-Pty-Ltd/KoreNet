namespace KoreNetMobileApp.Services;

public class EscrowService : IEscrowService
{
    private readonly IKoreNetApiService _apiService;

    public EscrowService(IKoreNetApiService apiService)
    {
        _apiService = apiService;
    }

    public async Task<bool> CreateEscrowAsync(Guid transactionId, decimal amount, string currency)
    {
        return await Task.FromResult(false);
    }

    public async Task<bool> ReleaseEscrowAsync(Guid escrowId)
    {
        return await Task.FromResult(false);
    }

    public async Task<bool> RefundEscrowAsync(Guid escrowId)
    {
        return await Task.FromResult(false);
    }

    public async Task<string> GetEscrowStatusAsync(Guid escrowId)
    {
        return await Task.FromResult("Unknown");
    }
}
