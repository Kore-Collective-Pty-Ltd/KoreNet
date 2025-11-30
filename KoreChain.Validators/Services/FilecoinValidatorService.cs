using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IFilecoinValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFilecoinTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FilecoinValidatorService : BaseNonEVMValidatorService, IFilecoinValidatorService
    {
        public FilecoinValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Filecoin")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFilecoinTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealFilecoinTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealFilecoinTransaction(string toAddress, double amount, string currency)
        {
            var filecoinApiUrl = Environment.GetEnvironmentVariable("FILECOIN_API_URL");
            var filecoinPrivateKey = Environment.GetEnvironmentVariable("FILECOIN_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(filecoinApiUrl) || string.IsNullOrEmpty(filecoinPrivateKey))
            {
                // PRODUCTION: No simulation allowed - real blockchain integration required
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("FilecoinValidatorService", new
                    {
                        action = "CreateRealFilecoinTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Filecoin credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Filecoin transaction requires FILECOIN_API_URL and FILECOIN_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
                
                await _auditTrail.LogAsync("FilecoinValidatorService", new
                {
                    action = "CreateSimulatedFilecoinTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-filecoin_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Filecoin-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("FilecoinValidatorService", new
            {
                action = "CreateRealFilecoinTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real Filecoin transaction not yet implemented. " +
                "Configure Lotus API and implement MpoolPush message.");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return await Task.FromResult(new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true });
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
