using System.Net.Http.Json;

namespace KoreNetMobileApp.Services;

public class EscrowService : IEscrowService
{
    private readonly IKoreNetApiService _apiService;
    private readonly HttpClient _httpClient;
    private readonly string _baseUrl;

    public EscrowService(IKoreNetApiService apiService, HttpClient httpClient)
    {
        _apiService = apiService;
        _httpClient = httpClient;
        _baseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud/api";
    }

    public async Task<bool> CreateEscrowAsync(Guid transactionId, decimal amount, string currency)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/escrow/create", new
            {
                TransactionId = transactionId,
                Amount = amount,
                Currency = currency,
                CreatedAt = DateTime.UtcNow
            });
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    public async Task<bool> ReleaseEscrowAsync(Guid escrowId)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/escrow/{escrowId}/release", new
            {
                EscrowId = escrowId,
                ReleasedAt = DateTime.UtcNow
            });
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    public async Task<bool> RefundEscrowAsync(Guid escrowId)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/escrow/{escrowId}/refund", new
            {
                EscrowId = escrowId,
                RefundedAt = DateTime.UtcNow
            });
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    public async Task<string> GetEscrowStatusAsync(Guid escrowId)
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_baseUrl}/escrow/{escrowId}/status");
            if (response.IsSuccessStatusCode)
            {
                return await response.Content.ReadAsStringAsync() ?? "Unknown";
            }
            return "Unknown";
        }
        catch
        {
            return "Unknown";
        }
    }
}
