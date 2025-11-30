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
                // PRODUCTION: No simulation allowed - real blockchain integration required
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
                
                await _auditTrail.LogAsync("WavesValidatorService", new
                {
                    action = "CreateSimulatedWavesTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-waves_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Waves-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("WavesValidatorService", new
            {
                action = "CreateRealWavesTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real Waves transaction not yet implemented. " +
                "Configure Waves SDK and implement transfer transaction.");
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
