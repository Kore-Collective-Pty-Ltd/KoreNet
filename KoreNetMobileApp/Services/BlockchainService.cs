using System.Net.Http.Json;
using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public class BlockchainService : IBlockchainService
{
    private readonly IKoreNetApiService _apiService;
    private readonly HttpClient _httpClient;
    private readonly string _baseUrl;
    private readonly List<string> _supportedNetworks = new()
    {
        "Bitcoin",
        "Ethereum",
        "Tron",
        "Polygon",
        "BSC",
        "Solana"
    };

    public BlockchainService(IKoreNetApiService apiService, HttpClient httpClient)
    {
        _apiService = apiService;
        _httpClient = httpClient;
        _baseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud/api";
    }

    public async Task<List<BlockchainTransaction>> GetTransactionsAsync(string network)
    {
        var response = await _apiService.GetBlockchainTransactionsAsync(network);
        return response.Success && response.Data != null ? response.Data : new List<BlockchainTransaction>();
    }

    public async Task<BlockchainTransaction?> SendTransactionAsync(string network, string fromAddress, string toAddress, decimal amount)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_baseUrl}/blockchain/send", new
            {
                Network = network,
                FromAddress = fromAddress,
                ToAddress = toAddress,
                Amount = amount,
                Timestamp = DateTime.UtcNow
            });
            if (response.IsSuccessStatusCode)
            {
                return await response.Content.ReadFromJsonAsync<BlockchainTransaction>();
            }
            return null;
        }
        catch
        {
            return null;
        }
    }

    public async Task<decimal> GetBalanceAsync(string network, string address)
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_baseUrl}/blockchain/{network}/balance/{address}");
            if (response.IsSuccessStatusCode)
            {
                return await response.Content.ReadFromJsonAsync<decimal>();
            }
            return 0m;
        }
        catch
        {
            return 0m;
        }
    }

    public async Task<int> GetConfirmationsAsync(string network, string transactionHash)
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_baseUrl}/blockchain/{network}/confirmations/{transactionHash}");
            if (response.IsSuccessStatusCode)
            {
                return await response.Content.ReadFromJsonAsync<int>();
            }
            return 0;
        }
        catch
        {
            return 0;
        }
    }

    public async Task<List<string>> GetSupportedNetworksAsync()
    {
        return await Task.FromResult(_supportedNetworks);
    }
}
