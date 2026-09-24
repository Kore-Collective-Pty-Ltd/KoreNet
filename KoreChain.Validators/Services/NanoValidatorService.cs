using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface INanoValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateNanoTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class NanoValidatorService : BaseNonEVMValidatorService, INanoValidatorService
    {
        public NanoValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Nano")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateNanoTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealNanoTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealNanoTransaction(string toAddress, double amount, string currency)
        {
            var nanoRpcUrl = Environment.GetEnvironmentVariable("NANO_RPC_URL");
            var nanoWalletId = Environment.GetEnvironmentVariable("NANO_WALLET_ID");
            
            if (string.IsNullOrEmpty(nanoRpcUrl) || string.IsNullOrEmpty(nanoWalletId))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("NanoValidatorService", new
                    {
                        action = "CreateRealNanoTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Nano RPC credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Nano transaction requires NANO_RPC_URL and NANO_WALLET_ID. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("NanoValidatorService", new
            {
                action = "CreateRealNanoTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Nano blockchain integration pending. Configure Nano node RPC.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Nano-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var nanoRpcUrl = Environment.GetEnvironmentVariable("NANO_RPC_URL") ?? "https://proxy.nanos.cc/proxy";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { action = "block_info", hash = txHash, json_block = "true" };
                var response = await httpClient.PostAsJsonAsync(nanoRpcUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"confirmed\":\"true\"") || result.Contains("\"block_account\""))
                    {
                        await _auditTrail.LogAsync("NanoValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("NanoValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("NanoValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var nanoRpcUrl = Environment.GetEnvironmentVariable("NANO_RPC_URL") ?? "https://proxy.nanos.cc/proxy";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { action = "block_count" };
                var response = await httpClient.PostAsJsonAsync(nanoRpcUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("NanoValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("NanoValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
