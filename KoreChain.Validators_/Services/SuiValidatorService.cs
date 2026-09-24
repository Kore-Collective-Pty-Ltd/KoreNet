using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ISuiValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateSuiTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class SuiValidatorService : BaseNonEVMValidatorService, ISuiValidatorService
    {
        public SuiValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Sui")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateSuiTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealSuiTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealSuiTransaction(string toAddress, double amount, string currency)
        {
            var suiRpcUrl = Environment.GetEnvironmentVariable("SUI_RPC_URL");
            var suiPrivateKey = Environment.GetEnvironmentVariable("SUI_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(suiRpcUrl) || string.IsNullOrEmpty(suiPrivateKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("SuiValidatorService", new
                    {
                        action = "CreateRealSuiTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Sui credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Sui transaction requires SUI_RPC_URL and SUI_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("SuiValidatorService", new
            {
                action = "CreateRealSuiTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Sui blockchain integration pending. Configure Sui SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Sui-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            var suiRpcUrl = Environment.GetEnvironmentVariable("SUI_RPC_URL") ?? "https://fullnode.mainnet.sui.io:443";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var payload = new { jsonrpc = "2.0", id = 1, method = "sui_getTransactionBlock", @params = new[] { txHash } };
            var response = await httpClient.PostAsJsonAsync(suiRpcUrl, payload);
            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<SuiTxResponse>();
            var success = result?.Result != null;
            await _auditTrail.LogAsync("SuiValidatorService", new { action = "ValidateTransaction", txHash, success });
            return new KoreChain.Validators.Types.ValidatorTransactionResult 
            { 
                Success = success, 
                TransactionHash = txHash,
                NetworkName = "Sui"
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var suiRpcUrl = Environment.GetEnvironmentVariable("SUI_RPC_URL") ?? "https://fullnode.mainnet.sui.io:443";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
            var payload = new { jsonrpc = "2.0", id = 1, method = "sui_getLatestCheckpointSequenceNumber", @params = new object[] { } };
            var response = await httpClient.PostAsJsonAsync(suiRpcUrl, payload);
            var isRunning = response.IsSuccessStatusCode;
            await _auditTrail.LogAsync("SuiValidatorService", new { action = "IsValidatorRunning", isRunning });
            return isRunning;
        }
        
        private class SuiTxResponse { public object? Result { get; set; } }
    }
}
