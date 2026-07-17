using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ICartesiValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateCartesiTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class CartesiValidatorService : BaseEVMValidatorService, ICartesiValidatorService
    {
        private readonly string _usdtContractAddress = "0x0000000000000000000000000000000000000000";

        public CartesiValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Cartesi:NodeUrl"] ?? "https://rpc.cartesi.io",
                   configuration["KoreChain:Validators:Cartesi:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateCartesiTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0000000000000000000000000000000000000000");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var nodeUrl = _configuration["KoreChain:Validators:Cartesi:NodeUrl"] ?? "https://rpc.cartesi.io";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var rpcRequest = new { jsonrpc = "2.0", method = "eth_getTransactionReceipt", @params = new[] { txHash }, id = 1 };
            var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(rpcRequest), System.Text.Encoding.UTF8, "application/json");
            var response = await httpClient.PostAsync(nodeUrl, content);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var doc = System.Text.Json.JsonDocument.Parse(responseContent);
                if (doc.RootElement.TryGetProperty("result", out var result) && result.ValueKind != System.Text.Json.JsonValueKind.Null)
                {
                    var status = result.TryGetProperty("status", out var statusProp) ? statusProp.GetString() : "0x1";
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = status == "0x1",
                        TransactionHash = txHash,
                        NetworkName = "Cartesi-PRODUCTION"
                    };
                }
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = $"Failed to validate transaction {txHash}", TransactionHash = txHash };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var nodeUrl = _configuration["KoreChain:Validators:Cartesi:NodeUrl"] ?? "https://rpc.cartesi.io";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
            var rpcRequest = new { jsonrpc = "2.0", method = "eth_blockNumber", @params = Array.Empty<object>(), id = 1 };
            var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(rpcRequest), System.Text.Encoding.UTF8, "application/json");
            var response = await httpClient.PostAsync(nodeUrl, content);
            return response.IsSuccessStatusCode;
        }
    }
}
