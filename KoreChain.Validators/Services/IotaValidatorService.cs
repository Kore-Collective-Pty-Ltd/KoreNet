using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IIotaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateIotaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class IotaValidatorService : BaseNonEVMValidatorService, IIotaValidatorService
    {
        public IotaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Iota")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateIotaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealIotaTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealIotaTransaction(string toAddress, double amount, string currency)
        {
            var iotaNodeUrl = Environment.GetEnvironmentVariable("IOTA_NODE_URL");
            var iotaSeed = Environment.GetEnvironmentVariable("IOTA_SEED");
            
            if (string.IsNullOrEmpty(iotaNodeUrl) || string.IsNullOrEmpty(iotaSeed))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("IotaValidatorService", new
                    {
                        action = "CreateRealIotaTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "IOTA credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real IOTA transaction requires IOTA_NODE_URL and IOTA_SEED. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("IotaValidatorService", new
            {
                action = "CreateRealIotaTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real IOTA blockchain integration pending. Configure IOTA SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Iota-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var iotaNodeUrl = Environment.GetEnvironmentVariable("IOTA_NODE_URL") ?? "https://api.stardust-mainnet.iotaledger.net";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{iotaNodeUrl}/api/core/v2/blocks/{txHash}");
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"blockId\"") || result.Contains("\"payload\""))
                    {
                        await _auditTrail.LogAsync("IotaValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("IotaValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("IotaValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var iotaNodeUrl = Environment.GetEnvironmentVariable("IOTA_NODE_URL") ?? "https://api.stardust-mainnet.iotaledger.net";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{iotaNodeUrl}/health");
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("IotaValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("IotaValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
