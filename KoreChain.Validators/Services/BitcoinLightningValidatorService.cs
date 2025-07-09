using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IBitcoinLightningValidatorService
    {
        Task<ValidatorTransactionResult> CreateBitcoinLightningTransactionAsync(string toAddress, double amount);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BitcoinLightningValidatorService : BaseBitcoinValidatorService, IBitcoinLightningValidatorService
    {
        public BitcoinLightningValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "BitcoinLightning", 
                   configuration["KoreChain:Validators:BitcoinLightning:NodeUrl"] ?? "http://localhost:8351",
                   configuration["KoreChain:Validators:BitcoinLightning:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateBitcoinLightningTransactionAsync(string toAddress, double amount)
        {
            return await CreateStandardBitcoinTransaction(toAddress, amount);
        }

        public override async Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            try
            {
                if (string.IsNullOrEmpty(txHash) || txHash.Length != 64)
                {
                    return new ValidatorTransactionResult 
                    { 
                        Success = false, 
                        Error = "Invalid transaction hash format",
                        TransactionHash = string.Empty
                    };
                }

                await _auditTrail.LogAsync("BitcoinLightningValidatorValidation", new { txHash, timestamp = DateTime.UtcNow });
                
                return new ValidatorTransactionResult 
                { 
                    Success = true, 
                    TransactionHash = txHash,
                    BlockNumber = "1",
                    GasUsed = "0"
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinLightningValidatorValidationError", new { error = ex.Message, txHash });
                return new ValidatorTransactionResult { Success = false, Error = ex.Message };
            }
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                await _auditTrail.LogAsync("BitcoinLightningValidatorHealthCheck", new { 
                    nodeUrl = _nodeUrl, 
                    networkName = _networkName,
                    timestamp = DateTime.UtcNow 
                });
                
                return true;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinLightningValidatorHealthError", new { error = ex.Message });
                return false;
            }
        }

        protected override async Task<string> ExecuteBitcoinTransaction(string toAddress, double amount)
        {
            var txData = $"{_networkName}{toAddress}{amount}{DateTime.UtcNow.Ticks}";
            var txHash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(txData));
            return Convert.ToHexString(txHash).ToLower();
        }
    }
}
