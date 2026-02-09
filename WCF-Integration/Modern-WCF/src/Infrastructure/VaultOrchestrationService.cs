using KoreNet.WCF.Services;
using Microsoft.Extensions.Logging;

namespace KoreNet.WCF.Infrastructure;

public class VaultOrchestrationService : IVaultOrchestrationService
{
    private readonly ILogger<VaultOrchestrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILickAuthenticationService _lickAuth;
    
    public VaultOrchestrationService(
        ILogger<VaultOrchestrationService> logger,
        IHttpClientFactory httpClientFactory,
        ILickAuthenticationService lickAuth)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _lickAuth = lickAuth;
    }
    
    public async Task<VaultOperationResponse> ExecuteOperationAsync(VaultOperationRequest request)
    {
        _logger.LogInformation("Executing vault operation: {Type}", request.OperationType);
        
        return request.OperationType?.ToUpperInvariant() switch
        {
            "CREATE" => await CreateVaultAsync(request.Currency ?? "USD", request.Amount),
            "TRANSFER" => await TransferBetweenVaultsAsync(
                request.VaultId ?? "", 
                request.TargetVaultId ?? "", 
                request.Amount, 
                request.Currency ?? "USD"),
            "SYNC" => await SyncVaultWithMasterAsync(request.VaultId ?? ""),
            _ => new VaultOperationResponse
            {
                Success = false,
                Message = $"Unknown operation type: {request.OperationType}",
                Timestamp = DateTime.UtcNow
            }
        };
    }
    
    public async Task<VaultOperationResponse> CreateVaultAsync(string currency, decimal initialBalance)
    {
        try
        {
            var client = _httpClientFactory.CreateClient("KoreNetAPI");
            
            var requestPayload = new
            {
                currency,
                initialBalance,
                createdBy = "WCF-Service"
            };
            
            var json = System.Text.Json.JsonSerializer.Serialize(requestPayload);
            var (signature, timestamp) = await _lickAuth.GenerateSignatureAsync(json);
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/api/v1/vaults/create");
            requestMessage.Headers.Add("x-lick-sig", signature);
            requestMessage.Headers.Add("x-lick-ts", timestamp);
            requestMessage.Content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var response = await client.SendAsync(requestMessage);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var result = System.Text.Json.JsonSerializer.Deserialize<dynamic>(responseContent);
                
                return new VaultOperationResponse
                {
                    Success = true,
                    TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Message = "Vault created successfully",
                    NewBalance = initialBalance,
                    Timestamp = DateTime.UtcNow
                };
            }
            else
            {
                return new VaultOperationResponse
                {
                    Success = false,
                    Message = $"API error: {response.StatusCode}",
                    Timestamp = DateTime.UtcNow
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating vault");
            return new VaultOperationResponse
            {
                Success = false,
                Message = $"Error: {ex.Message}",
                Timestamp = DateTime.UtcNow
            };
        }
    }
    
    public async Task<VaultOperationResponse> TransferBetweenVaultsAsync(
        string fromVaultId, 
        string toVaultId, 
        decimal amount, 
        string currency)
    {
        try
        {
            _logger.LogInformation("Transferring {Amount} {Currency} from {From} to {To}",
                amount, currency, fromVaultId, toVaultId);
            
            var client = _httpClientFactory.CreateClient("KoreNetAPI");
            
            var requestPayload = new
            {
                fromVaultId,
                toVaultId,
                amount,
                currency,
                reference = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };
            
            var json = System.Text.Json.JsonSerializer.Serialize(requestPayload);
            var (signature, timestamp) = await _lickAuth.GenerateSignatureAsync(json);
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/api/v1/vaults/transfer");
            requestMessage.Headers.Add("x-lick-sig", signature);
            requestMessage.Headers.Add("x-lick-ts", timestamp);
            requestMessage.Content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var response = await client.SendAsync(requestMessage);
            
            if (response.IsSuccessStatusCode)
            {
                return new VaultOperationResponse
                {
                    Success = true,
                    TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Message = "Transfer completed successfully",
                    NewBalance = 0, // Would be retrieved from API response
                    Timestamp = DateTime.UtcNow
                };
            }
            else
            {
                return new VaultOperationResponse
                {
                    Success = false,
                    Message = $"Transfer failed: {response.StatusCode}",
                    Timestamp = DateTime.UtcNow
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in vault transfer");
            return new VaultOperationResponse
            {
                Success = false,
                Message = $"Error: {ex.Message}",
                Timestamp = DateTime.UtcNow
            };
        }
    }
    
    public async Task<VaultOperationResponse> SyncVaultWithMasterAsync(string vaultId)
    {
        try
        {
            _logger.LogInformation("Syncing vault {VaultId} with master", vaultId);
            
            var client = _httpClientFactory.CreateClient("KoreNetAPI");
            
            var requestPayload = new
            {
                vaultId,
                syncType = "FULL",
                requestedBy = "WCF-Service",
                timestamp = DateTime.UtcNow.ToString("O")
            };
            
            var json = System.Text.Json.JsonSerializer.Serialize(requestPayload);
            var (signature, timestamp) = await _lickAuth.GenerateSignatureAsync(json);
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/api/v1/vaults/sync-master");
            requestMessage.Headers.Add("x-lick-sig", signature);
            requestMessage.Headers.Add("x-lick-ts", timestamp);
            requestMessage.Content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var response = await client.SendAsync(requestMessage);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                
                return new VaultOperationResponse
                {
                    Success = true,
                    TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Message = "Vault synced with master successfully",
                    Timestamp = DateTime.UtcNow
                };
            }
            else
            {
                _logger.LogError("Master vault sync failed for {VaultId}: {StatusCode}", vaultId, response.StatusCode);
                return new VaultOperationResponse
                {
                    Success = false,
                    Message = $"Master vault sync failed: {response.StatusCode}",
                    Timestamp = DateTime.UtcNow
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error syncing vault {VaultId} with master", vaultId);
            return new VaultOperationResponse
            {
                Success = false,
                Message = $"Error: {ex.Message}",
                Timestamp = DateTime.UtcNow
            };
        }
    }
}
