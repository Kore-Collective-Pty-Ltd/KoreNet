using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IMoonbeamValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMoonbeamTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MoonbeamValidatorService : BaseEVMValidatorService, IMoonbeamValidatorService
    {
        private readonly string _usdtContractAddress = "0xFFFFFFfFea09FB06d082fd1275CD48b191cbCD1d";

        public MoonbeamValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, 
                   configuration["KoreChain:Validators:Moonbeam:NodeUrl"] ?? "https://rpc.api.moonbeam.network",
                   "1284")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMoonbeamTransactionAsync(string toAddress, double amount, string currency)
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
