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
using Common.Fabric.SettlementTruth;

namespace RailSync.Module.Services
{
    /// <summary>
    /// LEDGER SYNC SERVICE
    /// Version: 7.7.7
    /// 
    /// Synchronizes ledger entries across the three-way reconciliation truth:
    /// - Nostro (external bank account)
    /// - GL (General Ledger - accounting truth)
    /// - Sub-ledger (customer truth)
    /// 
    /// Key capabilities:
    /// - Three-way ledger synchronization (Nostro ↔ GL ↔ Sub-ledger)
    /// - Ledger state progression: PENDING → POSTED → SETTLED → SYNCED → ANCHORED → VERIFIED
    /// - Divergence detection and break creation
    /// - Ledger inventory routing for settlements
    /// - Hub node connectivity for UETR approval visibility
    /// - CoreLedger and KoreLedger state tracking
    /// 
    /// Ledger Progression Signals:
    /// - CoreLedger: PENDING → POSTED → SETTLED
    /// - KoreLedger: SYNCED → ANCHORED → VERIFIED
    /// </summary>
    public interface ILedgerSyncService
    {
        Task<LedgerSyncResult> SyncLedgerAsync(string koreId, LedgerSyncContext context, CancellationToken ct = default);
        Task<LedgerSyncResult> SyncByUetrAsync(Guid uetr, LedgerSyncContext context, CancellationToken ct = default);
        Task<LedgerStateRecord> GetLedgerStateAsync(string koreId, CancellationToken ct = default);
        Task<ThreeWayReconciliationResult> PerformThreeWayReconciliationAsync(string koreId, CancellationToken ct = default);
        Task<List<LedgerStateRecord>> GetDivergentLedgersAsync(int limit = 100, CancellationToken ct = default);
        Task<List<LedgerStateRecord>> GetPendingPostingsAsync(int limit = 100, CancellationToken ct = default);
        Task<LedgerProgressionResult> ProgressLedgerStateAsync(string koreId, LedgerProgressionContext context, CancellationToken ct = default);
        Task<LedgerBatchSyncResult> BatchSyncAsync(List<string> koreIds, LedgerSyncContext context, CancellationToken ct = default);
        Task<LedgerInventoryRoutingResult> RouteFundsToLedgerInventoryAsync(string koreId, LedgerInventoryRoutingContext context, CancellationToken ct = default);
        Task<HubNodeConnectionResult> ConnectToHubNodeAsync(string hubNodeId, HubNodeConnectionContext context, CancellationToken ct = default);
        Task<LedgerAnchorResult> AnchorToKoreLedgerAsync(string koreId, CancellationToken ct = default);
    }

    public class LedgerSyncService : ILedgerSyncService
    {
        private readonly ILogger<LedgerSyncService> _logger;
        private static readonly ConcurrentDictionary<string, LedgerStateRecord> _ledgerRecords = new();
        private static readonly ConcurrentDictionary<Guid, string> _uetrToKoreId = new();
        private static readonly ConcurrentDictionary<string, HubNodeConnection> _hubNodeConnections = new();

        public LedgerSyncService(ILogger<LedgerSyncService> logger)
        {
            _logger = logger;
        }

