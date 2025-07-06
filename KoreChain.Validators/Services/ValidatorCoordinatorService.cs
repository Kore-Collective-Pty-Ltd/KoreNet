using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IValidatorCoordinatorService
    {
        Task<ValidatorTransactionResult> ExecuteBlockchainTransactionAsync(string network, string toAddress, double amount, string currency);
        Task<bool> AreValidatorsHealthyAsync();
    }

    public class ValidatorCoordinatorService : IValidatorCoordinatorService
    {
        private readonly IEthereumValidatorService _ethereumValidator;
        private readonly ITronValidatorService _tronValidator;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;

        public ValidatorCoordinatorService(
            IEthereumValidatorService ethereumValidator,
            ITronValidatorService tronValidator,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _ethereumValidator = ethereumValidator;
            _tronValidator = tronValidator;
            _auditTrail = auditTrail;
            _configuration = configuration;
        }

        public async Task<ValidatorTransactionResult> ExecuteBlockchainTransactionAsync(string network, string toAddress, double amount, string currency)
        {
            try
            {
                ValidatorTransactionResult result;

                switch (network.ToLower())
                {
                    case "ethereum":
                    case "erc20":
                        result = await _ethereumValidator.CreateEthereumTransactionAsync(toAddress, amount, currency);
                        break;
                    case "tron":
                    case "trc20":
                        result = await _tronValidator.CreateTronTransactionAsync(toAddress, amount, currency);
                        break;
                    default:
                        await _auditTrail.LogAsync("ValidatorCoordinatorUnsupportedNetwork", new { network, toAddress, amount, currency });
                        return new ValidatorTransactionResult 
                        { 
                            Success = false, 
                            Error = $"Unsupported network: {network}",
                            TransactionHash = string.Empty
                        };
                }

                await _auditTrail.LogAsync("ValidatorCoordinatorTransaction", new 
                { 
                    network, 
                    toAddress, 
                    amount, 
                    currency,
                    success = result.Success,
                    txHash = result.TransactionHash,
                    error = result.Error,
                    timestamp = DateTime.UtcNow
                });

                return result;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ValidatorCoordinatorError", new { error = ex.Message, network, toAddress, amount, currency });
                return new ValidatorTransactionResult 
                { 
                    Success = false, 
                    Error = ex.Message,
                    TransactionHash = string.Empty
                };
            }
        }

        public async Task<bool> AreValidatorsHealthyAsync()
        {
            var ethereumHealthy = await _ethereumValidator.IsValidatorRunningAsync();
            var tronHealthy = await _tronValidator.IsValidatorRunningAsync();
            
            await _auditTrail.LogAsync("ValidatorHealthCheck", new 
            { 
                ethereumHealthy, 
                tronHealthy, 
                timestamp = DateTime.UtcNow 
            });

            return ethereumHealthy && tronHealthy;
        }
    }
}
