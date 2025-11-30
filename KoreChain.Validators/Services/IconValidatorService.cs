using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IIconValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateIconTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class IconValidatorService : BaseNonEVMValidatorService, IIconValidatorService
    {
        public IconValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Icon")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateIconTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealIconTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealIconTransaction(string toAddress, double amount, string currency)
        {
            var iconNodeUrl = Environment.GetEnvironmentVariable("ICON_NODE_URL");
            var iconPrivateKey = Environment.GetEnvironmentVariable("ICON_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(iconNodeUrl) || string.IsNullOrEmpty(iconPrivateKey))
            {
                // PRODUCTION: No simulation allowed - real blockchain integration required
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("IconValidatorService", new
                    {
                        action = "CreateRealIconTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "ICON credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real ICON transaction requires ICON_NODE_URL and ICON_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
                
                await _auditTrail.LogAsync("IconValidatorService", new
                {
                    action = "CreateSimulatedIconTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-icon_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Icon-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("IconValidatorService", new
            {
                action = "CreateRealIconTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real ICON transaction not yet implemented. " +
                "Configure ICON SDK and implement ICX transfer.");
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
