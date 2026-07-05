using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IZkSyncEraValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateZkSyncEraTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ZkSyncEraValidatorService : BaseEVMValidatorService, IZkSyncEraValidatorService
    {
        private readonly string _usdtContractAddress = "0x493257fD37EDB34451f62EDf8D2a0C418852bA4C";

        public ZkSyncEraValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "ZkSyncEra",
                   configuration["KoreChain:Validators:ZkSyncEra:NodeUrl"] ?? "https://mainnet.era.zksync.io",
                   configuration["KoreChain:Validators:ZkSyncEra:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateZkSyncEraTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x493257fD37EDB34451f62EDf8D2a0C418852bA4C");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return await Task.FromResult(new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash });
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var nodeUrl = _configuration["KoreChain:Validators:ZkSyncEra:NodeUrl"] ?? "https://mainnet.era.zksync.io";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
            var rpcRequest = new { jsonrpc = "2.0", method = "eth_blockNumber", @params = Array.Empty<object>(), id = 1 };
            var content = new System.Net.Http.StringContent(System.Text.Json.JsonSerializer.Serialize(rpcRequest), System.Text.Encoding.UTF8, "application/json");
            var response = await httpClient.PostAsync(nodeUrl, content);
            return response.IsSuccessStatusCode;
        }
    }
}
