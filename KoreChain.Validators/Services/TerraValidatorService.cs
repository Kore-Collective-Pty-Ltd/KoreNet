using System;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ITerraValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateTerraTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class TerraValidatorService : BaseNonEVMValidatorService, ITerraValidatorService
    {
        public TerraValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Terra")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateTerraTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealTerraTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealTerraTransaction(string toAddress, double amount, string currency)
        {
            var terraLcdUrl = Environment.GetEnvironmentVariable("TERRA_LCD_URL");
            var terraMnemonic = Environment.GetEnvironmentVariable("TERRA_MNEMONIC");
            
            if (string.IsNullOrEmpty(terraLcdUrl) || string.IsNullOrEmpty(terraMnemonic))
            {
                
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("TerraValidatorService", new
                    {
                        action = "CreateRealTerraTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Terra credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Terra transaction requires TERRA_LCD_URL and TERRA_MNEMONIC. " +
                        "Configure proper blockchain credentials for production.");
                }
            }
            
            await _auditTrail.LogAsync("TerraValidatorService", new
            {
                action = "CreateRealTerraTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            // PRODUCTION: Return pending status - real blockchain SDK integration required
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = "Real Terra blockchain integration pending. Configure Terra LCD API SDK.",
                TransactionHash = "PENDING_REAL_TX",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = "Terra-PRODUCTION"
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            var lcdUrl = Environment.GetEnvironmentVariable("TERRA_LCD_URL") ?? "https://lcd.terra.dev";
            var lookup = await NonEvmTransactionVerifier.GetCosmosAsync(lcdUrl, txHash);

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = lookup.Confirmed,
                TransactionHash = txHash,
                BlockNumber = lookup.BlockReference,
                Error = lookup.Error
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            var terraLcdUrl = Environment.GetEnvironmentVariable("TERRA_LCD_URL") ?? "https://lcd.terra.dev";
            
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.GetAsync($"{terraLcdUrl}/cosmos/base/tendermint/v1beta1/node_info");
                return response.IsSuccessStatusCode;
            }
            catch
            {
                return false;
            }
        }
    }
}
