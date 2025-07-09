using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IPolygonPosValidatorService
    {
        Task<ValidatorTransactionResult> CreatePolygonPosTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class PolygonPosValidatorService : BaseEVMValidatorService, IPolygonPosValidatorService
    {
        private readonly string _usdtContractAddress = "0xc2132D05D31c914a87C6611C10748AEb04B58e8F";

        public PolygonPosValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:PolygonPos:NodeUrl"] ?? "https://polygon-rpc.com",
                   configuration["KoreChain:Validators:PolygonPos:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreatePolygonPosTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xc2132D05D31c914a87C6611C10748AEb04B58e8F");
        }
    }
}
