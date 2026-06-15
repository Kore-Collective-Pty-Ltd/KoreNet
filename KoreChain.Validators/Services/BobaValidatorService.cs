using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IBobaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBobaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BobaValidatorService : BaseEVMValidatorService, IBobaValidatorService
    {
        private readonly string _usdtContractAddress = "0x5DE1677344D3Cb0D7D465c10b72A8f60699C062d";

        public BobaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Boba:NodeUrl"] ?? "https://mainnet.boba.network",
                   configuration["KoreChain:Validators:Boba:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBobaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x5DE1677344D3Cb0D7D465c10b72A8f60699C062d");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var nodeUrl = _configuration["KoreChain:Validators:Boba:NodeUrl"] ?? "https://mainnet.boba.network";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "eth_getTransactionReceipt", @params = new[] { txHash }, id = 1 };
                var response = await httpClient.PostAsJsonAsync(nodeUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"status\":\"0x1\"") || result.Contains("\"blockNumber\""))
                    {
                        await _auditTrail.LogAsync("BobaValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("BobaValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BobaValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var nodeUrl = _configuration["KoreChain:Validators:Boba:NodeUrl"] ?? "https://mainnet.boba.network";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "eth_blockNumber", @params = Array.Empty<object>(), id = 1 };
                var response = await httpClient.PostAsJsonAsync(nodeUrl, rpcPayload);
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("BobaValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BobaValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
