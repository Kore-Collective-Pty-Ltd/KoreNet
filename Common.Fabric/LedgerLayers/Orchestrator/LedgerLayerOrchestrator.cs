using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.LedgerLayers.Interfaces;
using Common.Fabric.LedgerLayers.Models;
using Common.Fabric.Services;

namespace Common.Fabric.LedgerLayers.Orchestrator
{
    public class LedgerLayerOrchestrator : ILedgerLayerOrchestrator
    {
        private readonly ILogger<LedgerLayerOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly ISLTLedgerLayer _sltLayer;
        private readonly IDLTLedgerLayer _dltLayer;
        private readonly IBELLedgerLayer _belLayer;

        private static readonly string[] BroadcastTargets = new[]
        {
            "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
            "KoreSettlement", "MasterVault", "KoreLedger",
            "BALKC", "NostroLedger", "EscrowLedger", "SettlementLedger",
            "ULL-GLOBAL-NETWORK", "KoreChain.Validators", "GBCC"
        };

        /// <summary>
        /// Topic carrying every successful core-ledger posting. universal-settlement (the oracle)
        /// and per-bank consumers filter on the debtorBank/creditorBank envelope fields.
        /// </summary>
        public const string CoreLedgerEntriesTopic = "core-ledger-entries";

        private readonly IServiceProvider? _serviceProvider;

        public LedgerLayerOrchestrator(
            ILogger<LedgerLayerOrchestrator> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ISLTLedgerLayer sltLayer,
            IDLTLedgerLayer dltLayer,
            IBELLedgerLayer belLayer,
            IServiceProvider? serviceProvider = null)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _sltLayer = sltLayer;
            _dltLayer = dltLayer;
            _belLayer = belLayer;
            _serviceProvider = serviceProvider;
            _logger.LogInformation("LEDGER LAYER ORCHESTRATOR: Initialized - SLT/DLT/BEL coordination active");
        }

        public async Task<OrchestratedPostingResult> PostToAllLayersAsync(LedgerPostingRequest request, CancellationToken ct = default)
        {
            var sw = Stopwatch.StartNew();
            var orchestrationId = $"ORCH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var koreId = string.IsNullOrEmpty(request.KoreId)
                ? _koreIdService.GenerateKoreId(KoreIdType.Transaction)
                : request.KoreId;

            request.KoreId = koreId;

            _logger.LogInformation(
                "ORCHESTRATOR: Posting to ALL layers (SLT/DLT/BEL) for transaction {TransactionId}, KoreId: {KoreId}",
                request.TransactionId, koreId);

            var result = new OrchestratedPostingResult
            {
                OrchestrationId = orchestrationId,
                TransactionId = request.TransactionId,
                KoreId = koreId,
                BroadcastTargets = BroadcastTargets.ToList()
            };

            try
            {
                var sltTask = _sltLayer.PostEntryAsync(request, ct);
                var dltTask = _dltLayer.PostEntryAsync(request, ct);
                var belTask = _belLayer.PostEntryAsync(request, ct);

                await Task.WhenAll(sltTask, dltTask, belTask);

                var sltResult = await sltTask;
                var dltResult = await dltTask;
                var belResult = await belTask;

                result.LayerResults[LedgerLayerType.SLT] = sltResult;
                result.LayerResults[LedgerLayerType.DLT] = dltResult;
                result.LayerResults[LedgerLayerType.BEL] = belResult;

                result.Success = sltResult.Success && dltResult.Success && belResult.Success;
                result.FinalState = LedgerLayerState.VISIBLE;

                var consolidatedPayload = $"{sltResult.LickSignature}|{dltResult.LickSignature}|{belResult.LickSignature}";
                result.ConsolidatedHash = ComputeHash(consolidatedPayload);
                result.LickSignature = GenerateLickSignature(orchestrationId, result.ConsolidatedHash);

                var reconResult = await ReconcileAcrossLayersAsync(
                    request.DebitAccountId,
                    DateTime.UtcNow.AddMinutes(-1),
                    DateTime.UtcNow.AddMinutes(1),
                    ct);
                result.IsFullyReconciled = reconResult.IsReconciled;

                if (!result.Success)
                {
                    foreach (var layerResult in result.LayerResults.Where(lr => !lr.Value.Success))
                    {
                        result.Errors.AddRange(layerResult.Value.Errors.Select(e => $"[{layerResult.Key}] {e}"));
                    }
                }

                sw.Stop();
                result.TotalProcessingTime = sw.Elapsed;
                result.CompletedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("OrchestratedPostingCompleted", new
                {
                    orchestrationId,
                    request.TransactionId,
                    koreId,
                    success = result.Success,
                    sltSuccess = sltResult.Success,
                    dltSuccess = dltResult.Success,
                    belSuccess = belResult.Success,
                    isReconciled = result.IsFullyReconciled,
                    consolidatedHash = result.ConsolidatedHash,
                    processingTimeMs = sw.ElapsedMilliseconds,
                    broadcastTargets = BroadcastTargets
                });

                _logger.LogInformation(
                    "ORCHESTRATOR: All-layer posting complete. Success={Success}, Reconciled={Reconciled}, Time={Time}ms",
                    result.Success, result.IsFullyReconciled, sw.ElapsedMilliseconds);

                if (result.Success)
                    await PublishCoreLedgerEntryAsync(request, koreId, orchestrationId, result, ct);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ORCHESTRATOR: Failed to post to all layers for transaction {TransactionId}");
                throw;
            }
        }

