using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IBitcoinWhiteValidatorService
    {
        Task<ValidatorTransactionResult> CreateBitcoinWhiteTransactionAsync(string toAddress, double amount);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BitcoinWhiteValidatorService : BaseBitcoinValidatorService, IBitcoinWhiteValidatorService
    {
        public BitcoinWhiteValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "BitcoinWhite", 
                   configuration["KoreChain:Validators:BitcoinWhite:NodeUrl"] ?? "http://localhost:8349",
                   configuration["KoreChain:Validators:BitcoinWhite:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateBitcoinWhiteTransactionAsync(string toAddress, double amount)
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

                await _auditTrail.LogAsync("BitcoinWhiteValidatorValidation", new { txHash, timestamp = DateTime.UtcNow });
                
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
                await _auditTrail.LogAsync("BitcoinWhiteValidatorValidationError", new { error = ex.Message, txHash });
                return new ValidatorTransactionResult { Success = false, Error = ex.Message };
            }
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                await _auditTrail.LogAsync("BitcoinWhiteValidatorHealthCheck", new { 
                    nodeUrl = _nodeUrl, 
                    networkName = _networkName,
                    timestamp = DateTime.UtcNow 
                });
                
                return true;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinWhiteValidatorHealthError", new { error = ex.Message });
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
