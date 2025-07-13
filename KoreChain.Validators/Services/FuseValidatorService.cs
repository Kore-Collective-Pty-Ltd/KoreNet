using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IFuseValidatorService
    {
        Task<ValidatorTransactionResult> CreateFuseTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FuseValidatorService : BaseEVMValidatorService, IFuseValidatorService
    {
        private readonly string _usdtContractAddress = "0xFaDbBF8Ce7D5b7041bE672561bbA99f79c532e10";

        public FuseValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Fuse:NodeUrl"] ?? "https://rpc.fuse.io",
                   configuration["KoreChain:Validators:Fuse:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateFuseTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xFaDbBF8Ce7D5b7041bE672561bbA99f79c532e10");
        }
    }
}
