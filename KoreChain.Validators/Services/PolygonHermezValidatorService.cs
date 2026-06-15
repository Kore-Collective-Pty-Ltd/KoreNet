using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IPolygonHermezValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreatePolygonHermezTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class PolygonHermezValidatorService : BaseEVMValidatorService, IPolygonHermezValidatorService
    {
        private readonly string _usdtContractAddress = "0x1E4a5963aBFD975d8c9021ce480b42188849D41d";

        public PolygonHermezValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:PolygonHermez:NodeUrl"] ?? "https://rpc.hermez.io",
                   configuration["KoreChain:Validators:PolygonHermez:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreatePolygonHermezTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x1E4a5963aBFD975d8c9021ce480b42188849D41d");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            var rpcUrl = _configuration["KoreChain:Validators:PolygonHermez:NodeUrl"] ?? "https://rpc.hermez.io";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var payload = new { jsonrpc = "2.0", id = 1, method = "eth_getTransactionReceipt", @params = new[] { txHash } };
            var response = await httpClient.PostAsJsonAsync(rpcUrl, payload);
            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<EvmTxResponse>();
            var success = result?.Result?.Status == "0x1";
            await _auditTrail.LogAsync("PolygonHermezValidatorService", new { action = "ValidateTransaction", txHash, success });
            return new KoreChain.Validators.Types.ValidatorTransactionResult 
            { 
                Success = success, 
                TransactionHash = txHash,
                NetworkName = "PolygonHermez"
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var rpcUrl = _configuration["KoreChain:Validators:PolygonHermez:NodeUrl"] ?? "https://rpc.hermez.io";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
            var payload = new { jsonrpc = "2.0", id = 1, method = "eth_blockNumber", @params = new object[] { } };
            var response = await httpClient.PostAsJsonAsync(rpcUrl, payload);
            var isRunning = response.IsSuccessStatusCode;
            await _auditTrail.LogAsync("PolygonHermezValidatorService", new { action = "IsValidatorRunning", isRunning });
            return isRunning;
        }
        
        private class EvmTxResponse { public EvmTxResult? Result { get; set; } }
        private class EvmTxResult { public string? Status { get; set; } }
    }
}
