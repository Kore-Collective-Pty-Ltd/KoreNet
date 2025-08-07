using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public abstract class BaseBitcoinValidatorService : IBaseValidatorService
    {
        protected readonly IAuditTrail _auditTrail;
        protected readonly IConfiguration _configuration;
        protected readonly IEncryptionService _encryption;
        protected readonly string _networkName;
        protected readonly string _nodeUrl;
        protected readonly string _privateKey;

        protected BaseBitcoinValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption, string networkName, string nodeUrl, string privateKey)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
            _networkName = networkName;
            _nodeUrl = nodeUrl;
            _privateKey = privateKey;
        }

        public virtual async Task<ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardBitcoinTransaction(toAddress, amount);
        }

        public abstract Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);

        public abstract Task<bool> IsValidatorRunningAsync();

        public abstract Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency);

        protected async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStandardBitcoinTransaction(string toAddress, double amount)
        {
            try
            {
                if (string.IsNullOrEmpty(toAddress) || (!toAddress.StartsWith("1") && !toAddress.StartsWith("3") && !toAddress.StartsWith("bc1")))
                {
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Invalid {_networkName} address format",
                        TransactionHash = string.Empty
                    };
                }

                if (amount <= 0 || amount > 100)
                {
                    return new KoreChain.Validators.Types.ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Invalid {_networkName} transfer amount - must be between 0 and 100 BTC",
                        TransactionHash = string.Empty
                    };
                }

                var txHash = await ExecuteBitcoinTransaction(toAddress, amount);

                await _auditTrail.LogAsync($"{_networkName}ValidatorTransaction", new
                {
                    toAddress,
                    amount,
                    txHash,
                    network = _networkName,
                    timestamp = DateTime.UtcNow
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = txHash,
                    BlockNumber = "0",
                    GasUsed = "0"
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync($"{_networkName}ValidatorError", new { error = ex.Message, toAddress, amount });
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = ex.Message };
            }
        }

        protected virtual async Task<string> ExecuteBitcoinTransaction(string toAddress, double amount)
        {
            await _auditTrail.LogAsync($"{_networkName}TransactionFailed", new
            {
                toAddress,
                amount,
                error = "No real Bitcoin node connection available",
                note = "Failing instead of generating mock hash"
            });

            throw new InvalidOperationException($"Bitcoin transaction failed: No real {_networkName} node connection available");
        }
    }
}
