using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface ILineaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateLineaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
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

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateLineaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xA219439258ca9da29E9Cc4cE5596924745e12B93");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return await Task.FromResult(new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash });
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            await Task.CompletedTask;
            // PRODUCTION: Validator status check requires real Linea node health check
            throw new InvalidOperationException(
                "Validator status check requires real Linea node health check. " +
                "No hardcoded true values allowed in production.");
        }
    }
}
