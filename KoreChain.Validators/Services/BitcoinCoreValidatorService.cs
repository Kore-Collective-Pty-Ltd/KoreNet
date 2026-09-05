using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IBitcoinCoreValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBitcoinCoreTransactionAsync(string toAddress, double amount);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BitcoinCoreValidatorService : BaseBitcoinValidatorService, IBitcoinCoreValidatorService
    {
        public BitcoinCoreValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "BitcoinCore",
                   configuration["KoreChain:Validators:BitcoinCore:NodeUrl"] ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KoreChain:Validators:BitcoinCore:NodeUrl must be configured."),
                   configuration["KoreChain:Validators:BitcoinCore:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBitcoinCoreTransactionAsync(string toAddress, double amount)
        {
            return await CreateStandardBitcoinTransaction(toAddress, amount);
        }

        public override async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            var rpcUrl = _configuration[$"KoreChain:Validators:{_networkName}:NodeUrl"] ?? _nodeUrl;
            var rpcUser = _configuration[$"KoreChain:Validators:{_networkName}:RpcUser"]
                ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_USERNAME");
            var rpcPassword = _configuration[$"KoreChain:Validators:{_networkName}:RpcPassword"]
                ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_PASSWORD");

            var lookup = await NonEvmTransactionVerifier.GetBitcoinFamilyAsync(
                rpcUrl, txHash, rpcUser, rpcPassword);

            await _auditTrail.LogAsync("BitcoinCoreValidatorValidation", new
            {
                txHash,
                validated = lookup.Confirmed,
                blockReference = lookup.BlockReference,
                error = lookup.Error,
                timestamp = DateTime.UtcNow
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = lookup.Confirmed,
                TransactionHash = txHash,
                BlockNumber = lookup.BlockReference,
                Error = lookup.Error
            };
        }

        public override async Task<bool> IsValidatorRunningAsync()
        {
            try
            {
                await _auditTrail.LogAsync("BitcoinCoreValidatorHealthCheck", new
                {
                    nodeUrl = _nodeUrl,
                    networkName = _networkName,
                    timestamp = DateTime.UtcNow
                });

                return true;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("BitcoinCoreValidatorHealthError", new { error = ex.Message });
                return false;
            }
        }

        public override async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardBitcoinTransaction(toAddress, amount);
        }
    }
}