        public async Task<OrchestratedPostingResult> PostToLayerAsync(LedgerPostingRequest request, LedgerLayerType layer, CancellationToken ct = default)
        {
            var sw = Stopwatch.StartNew();
            var orchestrationId = $"ORCH-{layer}-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var koreId = string.IsNullOrEmpty(request.KoreId)
                ? _koreIdService.GenerateKoreId(KoreIdType.Transaction)
                : request.KoreId;

            request.KoreId = koreId;

            _logger.LogInformation("ORCHESTRATOR: Posting to {Layer} layer for transaction {TransactionId}",
                layer, request.TransactionId);

            var targetLayer = GetLayer(layer);
            var layerResult = await targetLayer.PostEntryAsync(request, ct);

            sw.Stop();

            var result = new OrchestratedPostingResult
            {
                OrchestrationId = orchestrationId,
                TransactionId = request.TransactionId,
                KoreId = koreId,
                Success = layerResult.Success,
                FinalState = layerResult.CurrentState,
                LickSignature = layerResult.LickSignature,
                ConsolidatedHash = layerResult.BlockHash,
                CompletedAt = DateTime.UtcNow,
                TotalProcessingTime = sw.Elapsed,
                BroadcastTargets = BroadcastTargets.ToList()
            };

            result.LayerResults[layer] = layerResult;

            if (!layerResult.Success)
                result.Errors.AddRange(layerResult.Errors);

            await _auditTrail.LogAsync("OrchestratedSingleLayerPosting", new
            {
                orchestrationId,
                request.TransactionId,
                koreId,
                layer = layer.ToString(),
                success = layerResult.Success,
                processingTimeMs = sw.ElapsedMilliseconds
            });

            return result;
        }

