using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IValidatorCoordinatorService
    {
        Task<ValidatorTransactionResult> CreateTransactionAsync(string blockchain, string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> CreateTransactionAsync(string blockchain, string toAddress, double amount);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string blockchain, string txHash);
        Task<ValidatorHealthStatus> GetValidatorHealthAsync();
    }

    public class ValidatorCoordinatorService : IValidatorCoordinatorService
    {
        private readonly IEthereumValidatorService _ethereumValidator;
        private readonly ITronValidatorService _tronValidator;
        private readonly IBitcoinValidatorService _bitcoinValidator;

        public ValidatorCoordinatorService(
            IEthereumValidatorService ethereumValidator,
            ITronValidatorService tronValidator,
            IBitcoinValidatorService bitcoinValidator)
        {
            _ethereumValidator = ethereumValidator;
            _tronValidator = tronValidator;
            _bitcoinValidator = bitcoinValidator;
        }

        public async Task<ValidatorTransactionResult> CreateTransactionAsync(string blockchain, string toAddress, double amount, string currency)
        {
            try
            {
                ValidatorTransactionResult result = null;

                switch (blockchain.ToLower())
                {
                    case "ethereum":
                    case "eth":
                        result = await _ethereumValidator.CreateEthereumTransactionAsync(toAddress, amount, currency);
                        break;
                    case "tron":
                    case "trx":
                        result = await _tronValidator.CreateTronTransactionAsync(toAddress, amount, currency);
                        break;
                    case "bitcoin":
                    case "btc":
                        result = await _bitcoinValidator.CreateBitcoinTransactionAsync(toAddress, amount, currency);
                        break;
                    default:
                        return new ValidatorTransactionResult 
                        { 
                            Success = false, 
                            Error = $"Unsupported blockchain: {blockchain}",
                            TransactionHash = string.Empty
                        };
                }

                return result ?? new ValidatorTransactionResult 
                { 
                    Success = false, 
                    Error = "Transaction creation failed",
                    TransactionHash = string.Empty
                };
            }
            catch (Exception ex)
            {
                return new ValidatorTransactionResult 
                { 
                    Success = false, 
                    Error = ex.Message,
                    TransactionHash = string.Empty
                };
            }
        }

        public async Task<ValidatorTransactionResult> CreateTransactionAsync(string blockchain, string toAddress, double amount)
        {
            return await CreateTransactionAsync(blockchain, toAddress, amount, blockchain.ToUpper());
        }

        public async Task<ValidatorTransactionResult> ValidateTransactionAsync(string blockchain, string txHash)
        {
            try
            {
                switch (blockchain.ToLower())
                {
                    case "ethereum":
                    case "eth":
                        return await _ethereumValidator.ValidateTransactionAsync(txHash);
                    case "tron":
                    case "trx":
                        return await _tronValidator.ValidateTransactionAsync(txHash);
                    case "bitcoin":
                    case "btc":
                        return await _bitcoinValidator.ValidateTransactionAsync(txHash);
                    default:
                        return new ValidatorTransactionResult 
                        { 
                            Success = false, 
                            Error = $"Unsupported blockchain: {blockchain}",
                            TransactionHash = txHash
                        };
                }
            }
            catch (Exception ex)
            {
                return new ValidatorTransactionResult 
                { 
                    Success = false, 
                    Error = ex.Message,
                    TransactionHash = txHash
                };
            }
        }

        public async Task<ValidatorHealthStatus> GetValidatorHealthAsync()
        {
            try
            {
                var ethereumHealth = await _ethereumValidator.IsValidatorRunningAsync();
                var tronHealth = await _tronValidator.IsValidatorRunningAsync();
                var bitcoinHealth = await _bitcoinValidator.IsValidatorRunningAsync();

                return new ValidatorHealthStatus
                {
                    IsHealthy = ethereumHealth && tronHealth && bitcoinHealth,
                    EthereumValidator = ethereumHealth,
                    TronValidator = tronHealth,
                    BitcoinValidator = bitcoinHealth,
                    LastChecked = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                return new ValidatorHealthStatus
                {
                    IsHealthy = false,
                    EthereumValidator = false,
                    TronValidator = false,
                    BitcoinValidator = false,
                    LastChecked = DateTime.UtcNow,
                    Error = ex.Message
                };
            }
        }
    }

    public class ValidatorHealthStatus
    {
        public bool IsHealthy { get; set; }
        public bool EthereumValidator { get; set; }
        public bool TronValidator { get; set; }
        public bool BitcoinValidator { get; set; }
        public DateTime LastChecked { get; set; }
        public string Error { get; set; } = string.Empty;
    }
}
