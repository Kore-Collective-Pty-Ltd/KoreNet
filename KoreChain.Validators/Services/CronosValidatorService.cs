using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ICronosValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateCronosTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class CronosValidatorService : BaseEVMValidatorService, ICronosValidatorService
    {
        private readonly string _usdtContractAddress = "0x66e428c3f67a68878562e79A0234c1F83c208770";

        public CronosValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, 
                   configuration["KoreChain:Validators:Cronos:NodeUrl"] ?? "https://evm.cronos.org",
                   "25")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateCronosTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, _usdtContractAddress);
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "Transaction hash cannot be null or empty"
                };
            }

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = txHash
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
