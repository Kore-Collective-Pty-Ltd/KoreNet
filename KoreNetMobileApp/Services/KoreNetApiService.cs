using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

public class KoreNetApiService : IKoreNetApiService
{
    private readonly HttpClient _httpClient;
    private readonly IAuthenticationService _authService;
    private readonly string _baseUrl;
    private readonly JsonSerializerOptions _jsonOptions;

    public KoreNetApiService(HttpClient httpClient, IAuthenticationService authService)
    {
        _httpClient = httpClient;
        _authService = authService;
        _baseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud/api";
        _jsonOptions = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true
        };
    }

    private async Task<HttpClient> GetAuthenticatedClientAsync()
    {
        var token = await _authService.GetTokenAsync();
        if (!string.IsNullOrEmpty(token))
        {
            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
        }
        return _httpClient;
    }

    public async Task<ApiResponse<List<Vault>>> GetVaultsAsync()
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var response = await client.GetAsync($"{_baseUrl}/vault/list");
            
            if (response.IsSuccessStatusCode)
            {
                var vaults = await response.Content.ReadFromJsonAsync<List<Vault>>(_jsonOptions);
                return new ApiResponse<List<Vault>>
                {
                    Success = true,
                    Data = vaults ?? new List<Vault>()
                };
            }
            
            return new ApiResponse<List<Vault>>
            {
                Success = false,
                Message = $"Failed to get vaults: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<List<Vault>>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    public async Task<ApiResponse<Vault>> GetVaultByIdAsync(Guid vaultId)
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var response = await client.GetAsync($"{_baseUrl}/vault/{vaultId}");
            
            if (response.IsSuccessStatusCode)
            {
                var vault = await response.Content.ReadFromJsonAsync<Vault>(_jsonOptions);
                return new ApiResponse<Vault>
                {
                    Success = true,
                    Data = vault
                };
            }
            
            return new ApiResponse<Vault>
            {
                Success = false,
                Message = $"Failed to get vault: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<Vault>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    public async Task<ApiResponse<List<Payment>>> GetPaymentsAsync()
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var response = await client.GetAsync($"{_baseUrl}/payments/list");
            
            if (response.IsSuccessStatusCode)
            {
                var payments = await response.Content.ReadFromJsonAsync<List<Payment>>(_jsonOptions);
                return new ApiResponse<List<Payment>>
                {
                    Success = true,
                    Data = payments ?? new List<Payment>()
                };
            }
            
            return new ApiResponse<List<Payment>>
            {
                Success = false,
                Message = $"Failed to get payments: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<List<Payment>>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    public async Task<ApiResponse<Payment>> CreatePaymentAsync(Payment payment)
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var response = await client.PostAsJsonAsync($"{_baseUrl}/payments/create", payment, _jsonOptions);
            
            if (response.IsSuccessStatusCode)
            {
                var createdPayment = await response.Content.ReadFromJsonAsync<Payment>(_jsonOptions);
                return new ApiResponse<Payment>
                {
                    Success = true,
                    Data = createdPayment
                };
            }
            
            return new ApiResponse<Payment>
            {
                Success = false,
                Message = $"Failed to create payment: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<Payment>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    public async Task<ApiResponse<Transfer>> CreateTransferAsync(Transfer transfer)
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var response = await client.PostAsJsonAsync($"{_baseUrl}/transfer/create", transfer, _jsonOptions);
            
            if (response.IsSuccessStatusCode)
            {
                var createdTransfer = await response.Content.ReadFromJsonAsync<Transfer>(_jsonOptions);
                return new ApiResponse<Transfer>
                {
                    Success = true,
                    Data = createdTransfer
                };
            }
            
            return new ApiResponse<Transfer>
            {
                Success = false,
                Message = $"Failed to create transfer: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<Transfer>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    public async Task<ApiResponse<List<BlockchainTransaction>>> GetBlockchainTransactionsAsync(string network)
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var response = await client.GetAsync($"{_baseUrl}/blockchain/transactions?network={network}");
            
            if (response.IsSuccessStatusCode)
            {
                var transactions = await response.Content.ReadFromJsonAsync<List<BlockchainTransaction>>(_jsonOptions);
                return new ApiResponse<List<BlockchainTransaction>>
                {
                    Success = true,
                    Data = transactions ?? new List<BlockchainTransaction>()
                };
            }
            
            return new ApiResponse<List<BlockchainTransaction>>
            {
                Success = false,
                Message = $"Failed to get transactions: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<List<BlockchainTransaction>>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    public async Task<ApiResponse<UserProfile>> GetUserProfileAsync()
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var response = await client.GetAsync($"{_baseUrl}/user/profile");
            
            if (response.IsSuccessStatusCode)
            {
                var profile = await response.Content.ReadFromJsonAsync<UserProfile>(_jsonOptions);
                return new ApiResponse<UserProfile>
                {
                    Success = true,
                    Data = profile
                };
            }
            
            return new ApiResponse<UserProfile>
            {
                Success = false,
                Message = $"Failed to get profile: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<UserProfile>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    public async Task<byte[]> DownloadPdfAsync(string pdfUrl)
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            return await client.GetByteArrayAsync(pdfUrl);
        }
        catch (Exception ex)
        {
            throw new Exception($"Failed to download PDF: {ex.Message}");
        }
    }
}
