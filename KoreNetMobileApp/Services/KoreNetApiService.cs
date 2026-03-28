using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNetMobileApp.Models;

namespace KoreNetMobileApp.Services;

/// <summary>
/// KoreNet API Service with APO Visibility Pipeline, DLT Integration, and LICK Authentication
/// Version: 77777.7.7
/// </summary>
public class KoreNetApiService : IKoreNetApiService
{
    private readonly HttpClient _httpClient;
    private readonly IAuthenticationService _authService;
    private readonly string _baseUrl;
    private readonly JsonSerializerOptions _jsonOptions;
    private readonly string _lickSecretKey;

    public KoreNetApiService(HttpClient httpClient, IAuthenticationService authService)
    {
        _httpClient = httpClient;
        _authService = authService;
        _baseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud/api";
        _lickSecretKey = Environment.GetEnvironmentVariable("LICK_SECRET_KEY") ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
        _jsonOptions = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = true
        };
    }

    private string GenerateLickSignature(string payload)
    {
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_lickSecretKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        return Convert.ToBase64String(hash);
    }

    private string GenerateTraceId()
    {
        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        return $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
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

    public async Task<ApiResponse<Payment>> UpdatePaymentAsync(Payment payment)
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var response = await client.PutAsJsonAsync($"{_baseUrl}/payments/{payment.Id}", payment, _jsonOptions);
            
            if (response.IsSuccessStatusCode)
            {
                var updatedPayment = await response.Content.ReadFromJsonAsync<Payment>(_jsonOptions);
                return new ApiResponse<Payment>
                {
                    Success = true,
                    Data = updatedPayment
                };
            }
            
            return new ApiResponse<Payment>
            {
                Success = false,
                Message = $"Failed to update payment: {response.StatusCode}"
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
            throw new InvalidOperationException($"Failed to download PDF: {ex.Message}");
        }
    }

    /// <summary>
    /// Get APO visibility state for a transaction
    /// States: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
    /// </summary>
    public async Task<ApiResponse<APOVisibilityState>> GetAPOVisibilityStateAsync(string transactionId)
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var traceId = GenerateTraceId();
            client.DefaultRequestHeaders.Add("x-sentinel-trace", traceId);
            
            var response = await client.GetAsync($"{_baseUrl}/apo/visibility/{transactionId}");
            
            if (response.IsSuccessStatusCode)
            {
                var state = await response.Content.ReadFromJsonAsync<APOVisibilityState>(_jsonOptions);
                return new ApiResponse<APOVisibilityState>
                {
                    Success = true,
                    Data = state
                };
            }
            
            return new ApiResponse<APOVisibilityState>
            {
                Success = false,
                Message = $"Failed to get APO visibility state: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<APOVisibilityState>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    /// <summary>
    /// Get DLT transaction status with ULL/UBL/UAL sync status
    /// </summary>
    public async Task<ApiResponse<DLTTransactionStatus>> GetDLTTransactionStatusAsync(string transactionId)
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var traceId = GenerateTraceId();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var signature = GenerateLickSignature($"{transactionId}:{timestamp}");
            
            client.DefaultRequestHeaders.Add("x-sentinel-trace", traceId);
            client.DefaultRequestHeaders.Add("x-lick-signature", signature);
            client.DefaultRequestHeaders.Add("x-lick-timestamp", timestamp);
            
            var response = await client.GetAsync($"{_baseUrl}/dlt/transaction/{transactionId}");
            
            if (response.IsSuccessStatusCode)
            {
                var status = await response.Content.ReadFromJsonAsync<DLTTransactionStatus>(_jsonOptions);
                return new ApiResponse<DLTTransactionStatus>
                {
                    Success = true,
                    Data = status
                };
            }
            
            return new ApiResponse<DLTTransactionStatus>
            {
                Success = false,
                Message = $"Failed to get DLT transaction status: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<DLTTransactionStatus>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    /// <summary>
    /// Verify LICK authentication with the server
    /// </summary>
    public async Task<ApiResponse<LICKAuthResult>> VerifyLICKAuthenticationAsync()
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var traceId = GenerateTraceId();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var signature = GenerateLickSignature($"verify:{timestamp}");
            
            client.DefaultRequestHeaders.Add("x-sentinel-trace", traceId);
            client.DefaultRequestHeaders.Add("x-lick-signature", signature);
            client.DefaultRequestHeaders.Add("x-lick-timestamp", timestamp);
            
            var response = await client.GetAsync($"{_baseUrl}/health/lick");
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<LICKAuthResult>(_jsonOptions);
                return new ApiResponse<LICKAuthResult>
                {
                    Success = true,
                    Data = result
                };
            }
            
            return new ApiResponse<LICKAuthResult>
            {
                Success = false,
                Message = $"LICK authentication failed: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<LICKAuthResult>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }

    /// <summary>
    /// Get cross-module integration status
    /// </summary>
    public async Task<ApiResponse<CrossModuleStatus>> GetCrossModuleStatusAsync()
    {
        try
        {
            var client = await GetAuthenticatedClientAsync();
            var traceId = GenerateTraceId();
            client.DefaultRequestHeaders.Add("x-sentinel-trace", traceId);
            
            var response = await client.GetAsync($"{_baseUrl}/integration/status");
            
            if (response.IsSuccessStatusCode)
            {
                var status = await response.Content.ReadFromJsonAsync<CrossModuleStatus>(_jsonOptions);
                return new ApiResponse<CrossModuleStatus>
                {
                    Success = true,
                    Data = status
                };
            }
            
            return new ApiResponse<CrossModuleStatus>
            {
                Success = false,
                Message = $"Failed to get cross-module status: {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new ApiResponse<CrossModuleStatus>
            {
                Success = false,
                Message = $"Error: {ex.Message}"
            };
        }
    }
}

/// <summary>
/// APO Visibility State model
/// </summary>
public class APOVisibilityState
{
    public string TransactionId { get; set; } = string.Empty;
    public string CurrentState { get; set; } = "VISIBLE";
    public DateTime StateChangedAt { get; set; }
    public string TraceId { get; set; } = string.Empty;
}

/// <summary>
/// DLT Transaction Status model with ULL/UBL/UAL sync
/// </summary>
public class DLTTransactionStatus
{
    public string TransactionId { get; set; } = string.Empty;
    public string BlockHash { get; set; } = string.Empty;
    public long BlockNumber { get; set; }
    public bool ULLSynced { get; set; }
    public bool UBLSynced { get; set; }
    public bool UALSynced { get; set; }
    public DateTime LastSyncedAt { get; set; }
}

/// <summary>
/// LICK Authentication Result model
/// </summary>
public class LICKAuthResult
{
    public bool Authenticated { get; set; }
    public string Module { get; set; } = string.Empty;
    public string Version { get; set; } = "77777.7.7";
    public List<string> Capabilities { get; set; } = new();
}

/// <summary>
/// Cross-Module Integration Status model
/// </summary>
public class CrossModuleStatus
{
    public int TotalModules { get; set; }
    public int HealthyModules { get; set; }
    public int ActiveIntegrations { get; set; }
    public DateTime LastUpdated { get; set; }
}
