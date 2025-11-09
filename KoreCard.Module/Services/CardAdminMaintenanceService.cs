using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardAdminMaintenanceService : ICardAdminMaintenanceService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardAdminMaintenanceService> _logger;

        public CardAdminMaintenanceService(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardAdminMaintenanceService> logger)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<GlobalResyncResult> GlobalResyncPairedCardsAsync(GlobalResyncRequest request)
        {
            var result = new GlobalResyncResult
            {
                StartTime = DateTime.UtcNow,
                DryRun = request.DryRun,
                VaultIdFilter = request.VaultId,
                CardsProcessed = new List<CardResyncDetail>()
            };

            try
            {
                _logger.LogInformation("🔄 Starting global card pairing resync. DryRun: {DryRun}, VaultFilter: {VaultId}, Limit: {Limit}",
                    request.DryRun, request.VaultId ?? "ALL", request.Limit);

                var query = _dbContext.CardRecords
                    .Where(c => c.VaultId != null);

                if (!string.IsNullOrEmpty(request.VaultId))
                {
                    query = query.Where(c => c.VaultId == request.VaultId);
                }

                if (request.UpdatedSince.HasValue)
                {
                    query = query.Where(c => c.LastModified >= request.UpdatedSince.Value);
                }

                var cardsToProcess = await query
                    .OrderBy(c => c.CreatedAt)
                    .Take(request.Limit ?? 1000)
                    .ToListAsync();

                _logger.LogInformation("Found {Count} cards with vault pairings to process", cardsToProcess.Count);

                foreach (var card in cardsToProcess)
                {
                    var detail = new CardResyncDetail
                    {
                        CardId = card.Id,
                        CardLast4 = card.CardLast4,
                        VaultId = card.VaultId,
                        ActionsPerformed = new List<string>()
                    };

                    try
                    {
                        var existingPairings = await _dbContext.CardVaultPairings
                            .Where(p => p.CardId == card.Id)
                            .ToListAsync();

                        if (!existingPairings.Any())
                        {
                            detail.ActionsPerformed.Add("MISSING_PAIRING_DETECTED");

                            if (!request.DryRun)
                            {
                                var pairingId = _koreIdService.GeneratePairingKoreId();
                                var newPairing = new CardVaultPairing
                                {
                                    Id = pairingId,
                                    CardId = card.Id,
                                    VaultId = card.VaultId,
                                    IsPrimaryFunding = card.IsPrimaryFunding,
                                    PairingStatus = "ACTIVE",
                                    PairedAt = DateTime.UtcNow,
                                    AuditTrail = $"Pairing created via global resync for card ****{card.CardLast4} with vault {card.VaultId}"
                                };

                                _dbContext.CardVaultPairings.Add(newPairing);
                                detail.ActionsPerformed.Add($"CREATED_PAIRING:{pairingId}");
                                result.PairingsCreated++;
                            }
                            else
                            {
                                detail.ActionsPerformed.Add("WOULD_CREATE_PAIRING");
                            }
                        }
                        else if (existingPairings.Count > 1)
                        {
                            detail.ActionsPerformed.Add($"MULTIPLE_PAIRINGS_DETECTED:{existingPairings.Count}");

                            var activePairings = existingPairings.Where(p => p.PairingStatus == "ACTIVE").ToList();
                            if (activePairings.Count > 1)
                            {
                                if (!request.DryRun)
                                {
                                    var primaryPairing = activePairings.OrderByDescending(p => p.PairedAt).First();
                                    foreach (var duplicatePairing in activePairings.Where(p => p.Id != primaryPairing.Id))
                                    {
                                        duplicatePairing.PairingStatus = "DISSOLVED";
                                        duplicatePairing.DissolvedAt = DateTime.UtcNow;
                                        duplicatePairing.DissolutionReason = "Duplicate pairing removed during global resync";
                                        duplicatePairing.AuditTrail += $"\nDissolved during global resync at {DateTime.UtcNow}";
                                        detail.ActionsPerformed.Add($"DISSOLVED_DUPLICATE:{duplicatePairing.Id}");
                                    }
                                    result.PairingsNormalized++;
                                }
                                else
                                {
                                    detail.ActionsPerformed.Add("WOULD_DISSOLVE_DUPLICATES");
                                }
                            }
                        }
                        else
                        {
                            var pairing = existingPairings.First();
                            if (pairing.PairingStatus != "ACTIVE")
                            {
                                detail.ActionsPerformed.Add($"INACTIVE_PAIRING:{pairing.PairingStatus}");

                                if (!request.DryRun && card.IsActive)
                                {
                                    pairing.PairingStatus = "ACTIVE";
                                    pairing.AuditTrail += $"\nReactivated during global resync at {DateTime.UtcNow}";
                                    detail.ActionsPerformed.Add("REACTIVATED_PAIRING");
                                    result.PairingsReactivated++;
                                }
                                else if (request.DryRun)
                                {
                                    detail.ActionsPerformed.Add("WOULD_REACTIVATE_PAIRING");
                                }
                            }

                            if (pairing.IsPrimaryFunding != card.IsPrimaryFunding)
                            {
                                detail.ActionsPerformed.Add($"PRIMARY_FUNDING_MISMATCH:Card={card.IsPrimaryFunding},Pairing={pairing.IsPrimaryFunding}");

                                if (!request.DryRun)
                                {
                                    pairing.IsPrimaryFunding = card.IsPrimaryFunding;
                                    pairing.AuditTrail += $"\nPrimary funding flag synced during global resync at {DateTime.UtcNow}";
                                    detail.ActionsPerformed.Add("SYNCED_PRIMARY_FUNDING");
                                }
                                else
                                {
                                    detail.ActionsPerformed.Add("WOULD_SYNC_PRIMARY_FUNDING");
                                }
                            }
                        }

                        if (card.IsActive && (!card.LedgerSyncEnabled || !card.BalanceSyncEnabled))
                        {
                            detail.ActionsPerformed.Add($"SYNC_DISABLED:Ledger={card.LedgerSyncEnabled},Balance={card.BalanceSyncEnabled}");

                            if (!request.DryRun)
                            {
                                card.LedgerSyncEnabled = true;
                                card.BalanceSyncEnabled = true;
                                card.LastModified = DateTime.UtcNow;
                                card.AuditTrail += $"\nSync flags re-enabled during global resync at {DateTime.UtcNow}";
                                detail.ActionsPerformed.Add("RE_ENABLED_SYNC");
                                result.SyncFlagsFixed++;
                            }
                            else
                            {
                                detail.ActionsPerformed.Add("WOULD_RE_ENABLE_SYNC");
                            }
                        }

                        detail.Success = true;
                        result.CardsProcessed.Add(detail);

                        if (!request.DryRun && detail.ActionsPerformed.Any(a => !a.StartsWith("WOULD_")))
                        {
                            await _auditTrail.LogAsync("CardResyncProcessed", new
                            {
                                cardId = card.Id,
                                cardLast4 = card.CardLast4,
                                vaultId = card.VaultId,
                                actions = detail.ActionsPerformed
                            });
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Error processing card {CardId}: {Message}", card.Id, ex.Message);
                        detail.Success = false;
                        detail.Error = ex.Message;
                        result.CardsProcessed.Add(detail);
                        result.ErrorCount++;
                    }
                }

                if (!request.DryRun)
                {
                    await _dbContext.SaveChangesAsync();
                    _logger.LogInformation("✅ Global resync completed. Changes saved to database.");
                }
                else
                {
                    _logger.LogInformation("✅ Global resync dry run completed. No changes saved.");
                }

                result.Success = true;
                result.EndTime = DateTime.UtcNow;
                result.TotalDuration = result.EndTime - result.StartTime;

                await _auditTrail.LogAsync("GlobalCardResyncCompleted", new
                {
                    dryRun = request.DryRun,
                    vaultIdFilter = request.VaultId,
                    cardsProcessed = result.CardsProcessed.Count,
                    pairingsCreated = result.PairingsCreated,
                    pairingsNormalized = result.PairingsNormalized,
                    pairingsReactivated = result.PairingsReactivated,
                    syncFlagsFixed = result.SyncFlagsFixed,
                    errorCount = result.ErrorCount,
                    duration = result.TotalDuration.TotalMilliseconds
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "❌ Global resync failed: {Message}", ex.Message);
                result.Success = false;
                result.Error = ex.Message;
                result.EndTime = DateTime.UtcNow;
                result.TotalDuration = result.EndTime - result.StartTime;
                return result;
            }
        }

        public async Task<ForceReleaseLoadsResult> ForceReleaseLoadsAsync(ForceReleaseLoadsRequest request)
        {
            var result = new ForceReleaseLoadsResult
            {
                StartTime = DateTime.UtcNow,
                DryRun = request.DryRun,
                VaultIdFilter = request.VaultId,
                LoadsProcessed = new List<LoadReleaseDetail>()
            };

            try
            {
                _logger.LogInformation("💳 Starting force release loads. DryRun: {DryRun}, VaultFilter: {VaultId}, Since: {Since}, Limit: {Limit}",
                    request.DryRun, request.VaultId ?? "ALL", request.Since?.ToString("yyyy-MM-dd") ?? "ALL", request.Limit);

                var query = _dbContext.CardTransactions
                    .Where(t => t.TransactionType == "LOAD")
                    .Where(t => t.TransactionStatus != "APPROVED" || t.SettlementStatus != "SETTLED");

                if (!string.IsNullOrEmpty(request.VaultId))
                {
                    query = query.Where(t => t.VaultId == request.VaultId);
                }

                if (request.Since.HasValue)
                {
                    query = query.Where(t => t.CreatedAt >= request.Since.Value);
                }

                var pendingLoads = await query
                    .OrderBy(t => t.CreatedAt)
                    .Take(request.Limit ?? 1000)
                    .ToListAsync();

                _logger.LogInformation("Found {Count} pending load transactions to process", pendingLoads.Count);

                foreach (var load in pendingLoads)
                {
                    var detail = new LoadReleaseDetail
                    {
                        TransactionId = load.Id,
                        CardId = load.CardId,
                        VaultId = load.VaultId,
                        Amount = load.Amount,
                        Currency = load.Currency,
                        OriginalStatus = load.TransactionStatus,
                        OriginalSettlementStatus = load.SettlementStatus,
                        ActionsPerformed = new List<string>()
                    };

                    try
                    {
                        var cardRecord = await _dbContext.CardRecords.FindAsync(load.CardId);
                        if (cardRecord == null)
                        {
                            detail.Success = false;
                            detail.Error = $"Card {load.CardId} not found";
                            result.LoadsProcessed.Add(detail);
                            result.ErrorCount++;
                            continue;
                        }

                        var needsStatusUpdate = load.TransactionStatus != "APPROVED";
                        var needsSettlementUpdate = load.SettlementStatus != "SETTLED";
                        var needsBalanceUpdate = false;

                        var existingLoadTransactions = await _dbContext.CardTransactions
                            .Where(t => t.CardId == load.CardId && t.TransactionType == "LOAD" && t.TransactionStatus == "APPROVED" && t.Id != load.Id)
                            .ToListAsync();

                        var totalAppliedLoads = existingLoadTransactions.Sum(t => t.Amount);
                        var expectedBalance = totalAppliedLoads;

                        if (Math.Abs(cardRecord.Balance - expectedBalance) < 0.01)
                        {
                            needsBalanceUpdate = true;
                            detail.ActionsPerformed.Add($"BALANCE_UPDATE_NEEDED:Current={cardRecord.Balance},Expected={expectedBalance + load.Amount}");
                        }
                        else
                        {
                            detail.ActionsPerformed.Add($"BALANCE_ALREADY_APPLIED:Current={cardRecord.Balance}");
                        }

                        if (!request.DryRun)
                        {
                            if (needsStatusUpdate)
                            {
                                load.TransactionStatus = "APPROVED";
                                detail.ActionsPerformed.Add($"STATUS_UPDATED:{detail.OriginalStatus}->APPROVED");
                            }

                            if (needsSettlementUpdate)
                            {
                                load.SettlementStatus = "SETTLED";
                                load.SettledAt = DateTime.UtcNow;
                                detail.ActionsPerformed.Add($"SETTLEMENT_UPDATED:{detail.OriginalSettlementStatus}->SETTLED");
                            }

                            if (needsBalanceUpdate)
                            {
                                cardRecord.Balance += load.Amount;
                                cardRecord.AvailableBalance += load.Amount;
                                cardRecord.LastModified = DateTime.UtcNow;
                                cardRecord.AuditTrail += $"\nForce released load {load.Id}: +{load.Amount} {load.Currency} at {DateTime.UtcNow}";
                                detail.ActionsPerformed.Add($"BALANCE_APPLIED:+{load.Amount} {load.Currency}");
                                result.BalancesAdjusted++;
                            }

                            load.AuditTrail += $"\nForce released via admin maintenance at {DateTime.UtcNow}";

                            await _auditTrail.LogAsync("LoadForceReleased", new
                            {
                                transactionId = load.Id,
                                cardId = load.CardId,
                                vaultId = load.VaultId,
                                amount = load.Amount,
                                currency = load.Currency,
                                actions = detail.ActionsPerformed
                            });

                            result.LoadsReleased++;
                        }
                        else
                        {
                            if (needsStatusUpdate)
                            {
                                detail.ActionsPerformed.Add("WOULD_UPDATE_STATUS");
                            }
                            if (needsSettlementUpdate)
                            {
                                detail.ActionsPerformed.Add("WOULD_UPDATE_SETTLEMENT");
                            }
                            if (needsBalanceUpdate)
                            {
                                detail.ActionsPerformed.Add("WOULD_APPLY_BALANCE");
                            }
                        }

                        detail.Success = true;
                        result.LoadsProcessed.Add(detail);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Error processing load {TransactionId}: {Message}", load.Id, ex.Message);
                        detail.Success = false;
                        detail.Error = ex.Message;
                        result.LoadsProcessed.Add(detail);
                        result.ErrorCount++;
                    }
                }

                if (!request.DryRun)
                {
                    await _dbContext.SaveChangesAsync();
                    _logger.LogInformation("✅ Force release loads completed. Changes saved to database.");
                }
                else
                {
                    _logger.LogInformation("✅ Force release loads dry run completed. No changes saved.");
                }

                result.Success = true;
                result.EndTime = DateTime.UtcNow;
                result.TotalDuration = result.EndTime - result.StartTime;

                await _auditTrail.LogAsync("ForceReleaseLoadsCompleted", new
                {
                    dryRun = request.DryRun,
                    vaultIdFilter = request.VaultId,
                    loadsProcessed = result.LoadsProcessed.Count,
                    loadsReleased = result.LoadsReleased,
                    balancesAdjusted = result.BalancesAdjusted,
                    errorCount = result.ErrorCount,
                    duration = result.TotalDuration.TotalMilliseconds
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "❌ Force release loads failed: {Message}", ex.Message);
                result.Success = false;
                result.Error = ex.Message;
                result.EndTime = DateTime.UtcNow;
                result.TotalDuration = result.EndTime - result.StartTime;
                return result;
            }
        }
    }
}
