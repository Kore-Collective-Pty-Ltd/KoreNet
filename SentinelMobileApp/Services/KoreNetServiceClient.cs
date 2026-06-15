using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Configuration;

namespace SentinelMobileApp.Services;

/// <summary>
/// </summary>
public interface IKoreNetServiceClient
{
    Task<string> AuthenticateAsync(string email, string password);
    Task<T?> GetAsync<T>(string serviceUrl, string endpoint);
    Task<T?> PostAsync<T>(string serviceUrl, string endpoint, object data);
}

public class KoreNetServiceClient : IKoreNetServiceClient
{
    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private string? _jwtToken;

    private readonly string _ufgUrl;
    private readonly string _koreRouterUrl;
    private readonly string _koreNationUrl;
    private readonly string _korePulseUrl;
    private readonly string _koreOrchestratorUrl;
    private readonly string _settlementUrl;
    private readonly string _complianceUrl;
    private readonly string _governanceUrl;
    private readonly string _koreIdUrl;
    private readonly string _blockchainUrl;
    private readonly string _escrowUrl;

    public KoreNetServiceClient(HttpClient httpClient, IConfiguration configuration)
    {
        _httpClient = httpClient;
        _configuration = configuration;

        _ufgUrl = configuration["KoreNet:UFG:BaseUrl"] ?? "https://ufg.korenet.cloud";
        _koreRouterUrl = configuration["KoreNet:KoreRouter:BaseUrl"] ?? "https://korerouter.korenet.cloud";
        _koreNationUrl = configuration["KoreNet:KoreNation:BaseUrl"] ?? "https://korenation.korenet.cloud";
        _korePulseUrl = configuration["KoreNet:KorePulse:BaseUrl"] ?? "https://korepulse.korenet.cloud";
        _koreOrchestratorUrl = configuration["KoreNet:KoreOrchestrator:BaseUrl"] ?? "https://orchestrator.korenet.cloud";
        _settlementUrl = configuration["KoreNet:Settlement:BaseUrl"] ?? "https://settlement.korenet.cloud";
        _complianceUrl = configuration["KoreNet:Compliance:BaseUrl"] ?? "https://compliance.korenet.cloud";
        _governanceUrl = configuration["KoreNet:Governance:BaseUrl"] ?? "https://governance.korenet.cloud";
        _koreIdUrl = configuration["KoreNet:KoreID:BaseUrl"] ?? "https://koreid.korenet.cloud";
        _blockchainUrl = configuration["KoreNet:Blockchain:BaseUrl"] ?? "https://blockchain.korenet.cloud";
        _escrowUrl = configuration["KoreNet:Escrow:BaseUrl"] ?? "https://escrow.korenet.cloud";
    }

