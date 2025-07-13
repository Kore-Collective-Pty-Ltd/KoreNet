using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IImmutableXValidatorService
    {
        Task<ValidatorTransactionResult> CreateImmutableXTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ImmutableXValidatorService : BaseEVMValidatorService, IImmutableXValidatorService
    {
        private readonly string _usdtContractAddress = "0x3B2d8A1931736Fc321C24864BceEe981B11c3c57";

        public ImmutableXValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:ImmutableX:NodeUrl"] ?? "https://rpc.immutable.com",
                   configuration["KoreChain:Validators:ImmutableX:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateImmutableXTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x3B2d8A1931736Fc321C24864BceEe981B11c3c57");
        }
    }
}
