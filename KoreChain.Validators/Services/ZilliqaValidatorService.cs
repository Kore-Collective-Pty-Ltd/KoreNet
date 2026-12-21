using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IZilliqaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateZilliqaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ZilliqaValidatorService : BaseNonEVMValidatorService, IZilliqaValidatorService
    {
        public ZilliqaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Zilliqa")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateZilliqaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealZilliqaTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealZilliqaTransaction(string toAddress, double amount, string currency)
        {
            var zilliqaApiUrl = Environment.GetEnvironmentVariable("ZILLIQA_API_URL");
            var zilliqaPrivateKey = Environment.GetEnvironmentVariable("ZILLIQA_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(zilliqaApiUrl) || string.IsNullOrEmpty(zilliqaPrivateKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("ZilliqaValidatorService", new
                    {
                        action = "CreateRealZilliqaTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Zilliqa credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Zilliqa transaction requires ZILLIQA_API_URL and ZILLIQA_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("ZilliqaValidatorService", new
            {
                action = "CreateRealZilliqaTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Zilliqa blockchain integration pending. Configure Zilliqa SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Zilliqa-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
                var apiUrl = _configuration["KoreChain:Validators:Zilliqa:ApiUrl"]
                    ?? Environment.GetEnvironmentVariable("ZILLIQA_API_URL")
                    ?? "https://api.zilliqa.com/";

                var lookup = await NonEvmTransactionVerifier.GetZilliqaAsync(apiUrl, txHash);

                await _auditTrail.LogAsync("ZilliqaValidatorValidation", new
                {
                    txHash,
                    validated = lookup.Confirmed,
                    blockReference = lookup.BlockReference,
                    error = lookup.Error,
                    timestamp = DateTime.UtcNow
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = lookup.Confirmed,
                    TransactionHash = txHash,
                    BlockNumber = lookup.BlockReference,
                    Error = lookup.Error,
            };
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            var apiUrl = _configuration["KoreChain:Validators:Zilliqa:ApiUrl"]
                ?? Environment.GetEnvironmentVariable("ZILLIQA_API_URL");

            if (string.IsNullOrWhiteSpace(apiUrl))
            {
                await _auditTrail.LogAsync("ZilliqaValidatorService", new { action = "IsValidatorRunning", reachable = false, reason = "ApiUrl not configured" });
                return false;
            }

            // Probing with an all-zero hash: a reachable API answers "not found", an unreachable one errors.
            var probe = await NonEvmTransactionVerifier.GetZilliqaAsync(apiUrl, new string('0', 64));
            var reachable = !(probe.Error?.Contains("unreachable", StringComparison.OrdinalIgnoreCase) ?? false);
            await _auditTrail.LogAsync("ZilliqaValidatorService", new { action = "IsValidatorRunning", reachable, probeError = probe.Error });
            return reachable;
        }
    }
}