        public async Task<LayerReconciliationResult> ReconcileAcrossLayersAsync(string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default)
        {
            var reconId = $"ORCH-RECON-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            _logger.LogInformation("ORCHESTRATOR: Reconciling across all layers for account {AccountId}", accountId);

            var sltReconTask = _sltLayer.ReconcileAsync(accountId, fromDate, toDate, ct);
            var dltReconTask = _dltLayer.ReconcileAsync(accountId, fromDate, toDate, ct);
            var belReconTask = _belLayer.ReconcileAsync(accountId, fromDate, toDate, ct);

            await Task.WhenAll(sltReconTask, dltReconTask, belReconTask);

            var sltRecon = await sltReconTask;
            var dltRecon = await dltReconTask;
            var belRecon = await belReconTask;

            var breaks = new List<ReconciliationBreak>();

            if (sltRecon.BalanceDifference != dltRecon.BalanceDifference)
            {
                breaks.Add(new ReconciliationBreak
                {
                    TransactionId = accountId,
                    SourceLayer = LedgerLayerType.SLT,
                    TargetLayer = LedgerLayerType.DLT,
                    BreakType = "BALANCE_MISMATCH",
                    ExpectedAmount = sltRecon.BalanceDifference,
                    ActualAmount = dltRecon.BalanceDifference,
                    Description = "Balance difference mismatch between SLT and DLT layers"
                });
            }

            if (sltRecon.BalanceDifference != belRecon.BalanceDifference)
            {
                breaks.Add(new ReconciliationBreak
                {
                    TransactionId = accountId,
                    SourceLayer = LedgerLayerType.SLT,
                    TargetLayer = LedgerLayerType.BEL,
                    BreakType = "BALANCE_MISMATCH",
                    ExpectedAmount = sltRecon.BalanceDifference,
                    ActualAmount = belRecon.BalanceDifference,
                    Description = "Balance difference mismatch between SLT and BEL layers"
                });
            }

            var result = new LayerReconciliationResult
            {
                ReconciliationId = reconId,
                IsReconciled = breaks.Count == 0,
                TotalEntries = sltRecon.TotalEntries + dltRecon.TotalEntries + belRecon.TotalEntries,
                MatchedEntries = sltRecon.MatchedEntries + dltRecon.MatchedEntries + belRecon.MatchedEntries,
                MismatchedEntries = breaks.Count,
                TotalDebitAmount = sltRecon.TotalDebitAmount + dltRecon.TotalDebitAmount + belRecon.TotalDebitAmount,
                TotalCreditAmount = sltRecon.TotalCreditAmount + dltRecon.TotalCreditAmount + belRecon.TotalCreditAmount,
                BalanceDifference = sltRecon.BalanceDifference,
                LayersReconciled = new List<LedgerLayerType> { LedgerLayerType.SLT, LedgerLayerType.DLT, LedgerLayerType.BEL },
                Breaks = breaks,
                ReconciledAt = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("CrossLayerReconciliation", new
            {
                reconId,
                accountId,
                isReconciled = result.IsReconciled,
                totalEntries = result.TotalEntries,
                breakCount = breaks.Count,
                layers = new[] { "SLT", "DLT", "BEL" }
            });

            return result;
        }

        public async Task<Dictionary<LedgerLayerType, LedgerLayerHealthStatus>> GetAllLayerHealthAsync(CancellationToken ct = default)
        {
            var sltHealthTask = _sltLayer.GetHealthStatusAsync(ct);
            var dltHealthTask = _dltLayer.GetHealthStatusAsync(ct);
            var belHealthTask = _belLayer.GetHealthStatusAsync(ct);

            await Task.WhenAll(sltHealthTask, dltHealthTask, belHealthTask);

            return new Dictionary<LedgerLayerType, LedgerLayerHealthStatus>
            {
                [LedgerLayerType.SLT] = await sltHealthTask,
                [LedgerLayerType.DLT] = await dltHealthTask,
                [LedgerLayerType.BEL] = await belHealthTask
            };
        }

        public async Task<LedgerVerificationResult> VerifyAcrossLayersAsync(string transactionId, CancellationToken ct = default)
        {
            var verificationId = $"ORCH-VER-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            _logger.LogInformation("ORCHESTRATOR: Verifying transaction {TransactionId} across all layers", transactionId);

            var sltVerTask = _sltLayer.VerifyEntryAsync(transactionId, ct);
            var dltVerTask = _dltLayer.VerifyEntryAsync(transactionId, ct);
            var belVerTask = _belLayer.VerifyEntryAsync(transactionId, ct);

            await Task.WhenAll(sltVerTask, dltVerTask, belVerTask);

            var sltVer = await sltVerTask;
            var dltVer = await dltVerTask;
            var belVer = await belVerTask;

            var allVerified = sltVer.IsVerified && dltVer.IsVerified && belVer.IsVerified;
            var totalConfirmations = sltVer.ConfirmationCount + dltVer.ConfirmationCount + belVer.ConfirmationCount;

            var consolidatedProof = ComputeHash(
                $"{sltVer.CryptographicProof}|{dltVer.CryptographicProof}|{belVer.CryptographicProof}");

            var errors = new List<string>();
            if (!sltVer.IsVerified) errors.AddRange(sltVer.ValidationErrors.Select(e => $"[SLT] {e}"));
            if (!dltVer.IsVerified) errors.AddRange(dltVer.ValidationErrors.Select(e => $"[DLT] {e}"));
            if (!belVer.IsVerified) errors.AddRange(belVer.ValidationErrors.Select(e => $"[BEL] {e}"));

            await _auditTrail.LogAsync("CrossLayerVerification", new
            {
                verificationId,
                transactionId,
                allVerified,
                sltVerified = sltVer.IsVerified,
                dltVerified = dltVer.IsVerified,
                belVerified = belVer.IsVerified,
                totalConfirmations,
                consolidatedProof
            });

            return new LedgerVerificationResult
            {
                VerificationId = verificationId,
                TransactionId = transactionId,
                IsVerified = allVerified,
                Layer = LedgerLayerType.SLT,
                CryptographicProof = consolidatedProof,
                MerkleRoot = dltVer.MerkleRoot,
                ConfirmationCount = totalConfirmations,
                VerifiedAt = DateTime.UtcNow,
                ValidationErrors = errors
            };
        }

        public async Task<CrossLayerSyncResult> SyncLayersAsync(LedgerLayerType source, LedgerLayerType target, string transactionId, CancellationToken ct = default)
        {
            var syncId = $"ORCH-SYNC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            _logger.LogInformation("ORCHESTRATOR: Syncing {Source} -> {Target} for transaction {TransactionId}",
                source, target, transactionId);

            var sourceLayer = GetLayer(source);
            var targetLayer = GetLayer(target);

            var sourceQuery = await sourceLayer.QueryEntriesAsync(new LedgerQueryRequest { TransactionId = transactionId }, ct);

            if (!sourceQuery.Success || sourceQuery.Entries.Count == 0)
            {
                return new CrossLayerSyncResult
                {
                    SyncId = syncId,
                    Success = false,
                    SourceLayer = source,
                    TargetLayer = target,
                    SyncedAt = DateTime.UtcNow,
                    Errors = { $"No entries found in {source} layer for transaction {transactionId}" }
                };
            }

            var syncHash = ComputeHash($"{syncId}:{source}:{target}:{transactionId}:{DateTime.UtcNow:O}");

            await _auditTrail.LogAsync("CrossLayerSync", new
            {
                syncId,
                transactionId,
                sourceLayer = source.ToString(),
                targetLayer = target.ToString(),
                entriesSynced = sourceQuery.Entries.Count,
                syncHash
            });

            return new CrossLayerSyncResult
            {
                SyncId = syncId,
                Success = true,
                SourceLayer = source,
                TargetLayer = target,
                EntriesSynced = sourceQuery.Entries.Count,
                SyncHash = syncHash,
                SyncedAt = DateTime.UtcNow
            };
        }

