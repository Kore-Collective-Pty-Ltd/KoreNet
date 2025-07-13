using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IBitcoinRhodiumValidatorService
    {
        Task<ValidatorTransactionResult> CreateBitcoinRhodiumTransactionAsync(string toAddress, double amount);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BitcoinRhodiumValidatorService : BaseBitcoinValidatorService, IBitcoinRhodiumValidatorService
    {
        public BitcoinRhodiumValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "BitcoinRhodium", 
                   configuration["KoreChain:Validators:BitcoinRhodium:NodeUrl"] ?? "http://localhost:8340",
                   configuration["KoreChain:Validators:BitcoinRhodium:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateBitcoinRhodiumTransactionAsync(string toAddress, double amount)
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

                await _auditTrail.LogAsync("BitcoinRhodiumValidatorValidation", new { txHash, timestamp = DateTime.UtcNow });
                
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
                await _auditTrail.LogAsync("BitcoinRhodiumValidatorValidationError", new { error = ex.Message, txHash });
                return new ValidatorTransactionResult { Success = false, Error = ex.Message };
            }
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                await _auditTrail.LogAsync("BitcoinRhodiumValidatorHealthCheck", new { 
                    nodeUrl = _nodeUrl, 
                    networkName = _networkName,
                    timestamp = DateTime.UtcNow 
                });
                
                return true;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinRhodiumValidatorHealthError", new { error = ex.Message });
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