    /// <summary>
    /// </summary>
    public async Task<string> AuthenticateAsync(string email, string password)
    {
        try
        {
            var loginData = new { email, password };
            var response = await _httpClient.PostAsJsonAsync($"{_koreIdUrl}/api/auth/login", loginData);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<JsonElement>();
                _jwtToken = result.GetProperty("token").GetString();
                
                _httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", _jwtToken);
                
                return _jwtToken ?? throw new InvalidOperationException("Token is null"); // Production: configuration required
            }
            else
            {
                var error = await response.Content.ReadAsStringAsync();
                throw new UnauthorizedAccessException($"Authentication failed: {response.StatusCode} - {error}");
            }
        }
        catch (Exception ex)
        {
            throw new UnauthorizedAccessException($"Authentication error: {ex.Message}", ex);
        }
    }

    /// <summary>
    /// </summary>
    public async Task<T?> GetAsync<T>(string serviceUrl, string endpoint)
    {
        try
        {
            var response = await _httpClient.GetAsync($"{serviceUrl}{endpoint}");
            
            if (response.IsSuccessStatusCode)
            {
                return await response.Content.ReadFromJsonAsync<T>();
            }
            else
            {
                var error = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"GET request failed: {response.StatusCode} - {error}");
            }
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException($"GET request error: {ex.Message}", ex);
        }
    }

    /// <summary>
    /// </summary>
    public async Task<T?> PostAsync<T>(string serviceUrl, string endpoint, object data)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{serviceUrl}{endpoint}", data);
            
            if (response.IsSuccessStatusCode)
            {
                return await response.Content.ReadFromJsonAsync<T>();
            }
            else
            {
                var error = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"POST request failed: {response.StatusCode} - {error}");
            }
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException($"POST request error: {ex.Message}", ex);
        }
    }

    public Task<T?> GetUFGHealthAsync<T>() => GetAsync<T>(_ufgUrl, "/health");
    public Task<T?> GetUFGStatusAsync<T>() => GetAsync<T>(_ufgUrl, "/api/status");

    public Task<T?> GetKoreRouterHealthAsync<T>() => GetAsync<T>(_koreRouterUrl, "/health");
    public Task<T?> RoutePaymentAsync<T>(object paymentData) => PostAsync<T>(_koreRouterUrl, "/api/route", paymentData);

    public Task<T?> GetNationInfoAsync<T>(string nationId) => GetAsync<T>(_koreNationUrl, $"/api/nations/{nationId}");
    public Task<T?> ListNationsAsync<T>() => GetAsync<T>(_koreNationUrl, "/api/nations");

    public Task<T?> GetSystemHealthAsync<T>() => GetAsync<T>(_korePulseUrl, "/api/health");
    public Task<T?> GetServiceMetricsAsync<T>(string serviceName) => GetAsync<T>(_korePulseUrl, $"/api/metrics/{serviceName}");

    public Task<T?> ExecuteWorkflowAsync<T>(string workflowId, object payload) => PostAsync<T>(_koreOrchestratorUrl, $"/api/workflows/{workflowId}/execute", payload);
    public Task<T?> GetWorkflowStatusAsync<T>(string workflowId) => GetAsync<T>(_koreOrchestratorUrl, $"/api/workflows/{workflowId}/status");

    public Task<T?> InitiateSettlementAsync<T>(object settlementData) => PostAsync<T>(_settlementUrl, "/api/settlements", settlementData);
    public Task<T?> GetSettlementStatusAsync<T>(string settlementId) => GetAsync<T>(_settlementUrl, $"/api/settlements/{settlementId}");

    public Task<T?> CheckComplianceAsync<T>(string entityId) => GetAsync<T>(_complianceUrl, $"/api/compliance/check/{entityId}");
    public Task<T?> SubmitComplianceReportAsync<T>(object reportData) => PostAsync<T>(_complianceUrl, "/api/compliance/reports", reportData);

    public Task<T?> GetGovernanceRulesAsync<T>() => GetAsync<T>(_governanceUrl, "/api/governance/rules");
    public Task<T?> SubmitGovernanceProposalAsync<T>(object proposalData) => PostAsync<T>(_governanceUrl, "/api/governance/proposals", proposalData);

    public Task<T?> GetUserProfileAsync<T>(string userId) => GetAsync<T>(_koreIdUrl, $"/api/users/{userId}");
    public Task<T?> UpdateUserProfileAsync<T>(string userId, object profileData) => PostAsync<T>(_koreIdUrl, $"/api/users/{userId}", profileData);

    public Task<T?> GetBlockchainStatusAsync<T>() => GetAsync<T>(_blockchainUrl, "/api/blockchain/status");
    public Task<T?> SubmitBlockchainTransactionAsync<T>(object txData) => PostAsync<T>(_blockchainUrl, "/api/blockchain/transactions", txData);
    public Task<T?> GetTransactionStatusAsync<T>(string txHash) => GetAsync<T>(_blockchainUrl, $"/api/blockchain/transactions/{txHash}");

    public Task<T?> CreateEscrowAsync<T>(object escrowData) => PostAsync<T>(_escrowUrl, "/api/escrow", escrowData);
    public Task<T?> ReleaseEscrowAsync<T>(string escrowId) => PostAsync<T>(_escrowUrl, $"/api/escrow/{escrowId}/release", new { });
    public Task<T?> GetEscrowStatusAsync<T>(string escrowId) => GetAsync<T>(_escrowUrl, $"/api/escrow/{escrowId}");
}
