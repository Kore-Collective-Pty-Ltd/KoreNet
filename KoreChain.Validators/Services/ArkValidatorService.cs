using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IArkValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateArkTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ArkValidatorService : BaseNonEVMValidatorService, IArkValidatorService
    {
        public ArkValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Ark")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateArkTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealArkTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealArkTransaction(string toAddress, double amount, string currency)
        {
            var arkApiUrl = Environment.GetEnvironmentVariable("ARK_API_URL");
            var arkPassphrase = Environment.GetEnvironmentVariable("ARK_PASSPHRASE");
            
            if (string.IsNullOrEmpty(arkApiUrl) || string.IsNullOrEmpty(arkPassphrase))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("ArkValidatorService", new
                    {
                        action = "CreateRealArkTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Ark credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Ark transaction requires ARK_API_URL and ARK_PASSPHRASE. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("ArkValidatorService", new
            {
                action = "CreateRealArkTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Ark blockchain integration pending. Configure Ark API SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Ark-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
                var apiUrl = _configuration["KoreChain:Validators:Ark:ApiUrl"]
                    ?? Environment.GetEnvironmentVariable("ARK_API_URL")
                    ?? "https://api.ark.io";

                var lookup = await NonEvmTransactionVerifier.GetArkAsync(apiUrl, txHash);

                await _auditTrail.LogAsync("ArkValidatorValidation", new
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
            var apiUrl = _configuration["KoreChain:Validators:Ark:ApiUrl"]
                ?? Environment.GetEnvironmentVariable("ARK_API_URL");

            if (string.IsNullOrWhiteSpace(apiUrl))
            {
                await _auditTrail.LogAsync("ArkValidatorService", new { action = "IsValidatorRunning", reachable = false, reason = "ApiUrl not configured" });
                return false;
            }

            // Probing with an all-zero hash: a reachable API answers "not found", an unreachable one errors.
            var probe = await NonEvmTransactionVerifier.GetArkAsync(apiUrl, new string('0', 64));
            var reachable = !(probe.Error?.Contains("unreachable", StringComparison.OrdinalIgnoreCase) ?? false);
            await _auditTrail.LogAsync("ArkValidatorService", new { action = "IsValidatorRunning", reachable, probeError = probe.Error });
            return reachable;
        }
    }
}
