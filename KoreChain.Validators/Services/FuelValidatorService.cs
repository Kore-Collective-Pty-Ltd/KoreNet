using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IFuelValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFuelTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FuelValidatorService : BaseNonEVMValidatorService, IFuelValidatorService
    {
        public FuelValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Fuel")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFuelTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealFuelTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealFuelTransaction(string toAddress, double amount, string currency)
        {
            var fuelNodeUrl = Environment.GetEnvironmentVariable("FUEL_NODE_URL");
            var fuelPrivateKey = Environment.GetEnvironmentVariable("FUEL_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(fuelNodeUrl) || string.IsNullOrEmpty(fuelPrivateKey))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("FuelValidatorService", new
                    {
                        action = "CreateRealFuelTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Fuel credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Fuel transaction requires FUEL_NODE_URL and FUEL_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("FuelValidatorService", new
            {
                action = "CreateRealFuelTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Fuel blockchain integration pending. Configure Fuel SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Fuel-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            
            var fuelNodeUrl = Environment.GetEnvironmentVariable("FUEL_NODE_URL") ?? "https://mainnet.fuel.network/v1/graphql";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var graphqlQuery = new { query = $"{{ transaction(id: \"{txHash}\") {{ id status {{ type }} }} }}" };
                var response = await httpClient.PostAsJsonAsync(fuelNodeUrl, graphqlQuery);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadAsStringAsync();
                    if (result.Contains("\"type\":\"SuccessStatus\"") || result.Contains("\"id\""))
                    {
                        await _auditTrail.LogAsync("FuelValidatorService", new { action = "ValidateTransaction_Confirmed", txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash };
                    }
                }
                
                await _auditTrail.LogAsync("FuelValidatorService", new { action = "ValidateTransaction_Pending", txHash });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("FuelValidatorService", new { action = "ValidateTransaction_Error", txHash, error = ex.Message });
            }
            
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, TransactionHash = txHash, Error = "Transaction not yet confirmed" };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var fuelNodeUrl = Environment.GetEnvironmentVariable("FUEL_NODE_URL") ?? "https://mainnet.fuel.network/v1/graphql";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var graphqlQuery = new { query = "{ chain { latestBlock { id } } }" };
                var response = await httpClient.PostAsJsonAsync(fuelNodeUrl, graphqlQuery);
                
                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("FuelValidatorService", new { action = "IsValidatorRunning_Success" });
                    return true;
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("FuelValidatorService", new { action = "IsValidatorRunning_Error", error = ex.Message });
            }
            
            return false;
        }
    }
}
