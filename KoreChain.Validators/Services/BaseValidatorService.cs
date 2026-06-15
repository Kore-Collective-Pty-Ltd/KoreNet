using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IBaseValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BaseValidatorService : BaseEVMValidatorService, IBaseValidatorService
    {
        private readonly string _usdtContractAddress = "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2";

        public BaseValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Base",
                   configuration["KoreChain:Validators:Base:NodeUrl"] ?? "https://mainnet.base.org",
                   configuration["KoreChain:Validators:Base:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var nodeUrl = _configuration["KoreChain:Validators:Base:NodeUrl"] ?? "https://mainnet.base.org";
            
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
                        await _auditTrail.LogAsync("BaseValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("BaseValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BaseValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var nodeUrl = _configuration["KoreChain:Validators:Base:NodeUrl"] ?? "https://mainnet.base.org";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
                var rpcRequest = new { jsonrpc = "2.0", method = "eth_blockNumber", @params = Array.Empty<object>(), id = 1 };
                var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(rpcRequest), System.Text.Encoding.UTF8, "application/json");
                var response = await httpClient.PostAsync(nodeUrl, content);
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("BaseValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BaseValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
