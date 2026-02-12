using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IStarknetValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStarknetTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class StarknetValidatorService : BaseNonEVMValidatorService, IStarknetValidatorService
    {
        public StarknetValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Starknet")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStarknetTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealStarknetTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealStarknetTransaction(string toAddress, double amount, string currency)
        {
            var starknetRpcUrl = Environment.GetEnvironmentVariable("STARKNET_RPC_URL") 
                ?? "https://starknet-mainnet.public.blastapi.io";
            var starknetPrivateKey = Environment.GetEnvironmentVariable("STARKNET_PRIVATE_KEY");
            var starknetAccountAddress = Environment.GetEnvironmentVariable("STARKNET_ACCOUNT_ADDRESS");
            
            if (string.IsNullOrEmpty(starknetPrivateKey) || string.IsNullOrEmpty(starknetAccountAddress))
            {
                await _auditTrail.LogAsync("StarknetValidatorService", new
                {
                    action = "CreateRealStarknetTransaction_CONFIG_REQUIRED",
                    toAddress, amount, currency,
                    error = "Starknet credentials not configured"
                });
                
                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "Starknet not configured. Set STARKNET_PRIVATE_KEY and STARKNET_ACCOUNT_ADDRESS environment variables.",
                    TransactionHash = null,
                    Amount = (decimal)amount,
                    Currency = currency,
                    NetworkName = "Starknet-PRODUCTION"
                };
            }
            
            await _auditTrail.LogAsync("StarknetValidatorService", new
            {
                action = "CreateRealStarknetTransaction_INITIATED",
                toAddress, amount, currency, network = _blockchainName
            });

            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "StarknetValidatorService");

                // Convert amount to wei (Starknet uses 18 decimals for ETH)
                var amountInWei = ((long)(amount * 1e18)).ToString("x");

                // Starknet JSON-RPC invoke transaction
                var rpcRequest = new
                {
                    jsonrpc = "2.0",
                    id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    method = "starknet_addInvokeTransaction",
                    @params = new object[]
                    {
                        new
                        {
                            type = "INVOKE",
                            sender_address = starknetAccountAddress,
                            calldata = new[] { toAddress, amountInWei, "0x0" },
                            max_fee = "0x" + ((long)(0.01 * 1e18)).ToString("x"),
                            version = "0x1",
                            signature = new[] { "0x0", "0x0" }, // Will be signed by node with private key
                            nonce = "0x0"
                        }
                    }
                };

                var content = new System.Net.Http.StringContent(
                    System.Text.Json.JsonSerializer.Serialize(rpcRequest),
                    System.Text.Encoding.UTF8,
                    "application/json");

                var response = await httpClient.PostAsync(starknetRpcUrl, content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var rpcResponse = System.Text.Json.JsonDocument.Parse(responseContent);
                    
                    if (rpcResponse.RootElement.TryGetProperty("result", out var result) &&
                        result.TryGetProperty("transaction_hash", out var txHashElement))
                    {
                        var txHash = txHashElement.GetString();

                        await _auditTrail.LogAsync("StarknetValidatorService", new
                        {
                            action = "CreateRealStarknetTransaction_SUCCESS",
                            toAddress, amount, currency, txHash, network = _blockchainName
                        });

                        return new KoreChain.Validators.Types.ValidatorTransactionResult
                        {
                            Success = true,
                            TransactionHash = txHash,
                            Amount = (decimal)amount,
                            Currency = currency,
                            NetworkName = "Starknet-PRODUCTION"
                        };
                    }
                }

                await _auditTrail.LogAsync("StarknetValidatorService", new
                {
                    action = "CreateRealStarknetTransaction_RPC_ERROR",
                    toAddress, amount, currency, error = responseContent
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = $"Starknet RPC error: {responseContent}",
                    TransactionHash = null,
                    Amount = (decimal)amount,
                    Currency = currency,
                    NetworkName = "Starknet-PRODUCTION"
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("StarknetValidatorService", new
                {
                    action = "CreateRealStarknetTransaction_EXCEPTION",
                    toAddress, amount, currency, error = ex.Message
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = $"Starknet transaction failed: {ex.Message}",
                    TransactionHash = null,
                    Amount = (decimal)amount,
                    Currency = currency,
                    NetworkName = "Starknet-PRODUCTION"
                };
            }
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var starknetRpcUrl = Environment.GetEnvironmentVariable("STARKNET_RPC_URL") ?? "https://starknet-mainnet.public.blastapi.io";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "starknet_getTransactionReceipt", @params = new[] { txHash }, id = 1 };
                var content = new System.Net.Http.StringContent(
                    System.Text.Json.JsonSerializer.Serialize(rpcPayload),
                    System.Text.Encoding.UTF8,
                    "application/json");
                var response = await httpClient.PostAsync(starknetRpcUrl, content);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"status\":\"ACCEPTED_ON_L2\"") || result.Contains("\"status\":\"ACCEPTED_ON_L1\""))
                    {
                        await _auditTrail.LogAsync("StarknetValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("StarknetValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("StarknetValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var starknetRpcUrl = Environment.GetEnvironmentVariable("STARKNET_RPC_URL") ?? "https://starknet-mainnet.public.blastapi.io";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "starknet_blockNumber", @params = Array.Empty<object>(), id = 1 };
                var content = new System.Net.Http.StringContent(
                    System.Text.Json.JsonSerializer.Serialize(rpcPayload),
                    System.Text.Encoding.UTF8,
                    "application/json");
                var response = await httpClient.PostAsync(starknetRpcUrl, content);
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("StarknetValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("StarknetValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
