using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IThorchainValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateThorchainTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ThorchainValidatorService : BaseNonEVMValidatorService, IThorchainValidatorService
    {
        public ThorchainValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Thorchain")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateThorchainTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealThorchainTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealThorchainTransaction(string toAddress, double amount, string currency)
        {
            var thorchainNodeUrl = Environment.GetEnvironmentVariable("THORCHAIN_NODE_URL");
            var thorchainMnemonic = Environment.GetEnvironmentVariable("THORCHAIN_MNEMONIC");
            
            if (string.IsNullOrEmpty(thorchainNodeUrl) || string.IsNullOrEmpty(thorchainMnemonic))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("ThorchainValidatorService", new
                    {
                        action = "CreateRealThorchainTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Thorchain credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Thorchain transaction requires THORCHAIN_NODE_URL and THORCHAIN_MNEMONIC. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("ThorchainValidatorService", new
            {
                action = "CreateRealThorchainTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Thorchain blockchain integration pending. Configure xchainjs SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Thorchain-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var thorchainNodeUrl = Environment.GetEnvironmentVariable("THORCHAIN_NODE_URL") ?? "https://thornode.ninerealms.com";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var response = await httpClient.GetAsync($"{thorchainNodeUrl}/thorchain/tx/{txHash}");
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var doc = System.Text.Json.JsonDocument.Parse(responseContent);
                if (doc.RootElement.TryGetProperty("observed_tx", out var observedTx))
                {
                    var status = observedTx.TryGetProperty("status", out var statusProp) ? statusProp.GetString() : "done";
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = status == "done",
                        TransactionHash = txHash,
                        NetworkName = "Thorchain-PRODUCTION"
                    };
                }
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = $"Failed to validate transaction {txHash}", TransactionHash = txHash };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var thorchainNodeUrl = Environment.GetEnvironmentVariable("THORCHAIN_NODE_URL") ?? "https://thornode.ninerealms.com";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
            var response = await httpClient.GetAsync($"{thorchainNodeUrl}/thorchain/ping");
            return response.IsSuccessStatusCode;
        }
    }
}
