using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IIconValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateIconTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class IconValidatorService : BaseNonEVMValidatorService, IIconValidatorService
    {
        public IconValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Icon")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateIconTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealIconTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealIconTransaction(string toAddress, double amount, string currency)
        {
            var iconNodeUrl = Environment.GetEnvironmentVariable("ICON_NODE_URL");
            var iconPrivateKey = Environment.GetEnvironmentVariable("ICON_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(iconNodeUrl) || string.IsNullOrEmpty(iconPrivateKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("IconValidatorService", new
                    {
                        action = "CreateRealIconTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "ICON credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real ICON transaction requires ICON_NODE_URL and ICON_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("IconValidatorService", new
            {
                action = "CreateRealIconTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real ICON blockchain integration pending. Configure ICON SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Icon-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var iconNodeUrl = Environment.GetEnvironmentVariable("ICON_NODE_URL") ?? "https://ctz.solidwallet.io/api/v3";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "icx_getTransactionResult", @params = new { txHash }, id = 1 };
                var response = await httpClient.PostAsJsonAsync(iconNodeUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"status\":\"0x1\"") || result.Contains("\"blockHash\""))
                    {
                        await _auditTrail.LogAsync("IconValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("IconValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("IconValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var iconNodeUrl = Environment.GetEnvironmentVariable("ICON_NODE_URL") ?? "https://ctz.solidwallet.io/api/v3";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "icx_getLastBlock", @params = new { }, id = 1 };
                var response = await httpClient.PostAsJsonAsync(iconNodeUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("IconValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("IconValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
