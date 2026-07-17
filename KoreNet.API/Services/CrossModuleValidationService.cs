using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using KoreNet.API.Handlers;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ICrossModuleValidationService
    {
        Task ValidateCardVaultLinkageAsync(string cardId, string vaultId);
        Task ValidateCardFundingAsync(string cardId, string vaultId, decimal amount);
        Task ValidateCardTransactionAsync(string cardId, decimal amount);
        Task ValidatePaymentAsync(string sourceVaultId, string targetAccountId, decimal amount, string currency);
        Task ValidateVaultCreationAsync(string ownerKoreId, string vaultType, decimal initialBalance, string currency);
        Task ValidateVaultTransferAsync(string sourceVaultId, string targetVaultId, decimal amount);
    }

    public class CrossModuleValidationService : ICrossModuleValidationService
    {
        private readonly ILogger<CrossModuleValidationService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IVaultHandler _vaultHandler;

        public CrossModuleValidationService(
            ILogger<CrossModuleValidationService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IVaultHandler vaultHandler)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _vaultHandler = vaultHandler;
        }

        public async Task ValidateCardVaultLinkageAsync(string cardId, string vaultId)
        {
            _logger.LogInformation("Validating card-vault linkage: {CardId} - {VaultId}", cardId, vaultId);

            if (!string.IsNullOrEmpty(vaultId) && !_koreIdService.ValidateKoreId(vaultId))
            {
                throw new ArgumentException($"Invalid vault KoreID format: {vaultId}");
            }

            await _auditTrail.LogAsync("CardVaultLinkageValidated", new { cardId, vaultId });
        }

        public async Task ValidateCardFundingAsync(string cardId, string vaultId, decimal amount)
        {
            _logger.LogInformation("Validating card funding: {CardId} from {VaultId}, amount {Amount}", cardId, vaultId, amount);

            if (amount <= 0)
            {
                throw new ArgumentException("Funding amount must be positive");
            }

            var vaultBalance = await _vaultHandler.GetBalanceAsync(vaultId);
            if (vaultBalance < (double)amount)
            {
                throw new InvalidOperationException($"Insufficient vault balance: {vaultBalance} < {amount}");
            }

            await _auditTrail.LogAsync("CardFundingValidated", new { cardId, vaultId, amount });
        }

        public async Task ValidateCardTransactionAsync(string cardId, decimal amount)
        {
            _logger.LogInformation("Validating card transaction: {CardId}, amount {Amount}", cardId, amount);

            if (amount <= 0)
            {
                throw new ArgumentException("Transaction amount must be positive");
            }

            await _auditTrail.LogAsync("CardTransactionValidated", new { cardId, amount });
        }

        public async Task ValidatePaymentAsync(string sourceVaultId, string targetAccountId, decimal amount, string currency)
        {
            _logger.LogInformation("Validating payment: {SourceVaultId} -> [REDACTED], {Amount} {Currency}", 
                sourceVaultId, amount, currency);

            if (!_koreIdService.ValidateKoreId(sourceVaultId))
            {
                throw new ArgumentException($"Invalid source vault KoreID: {sourceVaultId}");
            }

            if (amount <= 0)
            {
                throw new ArgumentException("Payment amount must be positive");
            }

            var vaultBalance = await _vaultHandler.GetBalanceAsync(sourceVaultId);
            if (vaultBalance < (double)amount)
            {
                throw new InvalidOperationException($"Insufficient vault balance for payment: {vaultBalance} < {amount}");
            }

            await _auditTrail.LogAsync("PaymentValidated", new { sourceVaultId, targetAccountId, amount, currency });
        }

        public async Task ValidateVaultCreationAsync(string ownerKoreId, string vaultType, decimal initialBalance, string currency)
        {
            _logger.LogInformation("Validating vault creation: owner {OwnerKoreId}, type {VaultType}, balance {InitialBalance} {Currency}", 
                ownerKoreId, vaultType, initialBalance, currency);

            if (!_koreIdService.ValidateKoreId(ownerKoreId))
            {
                throw new ArgumentException($"Invalid owner KoreID: {ownerKoreId}");
            }

            if (initialBalance < 0)
            {
                throw new ArgumentException("Initial balance cannot be negative");
            }

            if (string.IsNullOrWhiteSpace(currency) || currency.Length != 3)
            {
                throw new ArgumentException("Invalid currency code");
            }

            await _auditTrail.LogAsync("VaultCreationValidated", new { ownerKoreId, vaultType, initialBalance, currency });
        }

        public async Task ValidateVaultTransferAsync(string sourceVaultId, string targetVaultId, decimal amount)
        {
            _logger.LogInformation("Validating vault transfer: {SourceVaultId} -> {TargetVaultId}, amount {Amount}", 
                sourceVaultId, targetVaultId, amount);

            if (!_koreIdService.ValidateKoreId(sourceVaultId))
            {
                throw new ArgumentException($"Invalid source vault KoreID: {sourceVaultId}");
            }

            if (!_koreIdService.ValidateKoreId(targetVaultId))
            {
                throw new ArgumentException($"Invalid target vault KoreID: {targetVaultId}");
            }

            if (amount <= 0)
            {
                throw new ArgumentException("Transfer amount must be positive");
            }

            var sourceBalance = await _vaultHandler.GetBalanceAsync(sourceVaultId);
            if (sourceBalance < (double)amount)
            {
                throw new InvalidOperationException($"Insufficient balance in source vault: {sourceBalance} < {amount}");
            }

            await _auditTrail.LogAsync("VaultTransferValidated", new { sourceVaultId, targetVaultId, amount });
        }
    }
}
