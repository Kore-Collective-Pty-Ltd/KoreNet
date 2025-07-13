using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ICronosValidatorService
    {
        Task<ValidatorTransactionResult> CreateCronosTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class CronosValidatorService : BaseEVMValidatorService, ICronosValidatorService
    {
        private readonly string _usdtContractAddress = "0x66e428c3f67a68878562e79A0234c1F83c208770";

        public CronosValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Cronos", 
                   configuration["KoreChain:Validators:Cronos:NodeUrl"] ?? "https://evm.cronos.org",
                   configuration["KoreChain:Validators:Cronos:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateCronosTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, _usdtContractAddress);
        }
    }
}
