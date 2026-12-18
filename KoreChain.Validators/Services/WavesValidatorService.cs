using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IWavesValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateWavesTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class WavesValidatorService : BaseNonEVMValidatorService, IWavesValidatorService
    {
        public WavesValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Waves")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateWavesTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealWavesTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealWavesTransaction(string toAddress, double amount, string currency)
        {
            var wavesNodeUrl = Environment.GetEnvironmentVariable("WAVES_NODE_URL");
            var wavesSeed = Environment.GetEnvironmentVariable("WAVES_SEED");
            
            if (string.IsNullOrEmpty(wavesNodeUrl) || string.IsNullOrEmpty(wavesSeed))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("WavesValidatorService", new
                    {
                        action = "CreateRealWavesTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Waves credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Waves transaction requires WAVES_NODE_URL and WAVES_SEED. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("WavesValidatorService", new
            {
                action = "CreateRealWavesTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Waves blockchain integration pending. Configure Waves SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Waves-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var wavesNodeUrl = Environment.GetEnvironmentVariable("WAVES_NODE_URL") ?? "https://nodes.wavesnodes.com";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var response = await httpClient.GetAsync($"{wavesNodeUrl}/transactions/info/{txHash}");
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var doc = System.Text.Json.JsonDocument.Parse(responseContent);
                if (doc.RootElement.TryGetProperty("id", out var id))
                {
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = true,
                        TransactionHash = txHash,
                        NetworkName = "Waves-PRODUCTION"
                    };
                }
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = $"Failed to validate transaction {txHash}", TransactionHash = txHash };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var wavesNodeUrl = Environment.GetEnvironmentVariable("WAVES_NODE_URL") ?? "https://nodes.wavesnodes.com";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
            var response = await httpClient.GetAsync($"{wavesNodeUrl}/node/status");
            return response.IsSuccessStatusCode;
        }
    }
}
