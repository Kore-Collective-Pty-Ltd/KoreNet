using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IFlowValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFlowTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FlowValidatorService : BaseNonEVMValidatorService, IFlowValidatorService
    {
        public FlowValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Flow")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFlowTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealFlowTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealFlowTransaction(string toAddress, double amount, string currency)
        {
            var flowAccessNode = Environment.GetEnvironmentVariable("FLOW_ACCESS_NODE");
            var flowPrivateKey = Environment.GetEnvironmentVariable("FLOW_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(flowAccessNode) || string.IsNullOrEmpty(flowPrivateKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("FlowValidatorService", new
                    {
                        action = "CreateRealFlowTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Flow credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Flow transaction requires FLOW_ACCESS_NODE and FLOW_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("FlowValidatorService", new
            {
                action = "CreateRealFlowTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Flow blockchain integration pending. Configure Flow SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Flow-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var flowAccessNode = Environment.GetEnvironmentVariable("FLOW_ACCESS_NODE") ?? "https://rest-mainnet.onflow.org";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{flowAccessNode}/v1/transactions/{txHash}");
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"status\":\"SEALED\"") || result.Contains("\"id\""))
                    {
                        await _auditTrail.LogAsync("FlowValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("FlowValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("FlowValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var flowAccessNode = Environment.GetEnvironmentVariable("FLOW_ACCESS_NODE") ?? "https://rest-mainnet.onflow.org";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{flowAccessNode}/v1/blocks?height=sealed");
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("FlowValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("FlowValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
