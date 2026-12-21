using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IStratisValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStratisTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class StratisValidatorService : BaseNonEVMValidatorService, IStratisValidatorService
    {
        public StratisValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Stratis")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStratisTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealStratisTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealStratisTransaction(string toAddress, double amount, string currency)
        {
            var stratisRpcUrl = Environment.GetEnvironmentVariable("STRATIS_RPC_URL");
            var stratisPrivateKey = Environment.GetEnvironmentVariable("STRATIS_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(stratisRpcUrl) || string.IsNullOrEmpty(stratisPrivateKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("StratisValidatorService", new
                    {
                        action = "CreateRealStratisTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Stratis credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Stratis transaction requires STRATIS_RPC_URL and STRATIS_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("StratisValidatorService", new
            {
                action = "CreateRealStratisTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Stratis blockchain integration pending. Configure Stratis SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Stratis-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var stratisRpcUrl = Environment.GetEnvironmentVariable("STRATIS_RPC_URL") ?? "https://stratis.stratisplatform.com/api";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{stratisRpcUrl}/BlockStore/transaction/{txHash}");
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"txId\"") || result.Contains("\"blockHash\""))
                    {
                        await _auditTrail.LogAsync("StratisValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("StratisValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("StratisValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var stratisRpcUrl = Environment.GetEnvironmentVariable("STRATIS_RPC_URL") ?? "https://stratis.stratisplatform.com/api";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{stratisRpcUrl}/Node/status");
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("StratisValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("StratisValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
