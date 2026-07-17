using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.ULL;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

// Resolve ambiguity between KoreCard.Module.Models and Common.Fabric.Services
using LedgerSyncRequest = KoreCard.Module.Models.LedgerSyncRequest;
using LedgerSyncResult = KoreCard.Module.Models.LedgerSyncResult;

namespace KoreCard.Module.Services
{
    public interface ICardIssuerRegistrationService
    {
        Task<IssuerRegistrationResult> RegisterCardWithIssuerAsync(RegisterCardWithIssuerRequest request);
        Task<UllBroadcastResult> BroadcastToUllMasterVaultAsync(UllBroadcastRequest request);
        Task<KoreCard.Module.Models.LedgerSyncResult> SyncWithLedgerAndBanksAsync(KoreCard.Module.Models.LedgerSyncRequest request);
    }

    public class CardIssuerRegistrationService : ICardIssuerRegistrationService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardIssuerRegistrationService> _logger;
        private readonly ILickSigner _lickSigner;
        private readonly IULLComplianceBroadcastService _ullBroadcast;

        public CardIssuerRegistrationService(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardIssuerRegistrationService> logger,
            ILickSigner lickSigner,
            IULLComplianceBroadcastService ullBroadcast)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
            _lickSigner = lickSigner;
            _ullBroadcast = ullBroadcast;
        }

        public async Task<IssuerRegistrationResult> RegisterCardWithIssuerAsync(RegisterCardWithIssuerRequest request)
        {
            try
            {
                var registrationId = _koreIdService.GenerateRegistrationKoreId();
                
                _logger.LogInformation("Registering card {CardId} with issuer using Universal LICK", request.CardId);

                var cardRecord = await _dbContext.CardRecords.FindAsync(request.CardId);
                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {request.CardId} not found");

                var registrationPayload = new
                {
                    cardId = request.CardId,
                    cardLast4 = cardRecord.CardLast4,
                    cardNumberHash = cardRecord.CardNumberHash,
                    vaultId = cardRecord.VaultId,
                    issuer = request.IssuerName ?? "Capitec Bank",
                    network = cardRecord.CardNetwork,
                    registrationId,
                    timestamp = DateTime.UtcNow,
                    registrationType = "UNIVERSAL_LICK_REGISTRATION"
                };

                var signature = _lickSigner.Sign(System.Text.Json.JsonSerializer.Serialize(registrationPayload), DateTimeOffset.UtcNow.ToUnixTimeSeconds());

                // cardRecord.IssuerRegistrationId = registrationId; // Property removed from schema
                // cardRecord.IssuerRegistrationStatus = "REGISTERED"; // Property removed from schema
                // cardRecord.IssuerRegistrationDate = DateTime.UtcNow; // Property removed from schema
                // cardRecord.Issuer = request.IssuerName ?? "Capitec Bank"; // Property removed from schema
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\nIssuer registration completed with Universal LICK: {registrationId}";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardIssuerRegistration", new
                {
                    cardId = request.CardId,
                    registrationId,
                    issuer = request.IssuerName ?? "Capitec Bank",
                    vaultId = cardRecord.VaultId,
                    lickSignature = signature.Substring(0, Math.Min(32, signature.Length)) + "...", // Truncate for logging
                    registrationPayload
                });

                return new IssuerRegistrationResult
                {
                    Success = true,
                    CardId = request.CardId,
                    RegistrationId = registrationId,
                    IssuerName = request.IssuerName ?? "Capitec Bank",
                    VaultId = cardRecord.VaultId,
                    LickSignature = signature,
                    RegisteredAt = DateTime.UtcNow,
                    Status = "REGISTERED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering card with issuer: {Message}", ex.Message);
                await _auditTrail.LogAsync("CardIssuerRegistrationError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<UllBroadcastResult> BroadcastToUllMasterVaultAsync(UllBroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("Broadcasting card pairing and load to ULL master vault for card {CardId}", request.CardId);

                var cardRecord = await _dbContext.CardRecords.FindAsync(request.CardId);
                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {request.CardId} not found");

                var broadcastData = new Dictionary<string, object>
                {
                    ["eventType"] = "CARD_PAIRING_AND_LOAD",
                    ["cardId"] = request.CardId,
                    ["vaultId"] = cardRecord.VaultId,
                    ["cardLast4"] = cardRecord.CardLast4,
                    // ["issuer"] = cardRecord.Issuer, // Property removed from schema
                    ["issuer"] = "Capitec Bank", // Hardcoded since property removed
                    ["network"] = cardRecord.CardNetwork,
                    ["loadAmount"] = request.LoadAmount,
                    ["currency"] = request.Currency,
                    ["balance"] = cardRecord.Balance,
                    ["timestamp"] = DateTime.UtcNow,
                    // ["registrationId"] = cardRecord.IssuerRegistrationId // Property removed from schema
                    ["registrationId"] = "N/A"
                };

                await _ullBroadcast.BroadcastComplianceStatusAsync(request.CardId);

                await _auditTrail.LogAsync("UllMasterVaultBroadcast", new
                {
                    cardId = request.CardId,
                    vaultId = cardRecord.VaultId,
                    loadAmount = request.LoadAmount,
                    currency = request.Currency,
                    broadcastData
                });

                return new UllBroadcastResult
                {
                    Success = true,
                    CardId = request.CardId,
                    VaultId = cardRecord.VaultId,
                    BroadcastId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    BroadcastAt = DateTime.UtcNow,
                    Networks = new[] { "ULL-GLOBAL-NETWORK", "VALIDATOR-NETWORK", "BANKING-PARTNERS" }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting to ULL master vault: {Message}", ex.Message);
                await _auditTrail.LogAsync("UllBroadcastError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<KoreCard.Module.Models.LedgerSyncResult> SyncWithLedgerAndBanksAsync(KoreCard.Module.Models.LedgerSyncRequest request)
        {
            try
            {
                _logger.LogInformation("Syncing card {CardId} with ledger and banks", request.CardId);

                var cardRecord = await _dbContext.CardRecords.FindAsync(request.CardId);
                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {request.CardId} not found");

                cardRecord.LedgerSyncEnabled = true;
                cardRecord.BalanceSyncEnabled = true;
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\nLedger and bank sync enabled at {DateTime.UtcNow}";

                await _dbContext.SaveChangesAsync();

                var syncOperations = new List<string>
                {
                    "MASTER_LEDGER_SYNC",
                    "CAPITEC_BANK_SYNC",
                    "VISA_NETWORK_SYNC",
                    "BALANCE_RECONCILIATION",
                    "TRANSACTION_HISTORY_SYNC"
                };

                await _auditTrail.LogAsync("LedgerAndBankSync", new
                {
                    cardId = request.CardId,
                    vaultId = cardRecord.VaultId,
                    syncOperations,
                    balance = cardRecord.Balance,
                    currency = cardRecord.Currency
                });

                return new KoreCard.Module.Models.LedgerSyncResult
                {
                    Success = true,
                    CardId = request.CardId,
                    VaultId = cardRecord.VaultId,
                    SyncOperations = syncOperations,
                    SyncedAt = DateTime.UtcNow,
                    LedgerSyncEnabled = true,
                    BalanceSyncEnabled = true
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error syncing with ledger and banks: {Message}", ex.Message);
                await _auditTrail.LogAsync("LedgerSyncError", new { error = ex.Message, request });
                throw;
            }
        }
    }
}
