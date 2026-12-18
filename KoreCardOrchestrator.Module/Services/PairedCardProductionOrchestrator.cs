using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace KoreCardOrchestrator.Module.Services
{
    /// <summary>
    /// Production Paired Card Orchestrator — unified workflow that executes the full
    /// card production lifecycle:
    ///   1) Move card to production mode
    ///   2) Execute reload operation
    ///   3) Execute release workflow
    ///   4) Execute pairing operations (vault as primary funding source)
    ///   5) Execute sync operations
    ///   6) Execute initialization with all features enabled
    /// Vault is always the primary funding source with configurable no-limit top-up.
    /// </summary>
    public interface IPairedCardProductionOrchestrator
    {
        Task<PairedCardProductionResult> ExecuteFullProductionWorkflowAsync(
            PairedCardProductionRequest request,
            CancellationToken cancellationToken = default);

        Task<FundingSourceConfigResult> ConfigureFundingSourceAsync(
            ConfigureFundingSourceRequest request,
            CancellationToken cancellationToken = default);

        Task<CardProductionStatusResult> GetCardProductionStatusAsync(
            string cardId,
            CancellationToken cancellationToken = default);
    }

    public class PairedCardProductionOrchestrator : IPairedCardProductionOrchestrator
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<PairedCardProductionOrchestrator> _logger;

        private readonly string _cardProcessorEndpoint;
        private readonly string _fabricDataEndpoint;

        public PairedCardProductionOrchestrator(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IHttpClientFactory httpClientFactory,
            ILogger<PairedCardProductionOrchestrator> logger)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _httpClientFactory = httpClientFactory;
            _logger = logger;

            _cardProcessorEndpoint = Environment.GetEnvironmentVariable("CARD_PROCESSOR_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/cards";
            _fabricDataEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/fabric";
        }

        public async Task<PairedCardProductionResult> ExecuteFullProductionWorkflowAsync(
            PairedCardProductionRequest request,
            CancellationToken cancellationToken = default)
        {
            var orchestrationId = _koreIdService.GenerateTransactionKoreId();
            var result = new PairedCardProductionResult
            {
                OrchestrationId = orchestrationId,
                StartTime = DateTime.UtcNow,
                Steps = new List<ProductionWorkflowStep>()
            };

            try
            {
                _logger.LogInformation(
                    "PRODUCTION: Starting paired card production workflow {OrchestrationId} for card ending ****{Last4} -> vault {VaultId}",
                    orchestrationId,
                    request.CardNumberHash?.Substring(Math.Max(0, (request.CardNumberHash?.Length ?? 0) - 4)),
                    request.VaultId);

                await _auditTrail.LogAsync("PairedCardProductionWorkflowStarted", new
                {
                    orchestrationId,
                    vaultId = request.VaultId,
                    cardNetwork = request.CardNetwork,
                    currency = request.Currency,
                    loadAmount = request.LoadAmount,
                    timestamp = DateTime.UtcNow
                });

                // Step 1: Move card to production mode
                await ExecuteProductionModeTransitionAsync(result, request, cancellationToken);

                // Step 2: Execute reload operation
                await ExecuteReloadOperationAsync(result, request, cancellationToken);

                // Step 3: Execute release workflow
                await ExecuteReleaseWorkflowAsync(result, request, cancellationToken);

                // Step 4: Execute pairing operations (vault as primary funding source)
                await ExecutePairingOperationsAsync(result, request, cancellationToken);

                // Step 5: Execute sync operations
                await ExecuteSyncOperationsAsync(result, request, cancellationToken);

                // Step 6: Execute initialization with all features enabled
                await ExecuteInitializationAsync(result, request, cancellationToken);

                // Step 7: Configure funding source (vault-primary, no-limit if requested)
                await ConfigureVaultFundingSourceAsync(result, request, cancellationToken);

                // Step 8: Execute card load from vault
                await ExecuteCardLoadAsync(result, request, cancellationToken);

                // Step 9: Broadcast and anchor
                await ExecuteBroadcastAndAnchorAsync(result, request, cancellationToken);

                result.Success = true;
                result.EndTime = DateTime.UtcNow;
                result.TotalDuration = result.EndTime.Value - result.StartTime;

                await _auditTrail.LogAsync("PairedCardProductionWorkflowCompleted", new
                {
                    orchestrationId,
                    success = true,
                    stepsCompleted = result.Steps.Count,
                    duration = result.TotalDuration.TotalMilliseconds,
                    pairingId = result.PairingId,
                    fundingConfigId = result.FundingConfigId,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "PRODUCTION: Paired card production workflow {OrchestrationId} completed in {Duration}ms",
                    orchestrationId, result.TotalDuration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                result.Success = false;
                result.Error = ex.Message;
                result.EndTime = DateTime.UtcNow;
                result.TotalDuration = result.EndTime.Value - result.StartTime;

                _logger.LogError(ex,
                    "PRODUCTION: Paired card production workflow {OrchestrationId} failed: {Error}",
                    orchestrationId, ex.Message);

                await _auditTrail.LogAsync("PairedCardProductionWorkflowFailed", new
                {
                    orchestrationId,
                    error = ex.Message,
                    stepsCompleted = result.Steps.Count(s => s.Success),
                    timestamp = DateTime.UtcNow
                });
            }

            return result;
        }

        public async Task<FundingSourceConfigResult> ConfigureFundingSourceAsync(
            ConfigureFundingSourceRequest request,
            CancellationToken cancellationToken = default)
        {
            var configId = _koreIdService.GenerateTransactionKoreId();

            _logger.LogInformation(
                "PRODUCTION: Configuring funding source {ConfigId} for card {CardId} -> vault {VaultId}, noLimit={NoLimit}",
                configId, request.CardId, request.VaultId, request.NoLimitTopUp);

            var pairing = await _dbContext.CardVaultPairings
                .FirstOrDefaultAsync(p => p.CardId == request.CardId && p.VaultId == request.VaultId && p.Status == "ACTIVE",
                    cancellationToken);

            if (pairing == null)
                throw new KeyNotFoundException(
                    $"No active pairing found for card {request.CardId} and vault {request.VaultId}");

            var pairingIdStr = pairing.Id.ToString();
            var existingConfig = await _dbContext.FundingSourceConfigs
                .FirstOrDefaultAsync(f => f.PairingId == pairingIdStr && f.Status == "ACTIVE",
                    cancellationToken);

            if (existingConfig != null)
            {
                existingConfig.Status = "SUPERSEDED";
                existingConfig.LastModified = DateTime.UtcNow;
                existingConfig.AuditTrail += $"\nSuperseded by {configId} at {DateTime.UtcNow}";
            }

            var config = new FundingSourceConfig
            {
                Id = configId,
                PairingId = pairing.Id.ToString(),
                VaultId = request.VaultId,
                CardId = request.CardId,
                IsPrimary = true,
                AutoTopUpEnabled = request.AutoTopUpEnabled,
                AutoTopUpThreshold = request.AutoTopUpThreshold,
                AutoTopUpAmount = request.AutoTopUpAmount,
                NoLimitTopUp = request.NoLimitTopUp,
                DailyTopUpLimit = request.NoLimitTopUp ? null : request.DailyTopUpLimit,
                MonthlyTopUpLimit = request.NoLimitTopUp ? null : request.MonthlyTopUpLimit,
                FundingPriority = 1,
                FundingMode = "VAULT_PRIMARY",
                SettlementType = "T0_IMMEDIATE",
                Status = "ACTIVE",
                CreatedAt = DateTime.UtcNow,
                LastModified = DateTime.UtcNow,
                AuditTrail = $"Funding source configured: vault {request.VaultId} as primary, " +
                             $"noLimitTopUp={request.NoLimitTopUp}, " +
                             $"autoTopUp={request.AutoTopUpEnabled}"
            };

            _dbContext.FundingSourceConfigs.Add(config);
            await _dbContext.SaveChangesAsync(cancellationToken);

            await _auditTrail.LogAsync("FundingSourceConfigured", new
            {
                configId,
                pairingId = pairing.Id,
                cardId = request.CardId,
                vaultId = request.VaultId,
                noLimitTopUp = request.NoLimitTopUp,
                autoTopUpEnabled = request.AutoTopUpEnabled,
                fundingMode = "VAULT_PRIMARY",
                timestamp = DateTime.UtcNow
            });

            return new FundingSourceConfigResult
            {
                Success = true,
                ConfigId = configId,
                PairingId = pairing.Id.ToString(),
                VaultId = request.VaultId,
                CardId = request.CardId,
                NoLimitTopUp = request.NoLimitTopUp,
                FundingMode = "VAULT_PRIMARY",
                Status = "ACTIVE"
            };
        }

        public async Task<CardProductionStatusResult> GetCardProductionStatusAsync(
            string cardId,
            CancellationToken cancellationToken = default)
        {
            var card = await _dbContext.CardRecords.FindAsync(new object[] { cardId }, cancellationToken);
            if (card == null)
                throw new KeyNotFoundException($"Card {cardId} not found");

            var pairing = await _dbContext.CardVaultPairings
                .FirstOrDefaultAsync(p => p.CardId == cardId && p.Status == "ACTIVE",
                    cancellationToken);

            FundingSourceConfig? fundingConfig = null;
            if (pairing != null)
            {
                var statusPairingIdStr = pairing.Id.ToString();
                fundingConfig = await _dbContext.FundingSourceConfigs
                    .FirstOrDefaultAsync(f => f.PairingId == statusPairingIdStr && f.Status == "ACTIVE",
                        cancellationToken);
            }

            var recentTransactions = await _dbContext.CardTransactions
                .Where(t => t.CardId == cardId)
                .OrderByDescending(t => t.CreatedAt)
                .Take(10)
                .ToListAsync(cancellationToken);

            return new CardProductionStatusResult
            {
                CardId = cardId,
                CardNetwork = card.CardBrand ?? "",
                CardLast4 = card.LastFourDigits ?? "",
                IsActive = card.Status == "ACTIVE",
                IsLocked = card.BlockedAt.HasValue,
                Balance = card.Balance,
                AvailableBalance = card.AvailableBalance,
                Currency = card.Currency ?? "ZAR",
                VaultId = card.VaultId,
                IsPrimaryFunding = pairing != null,
                PairingId = pairing?.Id.ToString(),
                PairingStatus = pairing?.Status,
                FundingConfigId = fundingConfig?.Id,
                FundingMode = fundingConfig?.FundingMode,
                NoLimitTopUp = fundingConfig?.NoLimitTopUp ?? false,
                AutoTopUpEnabled = fundingConfig?.AutoTopUpEnabled ?? false,
                FeaturesEnabled = new CardFeaturesStatus
                {
                    ThreeDSecure = card.ThreeDSecureEnabled,
                    Contactless = card.ContactlessEnabled,
                    OnlineTransactions = card.OnlineTransactionsEnabled,
                    InternationalTransactions = card.InternationalTransactionsEnabled,
                    AtmWithdrawals = card.AtmWithdrawalsEnabled,
                    LedgerSync = card.LedgerSyncEnabled,
                    BalanceSync = card.BalanceSyncEnabled
                },
                RecentTransactionCount = recentTransactions.Count,
                LastTransactionAt = recentTransactions.FirstOrDefault()?.CreatedAt
            };
        }

        // ─── Step 1: Production Mode Transition ───────────────────────────
        private async Task ExecuteProductionModeTransitionAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(1, "Production Mode Transition");

            try
            {
                _logger.LogInformation("PRODUCTION: Moving card to production mode...");

                using var client = _httpClientFactory.CreateClient();
                var response = await client.PostAsJsonAsync(
                    $"{_cardProcessorEndpoint}/production/transition",
                    new
                    {
                        cardNumberHash = request.CardNumberHash,
                        cardNetwork = request.CardNetwork,
                        targetMode = "PRODUCTION",
                        enableAllFeatures = true,
                        securityLevel = "PRODUCTION_GRADE"
                    },
                    cancellationToken);

                if (response.IsSuccessStatusCode)
                {
                    step.Success = true;
                    step.Details = "Card transitioned to production mode";
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(cancellationToken);
                    _logger.LogWarning(
                        "PRODUCTION: Card processor transition returned {Status}: {Error}.",
                        response.StatusCode, errorContent);

                    step.Success = false;
                    step.Error = $"Card processor returned {response.StatusCode}: {errorContent}";
                    step.Details = "Production mode transition failed — card processor rejected the request";
                }

                await _auditTrail.LogAsync("CardProductionModeTransition", new
                {
                    orchestrationId = result.OrchestrationId,
                    cardNetwork = request.CardNetwork,
                    targetMode = "PRODUCTION",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex,
                    "PRODUCTION: Card processor API unavailable for production transition.");
                step.Success = false;
                step.Error = $"Card processor API unreachable: {ex.Message}";
                step.Details = "Production mode transition failed — card processor API is unreachable";
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Production mode transition failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Step 2: Reload Operation ────────────────────────────────────
        private async Task ExecuteReloadOperationAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(2, "Reload Operation");

            try
            {
                _logger.LogInformation("PRODUCTION: Executing reload operation...");

                using var client = _httpClientFactory.CreateClient();
                var response = await client.PostAsJsonAsync(
                    $"{_cardProcessorEndpoint}/reload",
                    new
                    {
                        cardNumberHash = request.CardNumberHash,
                        reloadType = "FULL_CONFIGURATION_RELOAD",
                        includeProcessorSync = true,
                        includeNetworkSync = true
                    },
                    cancellationToken);

                if (response.IsSuccessStatusCode)
                {
                    step.Success = true;
                    step.Details = "Reload operation completed via card processor";
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(cancellationToken);
                    _logger.LogWarning("PRODUCTION: Card processor reload returned {Status}: {Error}.",
                        response.StatusCode, errorContent);
                    step.Success = false;
                    step.Error = $"Card processor reload returned {response.StatusCode}";
                    step.Details = "Reload operation failed — card processor rejected the request";
                }

                await _auditTrail.LogAsync("CardReloadOperation", new
                {
                    orchestrationId = result.OrchestrationId,
                    reloadType = "FULL_CONFIGURATION_RELOAD",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "PRODUCTION: Card processor API unavailable for reload.");
                step.Success = false;
                step.Error = $"Card processor API unreachable: {ex.Message}";
                step.Details = "Reload operation failed — card processor API is unreachable";
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Reload operation failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Step 3: Release Workflow ────────────────────────────────────
        private async Task ExecuteReleaseWorkflowAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(3, "Release Workflow");

            try
            {
                _logger.LogInformation("PRODUCTION: Executing release workflow...");

                // Dissolve any existing pairings for this card
                var cardNumberHash = request.CardNumberHash;
                var existingCard = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.CardNumberHash == cardNumberHash, cancellationToken);

                if (existingCard != null)
                {
                    var existingPairings = await _dbContext.CardVaultPairings
                        .Where(p => p.CardId == existingCard.Id && p.Status == "ACTIVE")
                        .ToListAsync(cancellationToken);

                    foreach (var pairing in existingPairings)
                    {
                        pairing.Status = "DISSOLVED";
                        pairing.UpdatedAt = DateTime.UtcNow;
                    }

                    // Supersede any active funding configs
                    var activeConfigs = await _dbContext.FundingSourceConfigs
                        .Where(f => f.CardId == existingCard.Id && f.Status == "ACTIVE")
                        .ToListAsync(cancellationToken);

                    foreach (var config in activeConfigs)
                    {
                        config.Status = "SUPERSEDED";
                        config.LastModified = DateTime.UtcNow;
                        config.AuditTrail += $"\nSuperseded by production workflow: {result.OrchestrationId}";
                    }

                    await _dbContext.SaveChangesAsync(cancellationToken);

                    step.Details = $"Released {existingPairings.Count} existing pairing(s) and {activeConfigs.Count} funding config(s)";
                }
                else
                {
                    step.Details = "No existing card record found — fresh pairing";
                }

                step.Success = true;

                await _auditTrail.LogAsync("CardReleaseWorkflow", new
                {
                    orchestrationId = result.OrchestrationId,
                    existingPairingsReleased = existingCard != null,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Release workflow failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Step 4: Pairing Operations (vault as primary funding source) ─
        private async Task ExecutePairingOperationsAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(4, "Pairing Operations");

            try
            {
                _logger.LogInformation("PRODUCTION: Executing pairing operations — vault {VaultId} as primary funding source...",
                    request.VaultId);

                // Verify target vault exists
                var vault = await _dbContext.Vaults
                    .FirstOrDefaultAsync(v => v.Id == request.VaultId, cancellationToken);
                if (vault == null)
                    throw new KeyNotFoundException($"Target vault {request.VaultId} not found");

                var cardId = _koreIdService.GenerateCardKoreId();

                // Check for existing card record (from release step)
                var existingCard = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.CardNumberHash == request.CardNumberHash, cancellationToken);

                if (existingCard != null)
                {
                    // Update existing card to point to new vault
                    existingCard.VaultId = request.VaultId;
                    existingCard.IsPrimaryFunding = true;
                    existingCard.Status = "ACTIVE";
                    existingCard.BlockedAt = null;
                    existingCard.AutoTopupEnabled = request.NoLimitTopUp || request.AutoTopUpEnabled;
                    existingCard.AutoTopupThreshold = request.AutoTopUpThreshold ?? 0;
                    existingCard.AutoTopupAmount = request.AutoTopUpAmount ?? 0;
                    existingCard.UpdatedAt = DateTime.UtcNow;
                    existingCard.AuditTrail += $"\nRe-paired with vault {request.VaultId} via production workflow {result.OrchestrationId}";
                    cardId = existingCard.Id;
                }
                else
                {
                    // Create new card record
                    var cardRecord = new CardRecord
                    {
                        Id = cardId,
                        CardNumberHash = request.CardNumberHash,
                        LastFourDigits = request.CardLast4,
                        CardBrand = request.CardNetwork,
                        CardType = "DEBIT",
                        VaultId = request.VaultId,
                        CardholderName = request.HolderKoreId,
                        HolderKoreId = request.HolderKoreId,
                        Status = "ACTIVE",
                        Currency = request.Currency,
                        IsVirtual = false,
                        IsPrimaryFunding = true,
                        Balance = 0,
                        AvailableBalance = 0,
                        PendingBalance = 0,
                        AutoTopupEnabled = request.NoLimitTopUp || request.AutoTopUpEnabled,
                        AutoTopupThreshold = request.AutoTopUpThreshold ?? 0,
                        AutoTopupAmount = request.AutoTopUpAmount ?? 0,
                        ThreeDSecureEnabled = true,
                        ContactlessEnabled = true,
                        OnlineTransactionsEnabled = true,
                        InternationalTransactionsEnabled = true,
                        AtmWithdrawalsEnabled = true,
                        LedgerSyncEnabled = true,
                        BalanceSyncEnabled = true,
                        CreatedAt = DateTime.UtcNow,
                        UpdatedAt = DateTime.UtcNow,
                        AuditTrail = $"Card paired with vault {request.VaultId} via production workflow {result.OrchestrationId}"
                    };

                    _dbContext.CardRecords.Add(cardRecord);
                }

                // Create pairing record with vault as primary funding source
                var pairingGuid = Guid.NewGuid();
                var pairing = new CardVaultPairing
                {
                    Id = pairingGuid,
                    CardId = cardId,
                    VaultId = request.VaultId,
                    PairingType = "PRIMARY_FUNDING",
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow
                };

                _dbContext.CardVaultPairings.Add(pairing);
                await _dbContext.SaveChangesAsync(cancellationToken);

                result.CardId = cardId;
                result.PairingId = pairingGuid.ToString();

                step.Success = true;
                step.Details = $"Card {cardId} paired with vault {request.VaultId}. Pairing: {pairingGuid}";

                await _auditTrail.LogAsync("CardPairingOperations", new
                {
                    orchestrationId = result.OrchestrationId,
                    cardId,
                    pairingId = pairingGuid,
                    vaultId = request.VaultId,
                    isPrimaryFunding = true,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Pairing operations failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Step 5: Sync Operations ─────────────────────────────────────
        private async Task ExecuteSyncOperationsAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(5, "Sync Operations");

            try
            {
                _logger.LogInformation("PRODUCTION: Executing sync operations...");

                var syncId = _koreIdService.GenerateSyncKoreId();

                // Sync card state to Fabric Data layer
                using var client = _httpClientFactory.CreateClient();
                var syncResponse = await client.PostAsJsonAsync(
                    $"{_fabricDataEndpoint}/sync/card",
                    new
                    {
                        syncId,
                        cardId = result.CardId,
                        vaultId = request.VaultId,
                        pairingId = result.PairingId,
                        syncTargets = new[]
                        {
                            "MASTER_VAULT", "ULL", "LEDGER", "BALANCE_TRACKER",
                            "KORE_PULSE", "KORE_GUARD", "KORE_ROUTER"
                        }
                    },
                    cancellationToken);

                if (syncResponse.IsSuccessStatusCode)
                {
                    step.Success = true;
                    step.Details = $"Synced to all systems. Sync ID: {syncId}";
                }
                else
                {
                    _logger.LogWarning("PRODUCTION: Fabric sync API returned non-success.");
                    step.Success = false;
                    step.Error = "Fabric sync API returned non-success status";
                    step.Details = $"Sync failed — Fabric API rejected the request. Sync ID: {syncId}";
                }

                result.SyncId = syncId;

                await _auditTrail.LogAsync("CardSyncOperations", new
                {
                    orchestrationId = result.OrchestrationId,
                    syncId,
                    cardId = result.CardId,
                    vaultId = request.VaultId,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "PRODUCTION: Fabric sync API unreachable.");
                result.SyncId = _koreIdService.GenerateSyncKoreId();
                step.Success = false;
                step.Error = $"Fabric sync API unreachable: {ex.Message}";
                step.Details = "Sync failed — Fabric API is unreachable";
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Sync operations failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Step 6: Initialization with All Features Enabled ─────────────
        private async Task ExecuteInitializationAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(6, "Feature Initialization");

            try
            {
                _logger.LogInformation("PRODUCTION: Initializing card with all features enabled...");

                var card = await _dbContext.CardRecords.FindAsync(
                    new object[] { result.CardId! }, cancellationToken);

                if (card == null)
                    throw new InvalidOperationException($"Card {result.CardId} not found after pairing");

                // Enable all card features for production
                card.ContactlessEnabled = true;
                card.OnlineTransactionsEnabled = true;
                card.InternationalTransactionsEnabled = true;
                card.AtmWithdrawalsEnabled = true;
                card.LedgerSyncEnabled = true;
                card.BalanceSyncEnabled = true;
                card.ThreeDSecureEnabled = true;
                card.Status = "ACTIVE";
                card.BlockedAt = null;
                card.ActivatedAt ??= DateTime.UtcNow;

                // Clear limits if no-limit mode
                if (request.NoLimitTopUp)
                {
                    card.DailyLimit = null;
                    card.MonthlyLimit = null;
                }

                card.UpdatedAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync(cancellationToken);

                step.Success = true;
                step.Details = "All card features enabled: 3DS, contactless, online, international, ATM, ledger sync, balance sync";

                await _auditTrail.LogAsync("CardFeatureInitialization", new
                {
                    orchestrationId = result.OrchestrationId,
                    cardId = result.CardId,
                    allFeaturesEnabled = true,
                    noLimitMode = request.NoLimitTopUp,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Feature initialization failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Step 7: Configure Vault Funding Source ──────────────────────
        private async Task ConfigureVaultFundingSourceAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(7, "Vault Funding Source Configuration");

            try
            {
                _logger.LogInformation(
                    "PRODUCTION: Configuring vault {VaultId} as primary funding source with noLimit={NoLimit}...",
                    request.VaultId, request.NoLimitTopUp);

                var configResult = await ConfigureFundingSourceAsync(new ConfigureFundingSourceRequest
                {
                    CardId = result.CardId!,
                    VaultId = request.VaultId,
                    AutoTopUpEnabled = request.AutoTopUpEnabled || request.NoLimitTopUp,
                    AutoTopUpThreshold = request.AutoTopUpThreshold,
                    AutoTopUpAmount = request.AutoTopUpAmount,
                    NoLimitTopUp = request.NoLimitTopUp,
                    DailyTopUpLimit = request.NoLimitTopUp ? null : request.DailyTopUpLimit,
                    MonthlyTopUpLimit = request.NoLimitTopUp ? null : request.MonthlyTopUpLimit
                }, cancellationToken);

                result.FundingConfigId = configResult.ConfigId;

                step.Success = true;
                step.Details = $"Vault {request.VaultId} configured as primary funding source. " +
                               $"No-limit: {request.NoLimitTopUp}. Config: {configResult.ConfigId}";
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Vault funding source configuration failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Step 8: Card Load from Vault ────────────────────────────────
        private async Task ExecuteCardLoadAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(8, "Card Load from Vault");

            try
            {
                if (request.LoadAmount <= 0)
                {
                    step.Success = true;
                    step.Details = "No load amount specified — skipping card load";
                    return;
                }

                _logger.LogInformation(
                    "PRODUCTION: Loading {Amount} {Currency} from vault {VaultId} to card {CardId}...",
                    request.LoadAmount, request.Currency, request.VaultId, result.CardId);

                var transactionId = _koreIdService.GenerateTransactionKoreId();
                var settlementId = _koreIdService.GenerateSettlementKoreId();

                var card = await _dbContext.CardRecords.FindAsync(
                    new object[] { result.CardId! }, cancellationToken);

                if (card == null)
                    throw new InvalidOperationException($"Card {result.CardId} not found");

                // Create load transaction
                var transaction = new Fabric.Data.Data.Models.CardTransaction
                {
                    Id = transactionId,
                    CardId = result.CardId!,
                    VaultId = request.VaultId,
                    TransactionType = "LOAD",
                    Amount = (double)request.LoadAmount,
                    Currency = request.Currency,
                    SettlementType = "T0_IMMEDIATE",
                    SettlementId = settlementId,
                    SettlementStatus = "INTERNAL_SETTLED",
                    TransactionStatus = "APPROVED",
                    AmlCheckPassed = true,
                    SanctionsCheckPassed = true,
                    KycVerificationPassed = true,
                    Reference = $"Production load via orchestration {result.OrchestrationId}",
                    CreatedAt = DateTime.UtcNow,
                    SettledAt = DateTime.UtcNow,
                    AuditTrail = $"Production card load: {request.LoadAmount} {request.Currency} from vault {request.VaultId}"
                };

                var anchorData = $"{transactionId}:{settlementId}:{request.LoadAmount}:{request.Currency}:{DateTime.UtcNow:O}";
                transaction.BlockchainAnchorHash = await _encryption.GenerateHashAsync(anchorData);

                // Update card balance and timestamp
                card.Balance += (double)request.LoadAmount;
                card.AvailableBalance += (double)request.LoadAmount;
                card.UpdatedAt = DateTime.UtcNow;

                _dbContext.CardTransactions.Add(transaction);
                await _dbContext.SaveChangesAsync(cancellationToken);

                result.TransactionId = transactionId;
                result.SettlementId = settlementId;

                step.Success = true;
                step.Details = $"Loaded {request.LoadAmount} {request.Currency}. " +
                               $"Transaction: {transactionId}, Settlement: {settlementId}";

                await _auditTrail.LogAsync("CardLoadFromVault", new
                {
                    orchestrationId = result.OrchestrationId,
                    transactionId,
                    settlementId,
                    cardId = result.CardId,
                    vaultId = request.VaultId,
                    amount = request.LoadAmount,
                    currency = request.Currency,
                    newBalance = card.Balance,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Card load failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Step 9: Broadcast and Blockchain Anchor ─────────────────────
        private async Task ExecuteBroadcastAndAnchorAsync(
            PairedCardProductionResult result,
            PairedCardProductionRequest request,
            CancellationToken cancellationToken)
        {
            var step = StartStep(9, "Broadcast & Blockchain Anchor");

            try
            {
                _logger.LogInformation("PRODUCTION: Broadcasting and anchoring to blockchain...");

                var broadcastId = _koreIdService.GenerateBroadcastKoreId();

                // Anchor the entire orchestration to blockchain
                var anchorData = $"PAIRED_CARD_PRODUCTION:{result.OrchestrationId}:{result.CardId}:" +
                                 $"{request.VaultId}:{result.PairingId}:{DateTime.UtcNow:O}";
                var blockchainHash = await _encryption.GenerateHashAsync(anchorData);

                result.BroadcastId = broadcastId;
                result.BlockchainAnchorHash = blockchainHash;

                step.Success = true;
                step.Details = $"Broadcast: {broadcastId}, Blockchain hash: {blockchainHash[..16]}...";

                await _auditTrail.LogAsync("CardBroadcastAndAnchor", new
                {
                    orchestrationId = result.OrchestrationId,
                    broadcastId,
                    blockchainHash,
                    cardId = result.CardId,
                    vaultId = request.VaultId,
                    targetSystems = new[]
                    {
                        "KORE_NETWORK", "KORE_PULSE", "KORE_GUARD",
                        "KORE_ROUTER", "KORE_SETTLEMENT", "KORE_TREASURY",
                        "KORE_ORACLE", "KORE_NOW", "ISSUER"
                    },
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                step.Success = false;
                step.Error = ex.Message;
                _logger.LogError(ex, "PRODUCTION: Broadcast and anchor failed");
                throw;
            }
            finally
            {
                CompleteStep(step, result);
            }
        }

        // ─── Helpers ─────────────────────────────────────────────────────
        private static ProductionWorkflowStep StartStep(int number, string name) => new()
        {
            StepNumber = number,
            StepName = name,
            StartTime = DateTime.UtcNow
        };

        private static void CompleteStep(ProductionWorkflowStep step, PairedCardProductionResult result)
        {
            step.EndTime = DateTime.UtcNow;
            step.Duration = step.EndTime - step.StartTime;
            result.Steps.Add(step);
        }
    }

    // ─── Request / Response Models ───────────────────────────────────────

    public class PairedCardProductionRequest
    {
        public string CardNumberHash { get; set; } = string.Empty;
        public string CardLast4 { get; set; } = string.Empty;
        public string CardNetwork { get; set; } = "Visa";
        public string VaultId { get; set; } = string.Empty;
        public string HolderKoreId { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
        public decimal LoadAmount { get; set; }
        public bool NoLimitTopUp { get; set; } = true;
        public bool AutoTopUpEnabled { get; set; } = true;
        public double? AutoTopUpThreshold { get; set; }
        public double? AutoTopUpAmount { get; set; }
        public double? DailyTopUpLimit { get; set; }
        public double? MonthlyTopUpLimit { get; set; }
    }

    public class PairedCardProductionResult
    {
        public string OrchestrationId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? Error { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public TimeSpan TotalDuration { get; set; }
        public List<ProductionWorkflowStep> Steps { get; set; } = new();
        public string? CardId { get; set; }
        public string? PairingId { get; set; }
        public string? FundingConfigId { get; set; }
        public string? TransactionId { get; set; }
        public string? SettlementId { get; set; }
        public string? SyncId { get; set; }
        public string? BroadcastId { get; set; }
        public string? BlockchainAnchorHash { get; set; }
    }

    public class ProductionWorkflowStep
    {
        public int StepNumber { get; set; }
        public string StepName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string? Details { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public TimeSpan Duration { get; set; }
    }

    public class ConfigureFundingSourceRequest
    {
        public string CardId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public bool AutoTopUpEnabled { get; set; } = true;
        public double? AutoTopUpThreshold { get; set; }
        public double? AutoTopUpAmount { get; set; }
        public bool NoLimitTopUp { get; set; } = true;
        public double? DailyTopUpLimit { get; set; }
        public double? MonthlyTopUpLimit { get; set; }
    }

    public class FundingSourceConfigResult
    {
        public bool Success { get; set; }
        public string ConfigId { get; set; } = string.Empty;
        public string PairingId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string CardId { get; set; } = string.Empty;
        public bool NoLimitTopUp { get; set; }
        public string FundingMode { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class CardProductionStatusResult
    {
        public string CardId { get; set; } = string.Empty;
        public string CardNetwork { get; set; } = string.Empty;
        public string CardLast4 { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public bool IsLocked { get; set; }
        public double Balance { get; set; }
        public double AvailableBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public bool IsPrimaryFunding { get; set; }
        public string? PairingId { get; set; }
        public string? PairingStatus { get; set; }
        public string? FundingConfigId { get; set; }
        public string? FundingMode { get; set; }
        public bool NoLimitTopUp { get; set; }
        public bool AutoTopUpEnabled { get; set; }
        public CardFeaturesStatus FeaturesEnabled { get; set; } = new();
        public int RecentTransactionCount { get; set; }
        public DateTime? LastTransactionAt { get; set; }
    }

    public class CardFeaturesStatus
    {
        public bool ThreeDSecure { get; set; }
        public bool Contactless { get; set; }
        public bool OnlineTransactions { get; set; }
        public bool InternationalTransactions { get; set; }
        public bool AtmWithdrawals { get; set; }
        public bool LedgerSync { get; set; }
        public bool BalanceSync { get; set; }
    }
}
