using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IXDaiValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateXDaiTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class XDaiValidatorService : BaseEVMValidatorService, IXDaiValidatorService
    {
        private readonly string _usdtContractAddress = "0x4ECaBa5870353805a9F068101A40E0f32ed605C6";

        public XDaiValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:XDai:NodeUrl"] ?? "https://rpc.xdaichain.com",
                   configuration["KoreChain:Validators:XDai:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateXDaiTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x4ECaBa5870353805a9F068101A40E0f32ed605C6");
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
