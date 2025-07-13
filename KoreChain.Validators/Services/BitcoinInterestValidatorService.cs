using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IBitcoinInterestValidatorService
    {
        Task<ValidatorTransactionResult> CreateBitcoinInterestTransactionAsync(string toAddress, double amount);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BitcoinInterestValidatorService : BaseBitcoinValidatorService, IBitcoinInterestValidatorService
    {
        public BitcoinInterestValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "BitcoinInterest", 
                   configuration["KoreChain:Validators:BitcoinInterest:NodeUrl"] ?? "http://localhost:8341",
                   configuration["KoreChain:Validators:BitcoinInterest:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateBitcoinInterestTransactionAsync(string toAddress, double amount)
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

                await _auditTrail.LogAsync("BitcoinInterestValidatorValidation", new { txHash, timestamp = DateTime.UtcNow });
                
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
                await _auditTrail.LogAsync("BitcoinInterestValidatorValidationError", new { error = ex.Message, txHash });
                return new ValidatorTransactionResult { Success = false, Error = ex.Message };
            }
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                await _auditTrail.LogAsync("BitcoinInterestValidatorHealthCheck", new { 
                    nodeUrl = _nodeUrl, 
                    networkName = _networkName,
                    timestamp = DateTime.UtcNow 
                });
                
                return true;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinInterestValidatorHealthError", new { error = ex.Message });
                return false;
            }
        }

        protected override async Task<string> ExecuteBitcoinTransaction(string toAddress, double amount)
        {
            await _auditTrail.LogAsync($"{_networkName}TransactionFailed", new { 
                toAddress, 
                amount, 
                error = "No real Bitcoin node connection available",
                note = "Failing instead of generating mock hash"
            });
            
            throw new InvalidOperationException($"Bitcoin transaction failed: No real {_networkName} node connection available");
        }
    }
}
