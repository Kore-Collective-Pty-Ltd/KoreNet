using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ILitecoinValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateLitecoinTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class LitecoinValidatorService : BaseNonEVMValidatorService, ILitecoinValidatorService
    {
        public LitecoinValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Litecoin")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateLitecoinTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealLitecoinTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealLitecoinTransaction(string toAddress, double amount, string currency)
        {
            var litecoinRpcUrl = Environment.GetEnvironmentVariable("LITECOIN_RPC_URL");
            var litecoinRpcUser = Environment.GetEnvironmentVariable("LITECOIN_RPC_USER");
            var litecoinRpcPassword = Environment.GetEnvironmentVariable("LITECOIN_RPC_PASSWORD");
            
            if (string.IsNullOrEmpty(litecoinRpcUrl) || string.IsNullOrEmpty(litecoinRpcUser))
            {
                await _auditTrail.LogAsync("LitecoinValidatorService", new
                {
                    action = "CreateRealLitecoinTransaction_CONFIG_REQUIRED",
                    toAddress, amount, currency,
                    error = "Litecoin RPC credentials not configured"
                });
                
                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "Litecoin RPC not configured. Set LITECOIN_RPC_URL, LITECOIN_RPC_USER, and LITECOIN_RPC_PASSWORD environment variables.",
                    TransactionHash = null,
                    Amount = (decimal)amount,
                    Currency = currency,
                    NetworkName = "Litecoin-PRODUCTION"
                };
            }
            
            await _auditTrail.LogAsync("LitecoinValidatorService", new
            {
                action = "CreateRealLitecoinTransaction_INITIATED",
                toAddress, amount, currency, network = _blockchainName
            });

            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var authBytes = System.Text.Encoding.ASCII.GetBytes($"{litecoinRpcUser}:{litecoinRpcPassword}");
                httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", Convert.ToBase64String(authBytes));

                var rpcRequest = new
                {
                    jsonrpc = "1.0",
                    id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    method = "sendtoaddress",
                    @params = new object[] { toAddress, amount }
                };

                var content = new System.Net.Http.StringContent(
                    System.Text.Json.JsonSerializer.Serialize(rpcRequest),
                    System.Text.Encoding.UTF8,
                    "application/json");

                var response = await httpClient.PostAsync(litecoinRpcUrl, content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var rpcResponse = System.Text.Json.JsonDocument.Parse(responseContent);
                    var txHash = rpcResponse.RootElement.GetProperty("result").GetString();

                    await _auditTrail.LogAsync("LitecoinValidatorService", new
                    {
                        action = "CreateRealLitecoinTransaction_SUCCESS",
                        toAddress, amount, currency, txHash, network = _blockchainName
                    });

                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = true,
                        TransactionHash = txHash,
                        Amount = (decimal)amount,
                        Currency = currency,
                        NetworkName = "Litecoin-PRODUCTION"
                    };
                }
                else
                {
                    await _auditTrail.LogAsync("LitecoinValidatorService", new
                    {
                        action = "CreateRealLitecoinTransaction_RPC_ERROR",
                        toAddress, amount, currency, error = responseContent
                    });

                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Litecoin RPC error: {responseContent}",
                        TransactionHash = null,
                        Amount = (decimal)amount,
                        Currency = currency,
                        NetworkName = "Litecoin-PRODUCTION"
                    };
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("LitecoinValidatorService", new
                {
                    action = "CreateRealLitecoinTransaction_EXCEPTION",
                    toAddress, amount, currency, error = ex.Message
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = $"Litecoin transaction failed: {ex.Message}",
                    TransactionHash = null,
                    Amount = (decimal)amount,
                    Currency = currency,
                    NetworkName = "Litecoin-PRODUCTION"
                };
            }
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var litecoinRpcUrl = Environment.GetEnvironmentVariable("LITECOIN_RPC_URL");
            var litecoinRpcUser = Environment.GetEnvironmentVariable("LITECOIN_RPC_USER");
            var litecoinRpcPassword = Environment.GetEnvironmentVariable("LITECOIN_RPC_PASSWORD");
            
            if (string.IsNullOrEmpty(litecoinRpcUrl))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Litecoin RPC not configured", TransactionHash = txHash };
            }
            
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            if (!string.IsNullOrEmpty(litecoinRpcUser))
            {
                var authBytes = System.Text.Encoding.ASCII.GetBytes($"{litecoinRpcUser}:{litecoinRpcPassword}");
                httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", Convert.ToBase64String(authBytes));
            }
            
            var rpcRequest = new { jsonrpc = "1.0", id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}", method = "gettransaction", @params = new[] { txHash } };
            var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(rpcRequest), System.Text.Encoding.UTF8, "application/json");
            var response = await httpClient.PostAsync(litecoinRpcUrl, content);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var doc = System.Text.Json.JsonDocument.Parse(responseContent);
                if (doc.RootElement.TryGetProperty("result", out var result) && result.ValueKind != System.Text.Json.JsonValueKind.Null)
                {
                    var confirmations = result.TryGetProperty("confirmations", out var confProp) ? confProp.GetInt32() : 0;
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = confirmations > 0,
                        TransactionHash = txHash,
                        NetworkName = "Litecoin-PRODUCTION"
                    };
                }
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = $"Failed to validate transaction {txHash}", TransactionHash = txHash };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var litecoinRpcUrl = Environment.GetEnvironmentVariable("LITECOIN_RPC_URL");
            if (string.IsNullOrEmpty(litecoinRpcUrl)) return false;
            
            var litecoinRpcUser = Environment.GetEnvironmentVariable("LITECOIN_RPC_USER");
            var litecoinRpcPassword = Environment.GetEnvironmentVariable("LITECOIN_RPC_PASSWORD");
            
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
            if (!string.IsNullOrEmpty(litecoinRpcUser))
            {
                var authBytes = System.Text.Encoding.ASCII.GetBytes($"{litecoinRpcUser}:{litecoinRpcPassword}");
                httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", Convert.ToBase64String(authBytes));
            }
            
            var rpcRequest = new { jsonrpc = "1.0", id = "health", method = "getblockchaininfo", @params = Array.Empty<object>() };
            var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(rpcRequest), System.Text.Encoding.UTF8, "application/json");
            var response = await httpClient.PostAsync(litecoinRpcUrl, content);
            return response.IsSuccessStatusCode;
        }
    }
}
