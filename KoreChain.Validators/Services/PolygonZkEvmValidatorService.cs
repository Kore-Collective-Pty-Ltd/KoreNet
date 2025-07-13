using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IPolygonZkEvmValidatorService
    {
        Task<ValidatorTransactionResult> CreatePolygonZkEvmTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class PolygonZkEvmValidatorService : BaseEVMValidatorService, IPolygonZkEvmValidatorService
    {
        private readonly string _usdtContractAddress = "0x1E4a5963aBFD975d8c9021ce480b42188849D41d";

        public PolygonZkEvmValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:PolygonZkEvm:NodeUrl"] ?? "https://zkevm-rpc.com",
                   configuration["KoreChain:Validators:PolygonZkEvm:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreatePolygonZkEvmTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x1E4a5963aBFD975d8c9021ce480b42188849D41d");
        }
    }
}
