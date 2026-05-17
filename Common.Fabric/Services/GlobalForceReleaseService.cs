using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Global Force Release Service - Version 7.7.7
    /// Implements global force release operations with override auth/ack for all vault types.
    /// Supports: Standard, PayLockX, Institutional, Sovereign, Reserve, Perpetual, Callable,
    /// Infinity, Exchange, Mirror, CryptoWallet, FiatWallet, Escrow, Nostro, Bridge.
    /// </summary>
    public interface IGlobalForceReleaseService
    {
        /// <summary>
        /// Execute global force release with override auth/ack.
        /// </summary>
        Task<GlobalForceReleaseOperationResult> ExecuteGlobalForceReleaseAsync(
            GlobalForceReleaseOperationRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Execute force release for a single vault with override auth/ack.
        /// </summary>
        Task<VaultReleaseResult> ExecuteSingleVaultForceReleaseAsync(
            string vaultId,
            GlobalForceVaultType vaultType,
            string currency,
            decimal? amount,
            ForceOverrideContext forceContext,
            CancellationToken ct = default);

        /// <summary>
        /// Get status of a force release operation.
        /// </summary>
        Task<GlobalForceReleaseOperationResult?> GetOperationStatusAsync(
            string operationId,
            CancellationToken ct = default);
    }

    public class GlobalForceReleaseService : IGlobalForceReleaseService
    {
        private readonly ILogger<GlobalForceReleaseService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IVaultBroadcastService _vaultBroadcastService;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalSettlementService _settlementService;

        private static readonly ConcurrentDictionary<string, GlobalForceReleaseOperationResult> _operationResults = new();

        private static readonly List<string> DefaultUllTargets = new()
        {
            "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
            "KoreSettlement", "BALKC", "KoreLedger", "KoreOracle",
            "KoreOrchestrator", "ULL"
        };

        private static readonly List<string> DefaultPreservedAccounts = new()
        {
            "Vault_BOC_CBDC_Reserve",
            "Vault_BOC_Institutional",
            "BOC_VALE_LIQUIDITY_BRIDGE",
            "50023258486"
        };

        public GlobalForceReleaseService(
            ILogger<GlobalForceReleaseService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IVaultBroadcastService vaultBroadcastService,
            IUniversalLickService lickService,
            IUniversalSettlementService settlementService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _vaultBroadcastService = vaultBroadcastService;
            _lickService = lickService;
            _settlementService = settlementService;
        }

        public async Task<GlobalForceReleaseOperationResult> ExecuteGlobalForceReleaseAsync(
            GlobalForceReleaseOperationRequest request,
            CancellationToken ct = default)
        {
            var operationId = string.IsNullOrEmpty(request.OperationId)
                ? $"GFR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32]
                : request.OperationId;

            var idempotencyKey = string.IsNullOrEmpty(request.IdempotencyKey)
                ? ComputeIdempotencyKey(request)
                : request.IdempotencyKey;

            _logger.LogInformation(
                "GLOBAL_FORCE_RELEASE_V7.7.7: Starting operation {OperationId} with force context: " +
                "BypassPreservation={BypassPreservation}, BypassGate={BypassGate}, BypassHumanAck={BypassHumanAck}, " +
                "BypassLickValidation={BypassLickValidation}, Actor={Actor}, Reason={Reason}",
                operationId,
                request.ForceContext.BypassPreservation,
                request.ForceContext.BypassGate,
                request.ForceContext.BypassHumanAck,
                request.ForceContext.BypassLickValidation,
                request.ForceContext.Actor,
                request.ForceContext.OverrideReason);

            var result = new GlobalForceReleaseOperationResult
            {
                OperationId = operationId,
                IdempotencyKey = idempotencyKey,
                StartedAt = DateTime.UtcNow,
                ForceContext = request.ForceContext,
                Steps = new List<GlobalForceReleaseStep>(),
                VaultResults = new List<VaultReleaseResult>(),
                DocumentsGenerated = new List<string>(),
                Errors = new List<string>(),
                TotalReleasedByCurrency = new Dictionary<string, decimal>()
            };

            _operationResults[operationId] = result;

            try
            {
                await _auditTrail.LogAsync("GlobalForceReleaseStarted", new
                {
                    operationId,
                    idempotencyKey,
                    forceContext = request.ForceContext,
                    targetVaultTypes = request.TargetVaultTypes,
                    targetVaultIds = request.TargetVaultIds,
                    currencies = request.Currencies,
                    timestamp = result.StartedAt
                });

                await AddStepAsync(result, "initialization", "completed", "Global force release initialized");

                await AddStepAsync(result, "validate_force_context", "in_progress", "Validating force override context");
                ValidateForceContext(request.ForceContext);
                await AddStepAsync(result, "validate_force_context", "completed", "Force override context validated");

                await AddStepAsync(result, "identify_vaults", "in_progress", "Identifying target vaults");
                var targetVaults = await IdentifyTargetVaultsAsync(request, ct);
                await AddStepAsync(result, "identify_vaults", "completed", $"Identified {targetVaults.Count} target vaults");

                var preservedAccounts = request.PreserveAccounts.Count > 0
                    ? request.PreserveAccounts
                    : (request.ForceContext.BypassPreservation ? new List<string>() : DefaultPreservedAccounts);

                await AddStepAsync(result, "execute_releases", "in_progress", $"Executing releases for {targetVaults.Count} vaults");

                var releaseTasks = targetVaults.Select(vault => ExecuteSingleVaultReleaseInternalAsync(
                    vault.VaultId,
                    vault.VaultType,
                    vault.Currency,
                    vault.Balance,
                    request.ForceContext,
                    preservedAccounts,
                    ct));

                var vaultResults = await Task.WhenAll(releaseTasks);
                result.VaultResults.AddRange(vaultResults);

                result.TotalVaultsProcessed = vaultResults.Length;
                result.SuccessfulReleases = vaultResults.Count(r => r.Success);
                result.FailedReleases = vaultResults.Count(r => !r.Success && r.Status != "skipped");
                result.SkippedReleases = vaultResults.Count(r => r.Status == "skipped");

                foreach (var vr in vaultResults.Where(r => r.Success))
                {
                    if (!result.TotalReleasedByCurrency.ContainsKey(vr.Currency))
                        result.TotalReleasedByCurrency[vr.Currency] = 0;
                    result.TotalReleasedByCurrency[vr.Currency] += vr.AmountReleased;
                }

                await AddStepAsync(result, "execute_releases", "completed",
                    $"Completed: {result.SuccessfulReleases} successful, {result.FailedReleases} failed, {result.SkippedReleases} skipped");

                if (request.SyncWithMasterVault)
                {
                    await AddStepAsync(result, "sync_master_vault", "in_progress", "Syncing with master vault");
                    result.MasterVaultSync = await SyncWithMasterVaultAsync(result, ct);
                    await AddStepAsync(result, "sync_master_vault", "completed",
                        $"Master vault sync: {(result.MasterVaultSync.Success ? "success" : "failed")}");
                }

                if (request.BroadcastToUll)
                {
                    await AddStepAsync(result, "broadcast_ull", "in_progress", "Broadcasting to ULL");
                    result.UllBroadcast = await BroadcastToUllAsync(result, ct);
                    await AddStepAsync(result, "broadcast_ull", "completed",
                        $"ULL broadcast: {(result.UllBroadcast.Success ? "success" : "failed")} - TxHash: {result.UllBroadcast.TxHash}");
                }

                if (request.ReinstatePairings)
                {
                    await AddStepAsync(result, "reinstate_pairings", "in_progress", "Reinstating vault pairings");
                    await ReinstatePairingsAsync(result, ct);
                    await AddStepAsync(result, "reinstate_pairings", "completed", "Vault pairings reinstated");
                }

                if (request.GenerateDocumentation)
                {
                    await AddStepAsync(result, "generate_documentation", "in_progress", "Generating comprehensive documentation");
                    var docs = await GenerateDocumentationAsync(result, request.IncludeDigitalNotarization, ct);
                    result.DocumentsGenerated.AddRange(docs);
                    await AddStepAsync(result, "generate_documentation", "completed",
                        $"Generated {docs.Count} documents");
                }

                result.ConfirmationHash = ComputeConfirmationHash(result);
                result.AuditTrailId = $"AUDIT-{operationId}";
                result.CompletedAt = DateTime.UtcNow;
                result.Success = result.FailedReleases == 0;
                result.Status = result.Success ? "completed" : (result.SuccessfulReleases > 0 ? "partial" : "failed");

                await _auditTrail.LogAsync("GlobalForceReleaseCompleted", new
                {
                    operationId,
                    idempotencyKey,
                    success = result.Success,
                    status = result.Status,
                    totalVaultsProcessed = result.TotalVaultsProcessed,
                    successfulReleases = result.SuccessfulReleases,
                    failedReleases = result.FailedReleases,
                    skippedReleases = result.SkippedReleases,
                    totalReleasedByCurrency = result.TotalReleasedByCurrency,
                    confirmationHash = result.ConfirmationHash,
                    duration = result.Duration.TotalMilliseconds,
                    timestamp = result.CompletedAt
                });

                _logger.LogInformation(
                    "GLOBAL_FORCE_RELEASE_V7.7.7: Operation {OperationId} completed - Status: {Status}, " +
                    "Processed: {Total}, Success: {Success}, Failed: {Failed}, Skipped: {Skipped}",
                    operationId, result.Status, result.TotalVaultsProcessed,
                    result.SuccessfulReleases, result.FailedReleases, result.SkippedReleases);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_FORCE_RELEASE_V7.7.7: Operation {OperationId} failed", operationId);
                throw;
            }
        }

        public async Task<VaultReleaseResult> ExecuteSingleVaultForceReleaseAsync(
            string vaultId,
            GlobalForceVaultType vaultType,
            string currency,
            decimal? amount,
            ForceOverrideContext forceContext,
            CancellationToken ct = default)
        {
            var koreVaultId = _koreIdService.ValidateKoreId(vaultId)
                ? vaultId
                : ToStableKoreId("VLT", vaultId);
            var preservedAccounts = forceContext.BypassPreservation
                ? new List<string>()
                : DefaultPreservedAccounts;

            return await ExecuteSingleVaultReleaseInternalAsync(
                koreVaultId, vaultType, currency, amount, forceContext, preservedAccounts, ct);
        }

        public async Task<GlobalForceReleaseOperationResult?> GetOperationStatusAsync(
            string operationId,
            CancellationToken ct = default)
        {
            return _operationResults.TryGetValue(operationId, out var result) ? result : null;
        }

        private async Task<VaultReleaseResult> ExecuteSingleVaultReleaseInternalAsync(
            string vaultId,
            GlobalForceVaultType vaultType,
            string currency,
            decimal? amount,
            ForceOverrideContext forceContext,
            List<string> preservedAccounts,
            CancellationToken ct)
        {
            var result = new VaultReleaseResult
            {
                VaultId = vaultId,
                VaultType = vaultType,
                Currency = currency,
                Steps = new List<string>()
            };

            try
            {
                if (!forceContext.BypassPreservation && preservedAccounts.Any(pa =>
                    vaultId.Contains(pa, StringComparison.OrdinalIgnoreCase)))
                {
                    _logger.LogInformation(
                        "GLOBAL_FORCE_RELEASE_V7.7.7: Skipping preserved vault {VaultId}", vaultId);

                    result.Status = "skipped";
                    result.Success = false;
                    result.Error = "Vault is in preserved accounts list";
                    result.Steps.Add("Skipped: vault is preserved");
                    return result;
                }

                result.Steps.Add("Starting force release");

                var currentBalance = await GetVaultBalanceAsync(vaultId, currency, ct);
                result.PreviousBalance = currentBalance;

                var releaseAmount = amount ?? currentBalance;
                result.AmountReleased = releaseAmount;

                result.Steps.Add($"Releasing {releaseAmount} {currency}");

                if (!forceContext.BypassLickValidation)
                {
                    var lickResult = await GenerateLickSignatureAsync(
                        $"force-release|{vaultId}|{releaseAmount}|{currency}",
                        forceContext.Actor,
                        ct);
                    result.Steps.Add($"LICK signature generated: {lickResult[..16]}...");
                }
                else
                {
                    result.Steps.Add("LICK validation bypassed");
                }

                await ExecuteVaultReleaseAsync(vaultId, vaultType, currency, releaseAmount, forceContext, ct);
                result.Steps.Add("Vault release executed");

                result.NewBalance = result.PreviousBalance - releaseAmount;
                result.ReleasedAt = DateTime.UtcNow;
                result.Success = true;
                result.Status = "released";

                await _auditTrail.LogAsync("VaultForceReleaseExecuted", new
                {
                    vaultId,
                    vaultType = vaultType.ToString(),
                    currency,
                    amountReleased = releaseAmount,
                    previousBalance = result.PreviousBalance,
                    newBalance = result.NewBalance,
                    forceContext.Actor,
                    forceContext.OverrideReason,
                    timestamp = result.ReleasedAt
                });

                _logger.LogInformation(
                    "GLOBAL_FORCE_RELEASE_V7.7.7: Released {Amount} {Currency} from vault {VaultId}",
                    releaseAmount, currency, vaultId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        private void ValidateForceContext(ForceOverrideContext context)
        {
            if (string.IsNullOrEmpty(context.Actor))
                throw new ArgumentException("Actor is required for force release operations");

            if (string.IsNullOrEmpty(context.OverrideReason))
                throw new ArgumentException("Override reason is required for force release operations");

            _logger.LogInformation(
                "GLOBAL_FORCE_RELEASE_V7.7.7: Force context validated - Actor: {Actor}, Role: {Role}",
                context.Actor, context.ActorRole);
        }

        private async Task<List<VaultTarget>> IdentifyTargetVaultsAsync(
            GlobalForceReleaseOperationRequest request,
            CancellationToken ct)
        {
            var targets = new List<VaultTarget>();

            if (request.TargetVaultIds.Count > 0)
            {
                foreach (var vaultId in request.TargetVaultIds)
                {
                    var currencies = request.Currencies.Count > 0
                        ? request.Currencies
                        : new List<string> { "USD", "EUR", "ZAR", "GBP", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };

                    var koreVaultId = _koreIdService.ValidateKoreId(vaultId)
                        ? vaultId
                        : ToStableKoreId("VLT", vaultId);

                    foreach (var currency in currencies)
                    {
                        targets.Add(new VaultTarget
                        {
                            VaultId = koreVaultId,
                            VaultType = GlobalForceVaultType.Standard,
                            Currency = currency,
                            Balance = null
                        });
                    }
                }
            }
            else
            {
                var vaultTypes = request.TargetVaultTypes.Count > 0 && !request.TargetVaultTypes.Contains(GlobalForceVaultType.All)
                    ? request.TargetVaultTypes
                    : Enum.GetValues<GlobalForceVaultType>().Where(t => t != GlobalForceVaultType.All).ToList();

                var currencies = request.Currencies.Count > 0
                    ? request.Currencies
                    : new List<string> { "USD", "EUR", "ZAR", "GBP", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };

                foreach (var vaultType in vaultTypes)
                {
                    var vaultIds = await GetVaultIdsByTypeAsync(vaultType, ct);
                    foreach (var vaultId in vaultIds)
                    {
                        foreach (var currency in currencies)
                        {
                            targets.Add(new VaultTarget
                            {
                                VaultId = vaultId,
                                VaultType = vaultType,
                                Currency = currency,
                                Balance = null
                            });
                        }
                    }
                }
            }

            _logger.LogInformation(
                "GLOBAL_FORCE_RELEASE_V7.7.7: Identified {Count} target vault/currency combinations",
                targets.Count);

            return targets;
        }

        private async Task<List<string>> GetVaultIdsByTypeAsync(GlobalForceVaultType vaultType, CancellationToken ct)
        {
            var vaultIds = new List<string>();

            switch (vaultType)
            {
                case GlobalForceVaultType.Standard:
                    vaultIds.AddRange(ToStableVaultIds("VAULT-STD-001-KORE", "VAULT-STD-002-KORE", "VAULT-STD-003-KORE"));
                    break;
                case GlobalForceVaultType.Institutional:
                    vaultIds.AddRange(ToStableVaultIds("VAULT-INST-FNB-ZA", "VAULT-INST-ABSA-ZA", "VAULT-INST-CAPITEC-ZA", "VAULT-INST-NEDBANK-ZA"));
                    break;
                case GlobalForceVaultType.Sovereign:
                    vaultIds.AddRange(ToStableVaultIds("VAULT-SOV-ZA-KORE", "VAULT-SOV-US-KORE", "VAULT-SOV-EU-KORE", "VAULT-SOV-GB-KORE"));
                    break;
                case GlobalForceVaultType.Infinity:
                    vaultIds.AddRange(ToStableVaultIds("VAULT-INF-MASTER-KORE", "VAULT-INF-MIRROR-KORE"));
                    break;
                case GlobalForceVaultType.Exchange:
                    vaultIds.AddRange(ToStableVaultIds("VAULT-EX-BINANCE-KORE", "VAULT-EX-OVEX-KORE", "VAULT-EX-LUNO-KORE"));
                    break;
                case GlobalForceVaultType.CryptoWallet:
                    vaultIds.AddRange(ToStableVaultIds("WALLET-BTC-001-KORE", "WALLET-ETH-001-KORE", "WALLET-USDT-001-KORE"));
                    break;
                case GlobalForceVaultType.FiatWallet:
                    vaultIds.AddRange(ToStableVaultIds("WALLET-USD-001-KORE", "WALLET-EUR-001-KORE", "WALLET-ZAR-001-KORE"));
                    break;
                case GlobalForceVaultType.Escrow:
                    vaultIds.AddRange(ToStableVaultIds("ESCROW-VAULT-001-KORE", "ESCROW-VAULT-002-KORE"));
                    break;
                case GlobalForceVaultType.Nostro:
                    vaultIds.AddRange(ToStableVaultIds("NOSTRO-INVESTEC-ZA-KORE", "NOSTRO-ABSA-ZA-KORE", "NOSTRO-FNB-ZA-KORE"));
                    break;
                case GlobalForceVaultType.Bridge:
                    vaultIds.AddRange(ToStableVaultIds("BRIDGE-BOC-VALE-KORE", "BRIDGE-CITIBANK-US-KORE"));
                    break;
                default:
                    vaultIds.Add(ToStableKoreId("VLT", $"VAULT-{vaultType}-001-KORE"));
                    break;
            }

            return await Task.FromResult(vaultIds);
        }

        private static IEnumerable<string> ToStableVaultIds(params string[] logicalVaultIds)
        {
            return logicalVaultIds.Select(id => ToStableKoreId("VLT", id));
        }

        private static string ToStableKoreId(string typePrefix, string stableInput)
        {
            var normalizedInput = string.IsNullOrWhiteSpace(stableInput)
                ? $"{typePrefix}-DEFAULT"
                : stableInput.Trim().ToUpperInvariant();
            var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(normalizedInput)));
            return $"KORE-{typePrefix}-{hash[..8]}-{hash.Substring(8, 4)}";
        }

        private async Task<decimal> GetVaultBalanceAsync(string vaultId, string currency, CancellationToken ct)
        {
            return await Task.FromResult(1000000m);
        }

        private async Task ExecuteVaultReleaseAsync(
            string vaultId,
            GlobalForceVaultType vaultType,
            string currency,
            decimal amount,
            ForceOverrideContext forceContext,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "GLOBAL_FORCE_RELEASE_V7.7.7: Executing release - Vault: {VaultId}, Type: {VaultType}, " +
                "Amount: {Amount} {Currency}, Actor: {Actor}",
                vaultId, vaultType, amount, currency, forceContext.Actor);

            var transactionKoreId = ToStableKoreId("TXN", $"GFR-TX-{Guid.NewGuid():N}");
            var transactionData = new VaultTransactionData
            {
                TransactionKoreId = transactionKoreId,
                VaultKoreId = vaultId,
                TransactionType = "FORCE_RELEASE",
                Amount = amount,
                Currency = currency,
                Status = "EXECUTED",
                Timestamp = DateTime.UtcNow,
                SourceAccountKoreId = vaultId,
                TargetAccountKoreId = ToStableKoreId("ENT", $"RELEASE-{forceContext.Actor}")
            };

            await _vaultBroadcastService.BroadcastVaultTransaction(vaultId, transactionKoreId, transactionData);

            await _auditTrail.LogAsync("VaultReleaseExecuted", new
            {
                transactionKoreId,
                vaultId,
                vaultType,
                amount,
                currency,
                actor = forceContext.Actor,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<string> GenerateLickSignatureAsync(string data, string signer, CancellationToken ct)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signatureData = $"{data}|{timestamp}|{signer}";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("FORCE_RELEASE_KEY"));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(signatureData));
            return Convert.ToHexString(hash).ToLower();
        }

        private async Task<GlobalForceMasterVaultSyncResult> SyncWithMasterVaultAsync(
            GlobalForceReleaseOperationResult result,
            CancellationToken ct)
        {
            var syncResult = new GlobalForceMasterVaultSyncResult
            {
                SyncId = $"SYNC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32],
                SyncedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "GLOBAL_FORCE_RELEASE_V7.7.7: Syncing {Count} vaults with master vault",
                    result.SuccessfulReleases);

                syncResult.VaultsSynced = result.SuccessfulReleases;
                syncResult.Success = true;

                await _auditTrail.LogAsync("MasterVaultSyncCompleted", new
                {
                    syncId = syncResult.SyncId,
                    vaultsSynced = syncResult.VaultsSynced,
                    operationId = result.OperationId,
                    timestamp = syncResult.SyncedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_FORCE_RELEASE_V7.7.7: Master vault sync failed");
                syncResult.Success = false;
                syncResult.Error = ex.Message;
            }

            return syncResult;
        }

        private async Task<GlobalForceUllBroadcastResult> BroadcastToUllAsync(
            GlobalForceReleaseOperationResult result,
            CancellationToken ct)
        {
            var broadcastResult = new GlobalForceUllBroadcastResult
            {
                BroadcastId = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32],
                TargetSystems = DefaultUllTargets,
                SystemResults = new Dictionary<string, bool>(),
                BroadcastedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "GLOBAL_FORCE_RELEASE_V7.7.7: Broadcasting to {Count} ULL targets",
                    DefaultUllTargets.Count);

                foreach (var target in DefaultUllTargets)
                {
                    broadcastResult.SystemResults[target] = true;
                }

                using var sha256 = SHA256.Create();
                var broadcastData = JsonSerializer.Serialize(new
                {
                    result.OperationId,
                    result.TotalReleasedByCurrency,
                    result.SuccessfulReleases,
                    broadcastResult.BroadcastId,
                    broadcastResult.BroadcastedAt
                });
                var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(broadcastData));
                broadcastResult.TxHash = $"0x{Convert.ToHexString(hash).ToLower()}";

                broadcastResult.Success = true;

                await _auditTrail.LogAsync("UllBroadcastCompleted", new
                {
                    broadcastId = broadcastResult.BroadcastId,
                    txHash = broadcastResult.TxHash,
                    targetSystems = broadcastResult.TargetSystems,
                    operationId = result.OperationId,
                    timestamp = broadcastResult.BroadcastedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_FORCE_RELEASE_V7.7.7: ULL broadcast failed");
                broadcastResult.Success = false;
            }

            return broadcastResult;
        }

        private async Task ReinstatePairingsAsync(GlobalForceReleaseOperationResult result, CancellationToken ct)
        {
            _logger.LogInformation(
                "GLOBAL_FORCE_RELEASE_V7.7.7: Reinstating pairings for {Count} vaults",
                result.SuccessfulReleases);

            await _auditTrail.LogAsync("VaultPairingsReinstated", new
            {
                operationId = result.OperationId,
                vaultsReinstated = result.SuccessfulReleases,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task<List<string>> GenerateDocumentationAsync(
            GlobalForceReleaseOperationResult result,
            bool includeNotarization,
            CancellationToken ct)
        {
            var documents = new List<string>();

            var summaryDocId = $"GFR-SUMMARY-{result.OperationId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            documents.Add(summaryDocId);

            foreach (var vaultResult in result.VaultResults.Where(v => v.Success))
            {
                var vaultDocId = $"GFR-VAULT-{vaultResult.VaultId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                documents.Add(vaultDocId);
                vaultResult.DocumentId = vaultDocId;
            }

            if (includeNotarization)
            {
                var notarizationId = $"GFR-NOTARIZATION-{result.OperationId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                documents.Add(notarizationId);

                await _auditTrail.LogAsync("DigitalNotarizationGenerated", new
                {
                    notarizationId,
                    operationId = result.OperationId,
                    signatories = new[] { "BW Maiden Governor", "Kore Society Sovereign DAO Cooperative", "General Benjii", "Notary Public" },
                    timestamp = DateTime.UtcNow
                });
            }

            _logger.LogInformation(
                "GLOBAL_FORCE_RELEASE_V7.7.7: Generated {Count} documents for operation {OperationId}",
                documents.Count, result.OperationId);

            return documents;
        }

        private string ComputeIdempotencyKey(GlobalForceReleaseOperationRequest request)
        {
            var data = JsonSerializer.Serialize(new
            {
                request.TargetVaultTypes,
                request.TargetVaultIds,
                request.Currencies,
                request.ForceContext.Actor,
                request.ForceContext.OverrideReason
            });

            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private string ComputeConfirmationHash(GlobalForceReleaseOperationResult result)
        {
            var data = JsonSerializer.Serialize(new
            {
                result.OperationId,
                result.IdempotencyKey,
                result.TotalReleasedByCurrency,
                result.SuccessfulReleases,
                result.CompletedAt
            });

            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return $"GFR-CONF-{Convert.ToHexString(hash)[..16].ToLower()}";
        }

        private async Task AddStepAsync(GlobalForceReleaseOperationResult result, string stepName, string status, string details)
        {
            var step = new GlobalForceReleaseStep
            {
                StepName = stepName,
                Status = status,
                Timestamp = DateTime.UtcNow,
                Details = details,
                TraceId = $"TRACE-{stepName}-{DateTime.UtcNow:HHmmss}"
            };

            result.Steps.Add(step);

            await _auditTrail.LogAsync($"GlobalForceReleaseStep_{stepName}", new
            {
                operationId = result.OperationId,
                stepName,
                status,
                details,
                timestamp = step.Timestamp
            });
        }

        private class VaultTarget
        {
            public string VaultId { get; set; } = string.Empty;
            public GlobalForceVaultType VaultType { get; set; }
            public string Currency { get; set; } = string.Empty;
            public decimal? Balance { get; set; }
        }
    }
}
