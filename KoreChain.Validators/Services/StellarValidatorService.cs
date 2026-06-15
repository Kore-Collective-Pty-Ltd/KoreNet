using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IStellarValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStellarTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class StellarValidatorService : BaseNonEVMValidatorService, IStellarValidatorService
    {
        public StellarValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Stellar")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStellarTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealStellarTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealStellarTransaction(string toAddress, double amount, string currency)
        {
            var stellarHorizonUrl = Environment.GetEnvironmentVariable("STELLAR_HORIZON_URL");
            var stellarSecretKey = Environment.GetEnvironmentVariable("STELLAR_SECRET_KEY");
            
            if (string.IsNullOrEmpty(stellarHorizonUrl) || string.IsNullOrEmpty(stellarSecretKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("StellarValidatorService", new
                    {
                        action = "CreateRealStellarTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Stellar credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Stellar transaction requires STELLAR_HORIZON_URL and STELLAR_SECRET_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("StellarValidatorService", new
            {
                action = "CreateRealStellarTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Stellar blockchain integration pending. Configure Stellar Horizon API SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Stellar-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var stellarHorizonUrl = Environment.GetEnvironmentVariable("STELLAR_HORIZON_URL") ?? "https://horizon.stellar.org";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var response = await httpClient.GetAsync($"{stellarHorizonUrl}/transactions/{txHash}");
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                var doc = System.Text.Json.JsonDocument.Parse(responseContent);
                if (doc.RootElement.TryGetProperty("successful", out var successful))
                {
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = successful.GetBoolean(),
                        TransactionHash = txHash,
                        NetworkName = "Stellar-PRODUCTION"
                    };
                }
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = $"Failed to validate transaction {txHash}", TransactionHash = txHash };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var stellarHorizonUrl = Environment.GetEnvironmentVariable("STELLAR_HORIZON_URL") ?? "https://horizon.stellar.org";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
            var response = await httpClient.GetAsync($"{stellarHorizonUrl}/");
            return response.IsSuccessStatusCode;
        }
    }
}
