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
        Task<ValidatorHealthStatus> GetValidatorHealthStatusAsync();
    }

    public class ValidatorCoordinatorService : IValidatorCoordinatorService
    {
        private readonly IEthereumValidatorService _ethereumValidator;
        private readonly ITronValidatorService _tronValidator;
        private readonly IPolygonValidatorService _polygonValidator;
        private readonly IBscValidatorService _bscValidator;
        private readonly IAvalancheValidatorService _avalancheValidator;
        private readonly IArbitrumValidatorService _arbitrumValidator;
        private readonly IBitcoinValidatorService _bitcoinValidator;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;

        public ValidatorCoordinatorService(
            IEthereumValidatorService ethereumValidator,
            ITronValidatorService tronValidator,
            IPolygonValidatorService polygonValidator,
            IBscValidatorService bscValidator,
            IAvalancheValidatorService avalancheValidator,
            IArbitrumValidatorService arbitrumValidator,
            IBitcoinValidatorService bitcoinValidator,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _ethereumValidator = ethereumValidator;
            _tronValidator = tronValidator;
            _polygonValidator = polygonValidator;
            _bscValidator = bscValidator;
            _avalancheValidator = avalancheValidator;
            _arbitrumValidator = arbitrumValidator;
            _bitcoinValidator = bitcoinValidator;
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
                    case "polygon":
                    case "matic":
                        result = await _polygonValidator.CreatePolygonTransactionAsync(toAddress, amount, currency);
                        break;
                    case "bsc":
                    case "binance":
                        result = await _bscValidator.CreateBscTransactionAsync(toAddress, amount, currency);
                        break;
                    case "avalanche":
                    case "avax":
                        result = await _avalancheValidator.CreateAvalancheTransactionAsync(toAddress, amount, currency);
                        break;
                    case "arbitrum":
                    case "arb":
                        result = await _arbitrumValidator.CreateArbitrumTransactionAsync(toAddress, amount, currency);
                        break;
                    case "bitcoin":
                    case "btc":
                        result = await _bitcoinValidator.CreateBitcoinTransactionAsync(toAddress, amount, currency);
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
            var polygonHealthy = await _polygonValidator.IsValidatorRunningAsync();
            var bscHealthy = await _bscValidator.IsValidatorRunningAsync();
            var avalancheHealthy = await _avalancheValidator.IsValidatorRunningAsync();
            var arbitrumHealthy = await _arbitrumValidator.IsValidatorRunningAsync();
            var bitcoinHealthy = await _bitcoinValidator.IsValidatorRunningAsync();
            
            await _auditTrail.LogAsync("ValidatorHealthCheck", new 
            { 
                ethereumHealthy, 
                tronHealthy,
                polygonHealthy,
                bscHealthy,
                avalancheHealthy,
                arbitrumHealthy,
                bitcoinHealthy,
                timestamp = DateTime.UtcNow 
            });

            return ethereumHealthy && tronHealthy && polygonHealthy && bscHealthy && avalancheHealthy && arbitrumHealthy && bitcoinHealthy;
        }

        public async Task<ValidatorHealthStatus> GetValidatorHealthStatusAsync()
        {
            var ethereumHealthy = await _ethereumValidator.IsValidatorRunningAsync();
            var tronHealthy = await _tronValidator.IsValidatorRunningAsync();
            var polygonHealthy = await _polygonValidator.IsValidatorRunningAsync();
            var bscHealthy = await _bscValidator.IsValidatorRunningAsync();
            var avalancheHealthy = await _avalancheValidator.IsValidatorRunningAsync();
            var arbitrumHealthy = await _arbitrumValidator.IsValidatorRunningAsync();
            var bitcoinHealthy = await _bitcoinValidator.IsValidatorRunningAsync();

            var status = new ValidatorHealthStatus
            {
                Ethereum = ethereumHealthy,
                Tron = tronHealthy,
                Polygon = polygonHealthy,
                BSC = bscHealthy,
                Avalanche = avalancheHealthy,
                Arbitrum = arbitrumHealthy,
                Bitcoin = bitcoinHealthy,
                OverallHealthy = ethereumHealthy && tronHealthy && polygonHealthy && bscHealthy && avalancheHealthy && arbitrumHealthy && bitcoinHealthy,
                Timestamp = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("ValidatorDetailedHealthCheck", status);

            return status;
        }
    }

    public class ValidatorHealthStatus
    {
        public bool Ethereum { get; set; }
        public bool Tron { get; set; }
        public bool Polygon { get; set; }
        public bool BSC { get; set; }
        public bool Avalanche { get; set; }
        public bool Arbitrum { get; set; }
        public bool Bitcoin { get; set; }
        public bool OverallHealthy { get; set; }
        public DateTime Timestamp { get; set; }
    }
}
