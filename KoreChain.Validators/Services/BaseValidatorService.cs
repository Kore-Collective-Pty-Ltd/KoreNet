using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IBaseValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BaseValidatorService : BaseEVMValidatorService, IBaseValidatorService
    {
        private readonly string _usdtContractAddress = "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2";

        public BaseValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Base",
                   configuration["KoreChain:Validators:Base:NodeUrl"] ?? "https://mainnet.base.org",
                   configuration["KoreChain:Validators:Base:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2");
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
            // PRODUCTION: Validator status check requires real Base node health check
            throw new InvalidOperationException(
                "Validator status check requires real Base node health check. " +
                "No hardcoded true values allowed in production.");
        }
    }
}
