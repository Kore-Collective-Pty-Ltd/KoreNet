using System;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ILineaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateLineaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class LineaValidatorService : BaseEVMValidatorService, ILineaValidatorService
    {
        private readonly string _usdtContractAddress = "0xA219439258ca9da29E9Cc4cE5596924745e12B93";

        public LineaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Linea:NodeUrl"] ?? "https://rpc.linea.build",
                   configuration["KoreChain:Validators:Linea:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateLineaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xA219439258ca9da29E9Cc4cE5596924745e12B93");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            var nodeUrl = _configuration["KoreChain:Validators:Linea:NodeUrl"] ?? _nodeUrl;
            var receipt = await EvmTransactionVerifier.GetReceiptAsync(nodeUrl, txHash);

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = receipt.Confirmed,
                TransactionHash = txHash,
                BlockNumber = receipt.BlockNumber,
                GasUsed = receipt.GasUsed,
                Error = receipt.Error
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var rpcPayload = new { jsonrpc = "2.0", method = "eth_blockNumber", @params = Array.Empty<object>(), id = 1 };
                var response = await httpClient.PostAsJsonAsync(_nodeUrl, rpcPayload);
                return response.IsSuccessStatusCode;
            }
            catch
            {
                return false;
            }
        }
    }
}
