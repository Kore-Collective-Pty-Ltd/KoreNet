using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IBobaValidatorService
    {
        Task<ValidatorTransactionResult> CreateBobaTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BobaValidatorService : BaseEVMValidatorService, IBobaValidatorService
    {
        private readonly string _usdtContractAddress = "0x5DE1677344D3Cb0D7D465c10b72A8f60699C062d";

        public BobaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Boba:NodeUrl"] ?? "https://mainnet.boba.network",
                   configuration["KoreChain:Validators:Boba:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateBobaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x5DE1677344D3Cb0D7D465c10b72A8f60699C062d");
        }
    }
}
