using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IMoonriverValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMoonriverTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MoonriverValidatorService : BaseEVMValidatorService, IMoonriverValidatorService
    {
        private readonly string _usdtContractAddress = "0xB44a9B6905aF7c801311e8F4E76932ee959c663C";

        public MoonriverValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Moonriver:NodeUrl"] ?? "https://rpc.api.moonriver.moonbeam.network",
                   configuration["KoreChain:Validators:Moonriver:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMoonriverTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xB44a9B6905aF7c801311e8F4E76932ee959c663C");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            // A non-empty hash is not evidence of on-chain inclusion; fail closed until chain verification is wired.
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                TransactionHash = txHash,
                Error = "Real Moonriver chain verification pending. Configure an RPC endpoint.",
                NetworkName = "Moonriver-PRODUCTION"
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
                        return true;
        }
    }
}