        public async Task<LedgerSyncResult> SyncLedgerAsync(string koreId, LedgerSyncContext context, CancellationToken ct = default)
        {
            var result = new LedgerSyncResult
            {
                KoreId = koreId,
                SyncedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation("LEDGER_SYNC: Starting sync for KoreId {KoreId}", koreId);

                if (!_ledgerRecords.TryGetValue(koreId, out var record))
                {
                    record = new LedgerStateRecord
                    {
                        Id = Guid.NewGuid(),
                        KoreId = koreId,
                        Uetr = context.Uetr,
                        CreatedAt = DateTime.UtcNow,
                        CoreLedgerState = CoreLedgerState.PENDING,
                        KoreLedgerState = KoreLedgerState.PENDING,
                        Amount = context.Amount,
                        Currency = context.Currency
                    };
                    _ledgerRecords[koreId] = record;
                    if (context.Uetr.HasValue)
                    {
                        _uetrToKoreId[context.Uetr.Value] = koreId;
                    }
                }

                if (context.NostroEntry != null)
                {
                    record.NostroEntry = context.NostroEntry;
                    record.NostroSynced = true;
                    record.NostroSyncedAt = DateTime.UtcNow;
                }

                if (context.GlEntry != null)
                {
                    record.GlEntry = context.GlEntry;
                    record.GlSynced = true;
                    record.GlSyncedAt = DateTime.UtcNow;
                }

                if (context.SubledgerEntry != null)
                {
                    record.SubledgerEntry = context.SubledgerEntry;
                    record.SubledgerSynced = true;
                    record.SubledgerSyncedAt = DateTime.UtcNow;
                }

                var reconciliation = await PerformThreeWayReconciliationAsync(koreId, ct);
                record.LastReconciliationAt = DateTime.UtcNow;
                record.ReconciliationStatus = reconciliation.Status;
                record.NostroGlBalanced = reconciliation.NostroGlBalanced;
                record.GlSubledgerBalanced = reconciliation.GlSubledgerBalanced;

                if (!reconciliation.IsBalanced)
                {
                    record.IsDivergent = true;
                    record.DivergenceType = reconciliation.DivergenceType;
                    record.DivergenceDescription = reconciliation.DivergenceDescription;
                    record.DivergenceDetectedAt = DateTime.UtcNow;
                }

                record.LastSyncedAt = DateTime.UtcNow;
                record.SyncCount++;
                record.UpdatedAt = DateTime.UtcNow;

                result.Success = true;
                result.StateRecord = record;
                result.Reconciliation = reconciliation;

                // TRUTH CONTROL (FactLedger read): surface the independent
                // settlement-evidence projection for this payment alongside
                // local sync state. Sync reports what the fact ledger
                // records — it never upgrades local state into a stronger
                // settlement claim.
                result.FactLedger = await RailSyncTruthGuards.ProjectSettlementFactsAsync(koreId, ct);

                _logger.LogInformation(
                    "LEDGER_SYNC: Sync completed for KoreId {KoreId}. CoreLedger: {CoreState}, KoreLedger: {KoreState}, Balanced: {IsBalanced}",
                    koreId, record.CoreLedgerState, record.KoreLedgerState, reconciliation.IsBalanced);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC: Failed to sync ledger for KoreId {KoreId}", koreId);
                result.ErrorCode = "SYNC_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<LedgerSyncResult> SyncByUetrAsync(Guid uetr, LedgerSyncContext context, CancellationToken ct = default)
        {
            if (_uetrToKoreId.TryGetValue(uetr, out var koreId))
            {
                context.Uetr = uetr;
                return await SyncLedgerAsync(koreId, context, ct);
            }

            if (!string.IsNullOrEmpty(context.KoreId))
            {
                context.Uetr = uetr;
                return await SyncLedgerAsync(context.KoreId, context, ct);
            }

            return new LedgerSyncResult
            {
                Success = false,
                SyncedAt = DateTime.UtcNow,
                ErrorCode = "KOREID_NOT_FOUND",
                ErrorMessage = $"No KoreId found for UETR {uetr}"
            };
        }

        public Task<LedgerStateRecord> GetLedgerStateAsync(string koreId, CancellationToken ct = default)
        {
            if (_ledgerRecords.TryGetValue(koreId, out var record))
            {
                return Task.FromResult(record); // Production: sync result wrapped
            }
            throw new KeyNotFoundException($"Ledger state for KoreId {koreId} not found");
        }

        public Task<ThreeWayReconciliationResult> PerformThreeWayReconciliationAsync(string koreId, CancellationToken ct = default)
        {
            var result = new ThreeWayReconciliationResult
            {
                KoreId = koreId,
                ReconciledAt = DateTime.UtcNow
            };

            if (!_ledgerRecords.TryGetValue(koreId, out var record))
            {
                result.Status = "NOT_FOUND";
                result.IsBalanced = false;
                return Task.FromResult(result); // Production: sync result wrapped
            }

            var nostroAmount = record.NostroEntry?.Amount ?? 0;
            var glAmount = record.GlEntry?.Amount ?? 0;
            var subledgerAmount = record.SubledgerEntry?.Amount ?? 0;

            result.NostroAmount = nostroAmount;
            result.GlAmount = glAmount;
            result.SubledgerAmount = subledgerAmount;

            result.NostroGlBalanced = Math.Abs(nostroAmount - glAmount) < 0.01m;
            result.GlSubledgerBalanced = Math.Abs(glAmount - subledgerAmount) < 0.01m;
            result.IsBalanced = result.NostroGlBalanced && result.GlSubledgerBalanced;

            if (!result.NostroGlBalanced)
            {
                result.DivergenceType = "NOSTRO_GL_MISMATCH";
                result.DivergenceDescription = $"Nostro ({nostroAmount}) != GL ({glAmount})";
                result.NostroGlVariance = nostroAmount - glAmount;
            }
            else if (!result.GlSubledgerBalanced)
            {
                result.DivergenceType = "GL_SUBLEDGER_MISMATCH";
                result.DivergenceDescription = $"GL ({glAmount}) != Sub-ledger ({subledgerAmount})";
                result.GlSubledgerVariance = glAmount - subledgerAmount;
            }

            result.Status = result.IsBalanced ? "BALANCED" : "DIVERGENT";

            return Task.FromResult(result); // Production: sync result wrapped
        }

        public Task<List<LedgerStateRecord>> GetDivergentLedgersAsync(int limit = 100, CancellationToken ct = default)
        {
            var divergent = _ledgerRecords.Values
                .Where(r => r.IsDivergent)
                .OrderByDescending(r => r.DivergenceDetectedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(divergent); // Production: sync result wrapped
        }

        public Task<List<LedgerStateRecord>> GetPendingPostingsAsync(int limit = 100, CancellationToken ct = default)
        {
            var pending = _ledgerRecords.Values
                .Where(r => r.CoreLedgerState == CoreLedgerState.PENDING || 
                           r.CoreLedgerState == CoreLedgerState.POSTED)
                .OrderBy(r => r.CreatedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(pending); // Production: sync result wrapped
        }

        public async Task<LedgerProgressionResult> ProgressLedgerStateAsync(string koreId, LedgerProgressionContext context, CancellationToken ct = default)
        {
            var result = new LedgerProgressionResult
            {
                KoreId = koreId,
                ProgressedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_ledgerRecords.TryGetValue(koreId, out var record))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Ledger state for KoreId {koreId} not found";
                    return result;
                }

                // TRUTH CONTROL: progressing CoreLedger to SETTLED is a
                // settlement-state claim — it requires a durable
                // internal-outcome decision backed by settlement evidence.
                // Absent, conflicting or ambiguous authority fails closed:
                // the progression is refused before any state mutates.
                if (context.TargetCoreLedgerState == CoreLedgerState.SETTLED)
                {
                    var settledVerdict = await RailSyncTruthGuards.AuthorizeSettledLedgerStateAsync(
                        koreId, context.Reference ?? string.Empty, ct);
                    if (!settledVerdict.Allowed)
                    {
                        _logger.LogWarning(
                            "LEDGER_SYNC: SETTLED progression denied for KoreId {KoreId} by settlement-truth guard: {Code} — {Detail}",
                            koreId, settledVerdict.Code, settledVerdict.Detail);
                        result.ErrorCode = "SETTLED_CLAIM_DENIED";
                        result.ErrorMessage = $"Settlement-truth guard denied SETTLED progression: {settledVerdict.Code} — {settledVerdict.Detail}";
                        return result;
                    }
                }

                var previousCoreState = record.CoreLedgerState;
                var previousKoreState = record.KoreLedgerState;

                if (context.TargetCoreLedgerState.HasValue)
                {
                    if (!IsValidCoreLedgerTransition(record.CoreLedgerState, context.TargetCoreLedgerState.Value))
                    {
                        result.ErrorCode = "INVALID_CORE_TRANSITION";
                        result.ErrorMessage = $"Invalid CoreLedger transition from {record.CoreLedgerState} to {context.TargetCoreLedgerState.Value}";
                        return result;
                    }

                    record.CoreLedgerState = context.TargetCoreLedgerState.Value;
                    record.CoreLedgerStateChangedAt = DateTime.UtcNow;

                    switch (context.TargetCoreLedgerState.Value)
                    {
                        case CoreLedgerState.POSTED:
                            record.PostedAt = DateTime.UtcNow;
                            record.PostingReference = context.Reference;
                            break;
                        case CoreLedgerState.SETTLED:
                            record.SettledAt = DateTime.UtcNow;
                            record.SettlementReference = context.Reference;
                            break;
                    }
                }

                if (context.TargetKoreLedgerState.HasValue)
                {
                    if (!IsValidKoreLedgerTransition(record.KoreLedgerState, context.TargetKoreLedgerState.Value))
                    {
                        result.ErrorCode = "INVALID_KORE_TRANSITION";
                        result.ErrorMessage = $"Invalid KoreLedger transition from {record.KoreLedgerState} to {context.TargetKoreLedgerState.Value}";
                        return result;
                    }

                    record.KoreLedgerState = context.TargetKoreLedgerState.Value;
                    record.KoreLedgerStateChangedAt = DateTime.UtcNow;

                    switch (context.TargetKoreLedgerState.Value)
                    {
                        case KoreLedgerState.SYNCED:
                            record.SyncedToKoreLedgerAt = DateTime.UtcNow;
                            break;
                        case KoreLedgerState.ANCHORED:
                            record.AnchoredAt = DateTime.UtcNow;
                            record.AnchorHash = context.AnchorHash;
                            break;
                        case KoreLedgerState.VERIFIED:
                            record.VerifiedAt = DateTime.UtcNow;
                            record.VerificationHash = context.VerificationHash;
                            break;
                    }
                }

                record.UpdatedAt = DateTime.UtcNow;

                result.Success = true;
                result.PreviousCoreLedgerState = previousCoreState;
                result.NewCoreLedgerState = record.CoreLedgerState;
                result.PreviousKoreLedgerState = previousKoreState;
                result.NewKoreLedgerState = record.KoreLedgerState;
                result.StateRecord = record;

                _logger.LogInformation(
                    "LEDGER_SYNC: Progressed KoreId {KoreId}. CoreLedger: {PrevCore} → {NewCore}, KoreLedger: {PrevKore} → {NewKore}",
                    koreId, previousCoreState, record.CoreLedgerState, previousKoreState, record.KoreLedgerState);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC: Failed to progress ledger state for KoreId {KoreId}", koreId);
                result.ErrorCode = "PROGRESSION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<LedgerBatchSyncResult> BatchSyncAsync(List<string> koreIds, LedgerSyncContext context, CancellationToken ct = default)
        {
            var result = new LedgerBatchSyncResult
            {
                StartedAt = DateTime.UtcNow,
                TotalCount = koreIds.Count,
                Results = new List<LedgerSyncResult>()
            };

            foreach (var koreId in koreIds)
            {
                if (ct.IsCancellationRequested) break;

                var syncResult = await SyncLedgerAsync(koreId, context, ct);
                result.Results.Add(syncResult);

                if (syncResult.Success)
                    result.SuccessCount++;
                else
                    result.FailureCount++;

                if (syncResult.Reconciliation != null && !syncResult.Reconciliation.IsBalanced)
                    result.DivergentCount++;
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;

            _logger.LogInformation(
                "LEDGER_SYNC: Batch sync completed. Total: {Total}, Success: {Success}, Failed: {Failed}, Divergent: {Divergent}",
                result.TotalCount, result.SuccessCount, result.FailureCount, result.DivergentCount);

            return result;
        }

        public Task<LedgerInventoryRoutingResult> RouteFundsToLedgerInventoryAsync(string koreId, LedgerInventoryRoutingContext context, CancellationToken ct = default)
        {
            var result = new LedgerInventoryRoutingResult
            {
                KoreId = koreId,
                RoutedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_ledgerRecords.TryGetValue(koreId, out var record))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Ledger state for KoreId {koreId} not found";
                    return Task.FromResult(result); // Production: sync result wrapped
                }

                var targetLayer = DetermineTargetLedgerLayer(context);

                record.LedgerInventoryLayer = targetLayer;
                record.LedgerInventoryRoutedAt = DateTime.UtcNow;
                record.LedgerInventoryRoutingReason = context.RoutingReason;
                record.UpdatedAt = DateTime.UtcNow;

                result.Success = true;
                result.TargetLayer = targetLayer;
                result.RoutingPath = BuildRoutingPath(context, targetLayer);

                _logger.LogInformation(
                    "LEDGER_SYNC: Routed KoreId {KoreId} to ledger inventory layer {Layer}. Reason: {Reason}",
                    koreId, targetLayer, context.RoutingReason);

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC: Failed to route funds for KoreId {KoreId}", koreId);
                result.ErrorCode = "ROUTING_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        public Task<HubNodeConnectionResult> ConnectToHubNodeAsync(string hubNodeId, HubNodeConnectionContext context, CancellationToken ct = default)
        {
            var result = new HubNodeConnectionResult
            {
                HubNodeId = hubNodeId,
                ConnectedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var connection = new HubNodeConnection
                {
                    HubNodeId = hubNodeId,
                    HubNodeType = context.HubNodeType,
                    Endpoint = context.Endpoint,
                    ConnectedAt = DateTime.UtcNow,
                    IsActive = true,
                    UetrApprovalEnabled = context.EnableUetrApproval,
                    CreditVisibilityEnabled = context.EnableCreditVisibility,
                    DebitVisibilityEnabled = context.EnableDebitVisibility
                };

                _hubNodeConnections[hubNodeId] = connection;

                result.Success = true;
                result.Connection = connection;

                _logger.LogInformation(
                    "LEDGER_SYNC: Connected to hub node {HubNodeId}. UETR Approval: {UetrApproval}, Credit Visibility: {CreditVis}, Debit Visibility: {DebitVis}",
                    hubNodeId, connection.UetrApprovalEnabled, connection.CreditVisibilityEnabled, connection.DebitVisibilityEnabled);

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC: Failed to connect to hub node {HubNodeId}", hubNodeId);
                result.ErrorCode = "CONNECTION_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        public Task<LedgerAnchorResult> AnchorToKoreLedgerAsync(string koreId, CancellationToken ct = default)
        {
            var result = new LedgerAnchorResult
            {
                KoreId = koreId,
                AnchoredAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_ledgerRecords.TryGetValue(koreId, out var record))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Ledger state for KoreId {koreId} not found";
                    return Task.FromResult(result); // Production: sync result wrapped
                }

                var anchorHash = ComputeAnchorHash(record);

                record.KoreLedgerState = KoreLedgerState.ANCHORED;
                record.KoreLedgerStateChangedAt = DateTime.UtcNow;
                record.AnchoredAt = DateTime.UtcNow;
                record.AnchorHash = anchorHash;
                record.UpdatedAt = DateTime.UtcNow;

                result.Success = true;
                result.AnchorHash = anchorHash;
                result.StateRecord = record;

                _logger.LogInformation(
                    "LEDGER_SYNC: Anchored KoreId {KoreId} to KoreLedger. Hash: {Hash}",
                    koreId, anchorHash);

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC: Failed to anchor KoreId {KoreId} to KoreLedger", koreId);
                result.ErrorCode = "ANCHOR_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        private bool IsValidCoreLedgerTransition(CoreLedgerState current, CoreLedgerState target)
        {
            return (current, target) switch
            {
                (CoreLedgerState.PENDING, CoreLedgerState.POSTED) => true,
                (CoreLedgerState.POSTED, CoreLedgerState.SETTLED) => true,
                _ => false
            };
        }

        private bool IsValidKoreLedgerTransition(KoreLedgerState current, KoreLedgerState target)
        {
            return (current, target) switch
            {
                (KoreLedgerState.PENDING, KoreLedgerState.SYNCED) => true,
                (KoreLedgerState.SYNCED, KoreLedgerState.ANCHORED) => true,
                (KoreLedgerState.ANCHORED, KoreLedgerState.VERIFIED) => true,
                _ => false
            };
        }

        private string DetermineTargetLedgerLayer(LedgerInventoryRoutingContext context)
        {
            if (context.IsSwiftGpiInternational)
                return "BENEFICIARY_POSTING_LAYER";
            if (context.IsPasaDomestic)
                return "PASA_NODE_DESK_POSTING_LAYER";
            if (context.IsSettlement)
                return "SETTLEMENT_LAYER";
            if (context.IsTreasury)
                return "TREASURY_LAYER";
            if (context.IsClientFunds)
                return "CLIENT_FUNDS_LAYER";
            if (context.IsIntercompany)
                return "INTERCOMPANY_LAYER";
            return "DEFAULT_LAYER";
        }

        private List<string> BuildRoutingPath(LedgerInventoryRoutingContext context, string targetLayer)
        {
            var path = new List<string> { "INGESTION" };

            if (context.RequiresCompliance)
                path.Add("COMPLIANCE_CHECK");
            if (context.RequiresAmlCheck)
                path.Add("AML_SCREENING");

            if (context.IsSwiftGpiInternational)
            {
                path.Add("SWIFT_GPI_VERIFICATION");
                path.Add("CORRESPONDENT_BANK_CLEARING");
                path.Add("BENEFICIARY_BANK_POSTING");
            }
            else if (context.IsPasaDomestic)
            {
                path.Add("PASA_RAIL_SUBMISSION");
                path.Add("NODE_DESK_CROSSING");
                path.Add("SETTLEMENT_CONFIRMATION");
                path.Add("BENEFICIARY_BANK_POSTING");
            }

            path.Add("CLASSIFICATION");
            path.Add(targetLayer);
            path.Add("POSTING");

            return path;
        }

        private string ComputeAnchorHash(LedgerStateRecord record)
        {
            var input = JsonSerializer.Serialize(new
            {
                record.KoreId,
                record.Uetr,
                record.Amount,
                record.Currency,
                record.CoreLedgerState,
                NostroAmount = record.NostroEntry?.Amount,
                GlAmount = record.GlEntry?.Amount,
                SubledgerAmount = record.SubledgerEntry?.Amount,
                Timestamp = DateTime.UtcNow
            });

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }
    }

    #region Models

    public enum CoreLedgerState
    {
        PENDING,
        POSTED,
        SETTLED
    }

    public enum KoreLedgerState
    {
        PENDING,
        SYNCED,
        ANCHORED,
        VERIFIED
    }

    public class LedgerStateRecord
    {
        public Guid Id { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public CoreLedgerState CoreLedgerState { get; set; }
        public DateTime? CoreLedgerStateChangedAt { get; set; }
        public KoreLedgerState KoreLedgerState { get; set; }
        public DateTime? KoreLedgerStateChangedAt { get; set; }
        public LedgerEntry? NostroEntry { get; set; }
        public bool NostroSynced { get; set; }
        public DateTime? NostroSyncedAt { get; set; }
        public LedgerEntry? GlEntry { get; set; }
        public bool GlSynced { get; set; }
        public DateTime? GlSyncedAt { get; set; }
        public LedgerEntry? SubledgerEntry { get; set; }
        public bool SubledgerSynced { get; set; }
        public DateTime? SubledgerSyncedAt { get; set; }
        public bool NostroGlBalanced { get; set; }
        public bool GlSubledgerBalanced { get; set; }
        public string? ReconciliationStatus { get; set; }
        public DateTime? LastReconciliationAt { get; set; }
        public bool IsDivergent { get; set; }
        public string? DivergenceType { get; set; }
        public string? DivergenceDescription { get; set; }
        public DateTime? DivergenceDetectedAt { get; set; }
        public DateTime? PostedAt { get; set; }
        public string? PostingReference { get; set; }
        public DateTime? SettledAt { get; set; }
        public string? SettlementReference { get; set; }
        public DateTime? SyncedToKoreLedgerAt { get; set; }
        public DateTime? AnchoredAt { get; set; }
        public string? AnchorHash { get; set; }
        public DateTime? VerifiedAt { get; set; }
        public string? VerificationHash { get; set; }
        public string? LedgerInventoryLayer { get; set; }
        public DateTime? LedgerInventoryRoutedAt { get; set; }
        public string? LedgerInventoryRoutingReason { get; set; }
        public DateTime? LastSyncedAt { get; set; }
        public int SyncCount { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string AccountRef { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string DebitCredit { get; set; } = "C";
        public DateTime ValueDate { get; set; }
        public DateTime PostingDate { get; set; }
        public string? Reference { get; set; }
        public string? Narrative { get; set; }
    }

    public class LedgerSyncContext
    {
        public string? KoreId { get; set; }
        public Guid? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public LedgerEntry? NostroEntry { get; set; }
        public LedgerEntry? GlEntry { get; set; }
        public LedgerEntry? SubledgerEntry { get; set; }
        public string? SyncedBy { get; set; }
    }

    public class LedgerSyncResult
    {
        public string? KoreId { get; set; }
        public DateTime SyncedAt { get; set; }
        public bool Success { get; set; }
        public LedgerStateRecord? StateRecord { get; set; }
        public ThreeWayReconciliationResult? Reconciliation { get; set; }
        /// <summary>
        /// TRUTH-ADOPT: independent settlement-evidence projection read from
        /// the payment-truth fact ledger for this KoreId. Exposes recorded
        /// TransportAck / RailSettlement / DestinationPosting /
        /// BeneficiaryCredit / EndToEndCompletion facts and partial outcomes.
        /// </summary>
        public PaymentOutcomeProjection? FactLedger { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ThreeWayReconciliationResult
    {
        public string? KoreId { get; set; }
        public DateTime ReconciledAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public bool IsBalanced { get; set; }
        public decimal NostroAmount { get; set; }
        public decimal GlAmount { get; set; }
        public decimal SubledgerAmount { get; set; }
        public bool NostroGlBalanced { get; set; }
        public bool GlSubledgerBalanced { get; set; }
        public decimal? NostroGlVariance { get; set; }
        public decimal? GlSubledgerVariance { get; set; }
        public string? DivergenceType { get; set; }
        public string? DivergenceDescription { get; set; }
    }

    public class LedgerProgressionContext
    {
        public CoreLedgerState? TargetCoreLedgerState { get; set; }
        public KoreLedgerState? TargetKoreLedgerState { get; set; }
        public string? Reference { get; set; }
        public string? AnchorHash { get; set; }
        public string? VerificationHash { get; set; }
        public string? ProgressedBy { get; set; }
    }

    public class LedgerProgressionResult
    {
        public string? KoreId { get; set; }
        public DateTime ProgressedAt { get; set; }
        public bool Success { get; set; }
        public CoreLedgerState PreviousCoreLedgerState { get; set; }
        public CoreLedgerState NewCoreLedgerState { get; set; }
        public KoreLedgerState PreviousKoreLedgerState { get; set; }
        public KoreLedgerState NewKoreLedgerState { get; set; }
        public LedgerStateRecord? StateRecord { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LedgerBatchSyncResult
    {
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalCount { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public int DivergentCount { get; set; }
        public List<LedgerSyncResult> Results { get; set; } = new();
    }

    public class LedgerInventoryRoutingContext
    {
        public bool IsSettlement { get; set; }
        public bool IsTreasury { get; set; }
        public bool IsClientFunds { get; set; }
        public bool IsIntercompany { get; set; }
        public bool IsSwiftGpiInternational { get; set; }
        public bool IsPasaDomestic { get; set; }
        public string? PasaRail { get; set; }
        public bool RequiresCompliance { get; set; }
        public bool RequiresAmlCheck { get; set; }
        public string? RoutingReason { get; set; }
        public string? BeneficiaryAccountNumber { get; set; }
        public string? BeneficiaryAccountName { get; set; }
        public string? BeneficiaryBic { get; set; }
        public string? Uetr { get; set; }
    }

    public class LedgerInventoryRoutingResult
    {
        public string? KoreId { get; set; }
        public DateTime RoutedAt { get; set; }
        public bool Success { get; set; }
        public string? TargetLayer { get; set; }
        public List<string>? RoutingPath { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class HubNodeConnectionContext
    {
        public string HubNodeType { get; set; } = "STANDARD";
        public string Endpoint { get; set; } = string.Empty;
        public bool EnableUetrApproval { get; set; } = true;
        public bool EnableCreditVisibility { get; set; } = true;
        public bool EnableDebitVisibility { get; set; } = true;
    }

    public class HubNodeConnection
    {
        public string HubNodeId { get; set; } = string.Empty;
        public string HubNodeType { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public DateTime ConnectedAt { get; set; }
        public bool IsActive { get; set; }
        public bool UetrApprovalEnabled { get; set; }
        public bool CreditVisibilityEnabled { get; set; }
        public bool DebitVisibilityEnabled { get; set; }
    }

    public class HubNodeConnectionResult
    {
        public string? HubNodeId { get; set; }
        public DateTime ConnectedAt { get; set; }
        public bool Success { get; set; }
        public HubNodeConnection? Connection { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LedgerAnchorResult
    {
        public string? KoreId { get; set; }
        public DateTime AnchoredAt { get; set; }
        public bool Success { get; set; }
        public string? AnchorHash { get; set; }
        public LedgerStateRecord? StateRecord { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}
