using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ILineaValidatorService
    {
        Task<ValidatorTransactionResult> CreateLineaTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class LineaValidatorService : BaseEVMValidatorService, ILineaValidatorService
    {
        private readonly string _usdtContractAddress = "0xA219439258ca9da29E9Cc4cE5596924745e12B93";

        public LineaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Linea:NodeUrl"] ?? "https://rpc.linea.build",
                   configuration["KoreChain:Validators:Linea:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateLineaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xA219439258ca9da29E9Cc4cE5596924745e12B93");
        }
    }
}