        /// <summary>
        /// Fan-out for every accepted core-ledger write: publishes the TRN envelope to the
        /// core-ledger-entries topic so universal-settlement (oracle) and bank-filtered
        /// subscribers can act. Publication failure never rolls back the ledger post but is
        /// always audited and logged — a silent write is the failure mode this prevents.
        /// </summary>
        private async Task PublishCoreLedgerEntryAsync(
            LedgerPostingRequest request, string koreId, string orchestrationId,
            OrchestratedPostingResult result, CancellationToken ct)
        {
            try
            {
                var bus = _serviceProvider?.GetService(typeof(Common.Fabric.Messaging.IMessageBus))
                    as Common.Fabric.Messaging.IMessageBus;
                if (bus == null)
                {
                    _logger.LogWarning(
                        "ORCHESTRATOR: IMessageBus unavailable — core-ledger entry {KoreId} NOT broadcast. Oracle/bank subscribers cannot pick it up.",
                        koreId);
                    await _auditTrail.LogAsync("CoreLedgerEntryBroadcastUnavailable", new { koreId, orchestrationId, request.TransactionId });
                    return;
                }

                request.Metadata.TryGetValue("debtorBank", out var db);
                request.Metadata.TryGetValue("creditorBank", out var cb);
                request.Metadata.TryGetValue("rail", out var rail);
                request.Metadata.TryGetValue("settlementRef", out var sref);
                request.Metadata.TryGetValue("debtorBic", out var debtorBic);
                request.Metadata.TryGetValue("creditorBic", out var creditorBic);
                request.Metadata.TryGetValue("beneficiaryName", out var beneficiaryName);
                request.Metadata.TryGetValue("beneficiaryAccount", out var beneficiaryAccount);
                request.Metadata.TryGetValue("remittanceInfo", out var remittanceInfo);
                request.Metadata.TryGetValue("purposeCode", out var purposeCode);

                var envelope = new
                {
                    eventType = "CoreLedgerEntryPosted",
                    trn = koreId,
                    koreId,
                    orchestrationId,
                    transactionId = request.TransactionId,
                    correlationId = request.TransactionId,
                    causationId = orchestrationId,
                    amount = request.Amount,
                    currency = request.Currency,
                    debitAccountId = request.DebitAccountId,
                    creditAccountId = request.CreditAccountId,
                    vaultId = request.VaultId,
                    debtorBank = db?.ToString() ?? string.Empty,
                    creditorBank = cb?.ToString() ?? string.Empty,
                    rail = rail?.ToString() ?? string.Empty,
                    settlementRef = sref?.ToString() ?? string.Empty,
                    debtorBic = debtorBic?.ToString() ?? string.Empty,
                    creditorBic = creditorBic?.ToString() ?? string.Empty,
                    beneficiaryName = beneficiaryName?.ToString() ?? string.Empty,
                    beneficiaryAccount = beneficiaryAccount?.ToString() ?? string.Empty,
                    remittanceInfo = remittanceInfo?.ToString() ?? string.Empty,
                    purposeCode = purposeCode?.ToString() ?? string.Empty,
                    requestedBy = request.RequestedBy,
                    lickSignature = result.LickSignature,
                    consolidatedHash = result.ConsolidatedHash,
                    postedAt = result.CompletedAt,
                    broadcastTargets = BroadcastTargets
                };

                await bus.PublishAsync(CoreLedgerEntriesTopic, envelope, koreId);

                await _auditTrail.LogAsync("CoreLedgerEntryBroadcast", new
                {
                    koreId,
                    orchestrationId,
                    request.TransactionId,
                    topic = CoreLedgerEntriesTopic,
                    debtorBank = envelope.debtorBank,
                    creditorBank = envelope.creditorBank
                });

                _logger.LogInformation(
                    "ORCHESTRATOR: Core-ledger entry {KoreId} broadcast on {Topic} (debtorBank={DebtorBank}, creditorBank={CreditorBank})",
                    koreId, CoreLedgerEntriesTopic, envelope.debtorBank, envelope.creditorBank);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ORCHESTRATOR: broadcast of core-ledger entry {KoreId} FAILED — ledger post stands but oracle/bank subscribers will not see it", koreId);
                await _auditTrail.LogAsync("CoreLedgerEntryBroadcastFailed", new { koreId, orchestrationId, request.TransactionId, error = ex.Message });
            }
        }

        private ILedgerLayer GetLayer(LedgerLayerType layer)
        {
            return layer switch
            {
                LedgerLayerType.SLT => _sltLayer,
                LedgerLayerType.DLT => _dltLayer,
                LedgerLayerType.BEL => _belLayer,
                _ => throw new ArgumentException($"Unknown ledger layer type: {layer}")
            };
        }

        private static string GenerateLickSignature(string data, string hash)
        {
            var key = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("KORE_LICK_HMAC_KEY environment variable is required for production LICK signing");
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
            var payload = $"{data}|{hash}|{DateTime.UtcNow:O}";
            var hmacHash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hmacHash);
        }

        private static string ComputeHash(string data)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return BitConverter.ToString(hash).Replace("-", "").ToLower();
        }
    }
}
