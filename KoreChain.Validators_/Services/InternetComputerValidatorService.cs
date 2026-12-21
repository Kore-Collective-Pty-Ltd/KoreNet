using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IInternetComputerValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateInternetComputerTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class InternetComputerValidatorService : BaseNonEVMValidatorService, IInternetComputerValidatorService
    {
        public InternetComputerValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "InternetComputer")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateInternetComputerTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealInternetComputerTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealInternetComputerTransaction(string toAddress, double amount, string currency)
        {
            var icpHostUrl = Environment.GetEnvironmentVariable("ICP_HOST_URL");
            var icpIdentityPem = Environment.GetEnvironmentVariable("ICP_IDENTITY_PEM");
            
            if (string.IsNullOrEmpty(icpHostUrl) || string.IsNullOrEmpty(icpIdentityPem))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("InternetComputerValidatorService", new
                    {
                        action = "CreateRealInternetComputerTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Internet Computer credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Internet Computer transaction requires ICP_HOST_URL and ICP_IDENTITY_PEM. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("InternetComputerValidatorService", new
            {
                action = "CreateRealInternetComputerTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Internet Computer blockchain integration pending. Configure agent-js SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "InternetComputer-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var icpApiUrl = Environment.GetEnvironmentVariable("ICP_API_URL") ?? "https://ic-api.internetcomputer.org/api/v3";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{icpApiUrl}/transactions/{txHash}");
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"hash\"") || result.Contains("\"block_height\""))
                    {
                        await _auditTrail.LogAsync("InternetComputerValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("InternetComputerValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("InternetComputerValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var icpApiUrl = Environment.GetEnvironmentVariable("ICP_API_URL") ?? "https://ic-api.internetcomputer.org/api/v3";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{icpApiUrl}/metrics/ic-subnet-total");
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("InternetComputerValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("InternetComputerValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
