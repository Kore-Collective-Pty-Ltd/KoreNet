using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// Credit/Debit Ledger Service
    /// 
    /// This service provides a clear layout of the credit and debit system:
    /// 
    /// CREDIT/DEBIT FLOW:
    /// ==================
    /// 
    /// 1. INITIATION LAYER (L1)
    ///    - Payment initiated
    ///    - DEBIT: Source account (sender)
    ///    - CREDIT: Suspense/Transit account
    ///    - Status: PENDING
    /// 
    /// 2. CLEARING LAYER (L2)
    ///    - Payment cleared through SAMOS/RTGS
    ///    - DEBIT: Suspense/Transit account
    ///    - CREDIT: Clearing account
    ///    - Status: CLEARING
    /// 
    /// 3. SETTLEMENT LAYER (L3)
    ///    - Settlement confirmed
    ///    - DEBIT: Clearing account
    ///    - CREDIT: Nostro/Vostro account
    ///    - Status: SETTLED
    /// 
    /// 4. POSTING LAYER (L4)
    ///    - Posted to beneficiary bank
    ///    - DEBIT: Nostro/Vostro account
    ///    - CREDIT: Beneficiary account
    ///    - Status: POSTED
    /// 
    /// 5. VISIBILITY LAYER (L5)
    ///    - Visible to customer
    ///    - APO State: VISIBLE -> DEPENDABLE
    ///    - Status: VISIBLE
    /// 
    /// 6. SPENDABLE LAYER (L6)
    ///    - Funds available for use
    ///    - APO State: AVAILABLE -> SPENDABLE
    ///    - Status: SPENDABLE
    /// 
    /// APO STATE PROGRESSION:
    /// ======================
    /// VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
    /// 
    /// DOUBLE-ENTRY BOOKKEEPING:
    /// =========================
    /// Every transaction creates paired entries:
    /// - DEBIT entry (increases asset/expense, decreases liability/equity/revenue)
    /// - CREDIT entry (decreases asset/expense, increases liability/equity/revenue)
    /// 
    /// Total DEBITS must always equal Total CREDITS
    /// </summary>
    public interface ICreditDebitLedgerService
    {
        /// <summary>
        /// Create a double-entry ledger transaction with clear credit/debit layout
        /// </summary>
        Task<LedgerTransactionResult> CreateLedgerTransactionAsync(
            LedgerTransactionRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get the current credit/debit status for a transaction
        /// </summary>
        Task<CreditDebitStatus> GetCreditDebitStatusAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Progress the transaction through ledger layers
        /// </summary>
        Task<LayerProgressionResult> ProgressToNextLayerAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Get the full credit/debit ledger trace for a transaction
        /// </summary>
        Task<CreditDebitLedgerTrace> GetLedgerTraceAsync(
            string koreId,
            CancellationToken ct = default);
    }

    public class CreditDebitLedgerService : ICreditDebitLedgerService
    {
        private readonly ILogger<CreditDebitLedgerService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IKoreIdService _koreIdService;
        private readonly IConfiguration _configuration;

        // In-memory storage for demonstration - in production this would be database-backed
        private static readonly Dictionary<string, LedgerTransaction> _transactions = new();
        private static readonly object _lock = new();

        public CreditDebitLedgerService(
            ILogger<CreditDebitLedgerService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IKoreIdService koreIdService,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _koreIdService = koreIdService;
            _configuration = configuration;

            SettlementTruthProductionGuard.EnsurePersistentStoreConfigured(
                _configuration,
                nameof(CreditDebitLedgerService));
        }

        public async Task<LedgerTransactionResult> CreateLedgerTransactionAsync(
            LedgerTransactionRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Creating ledger transaction: KoreId {KoreId}, Amount {Amount} {Currency}",
                request.KoreId, request.Amount, request.Currency);

            var transaction = new LedgerTransaction
            {
                TransactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction),
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceAccount = request.SourceAccount,
                SourceBank = request.SourceBank,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryBank = request.BeneficiaryBank,
                BeneficiaryName = request.BeneficiaryName,
                CreatedAt = DateTime.UtcNow,
                CurrentLayer = LedgerLayerType.L1_INITIATION,
                ApoState = ApoStateType.PENDING
            };

            // Create L1 INITIATION layer entries (double-entry)
            var l1Entries = CreateLayerEntries(
                transaction,
                LedgerLayerType.L1_INITIATION,
                request.SourceAccount,      // DEBIT: Source account
                "SUSPENSE-TRANSIT"          // CREDIT: Suspense/Transit account
            );
            transaction.LedgerEntries.AddRange(l1Entries);

            lock (_lock)
            {
                _transactions[request.KoreId] = transaction;
            }

            // Publish to message bus
            await _messageBus.PublishAsync("ledger-transaction-created", new
            {
                EventType = "LEDGER_TRANSACTION_CREATED",
                transaction.TransactionId,
                transaction.KoreId,
                transaction.Uetr,
                transaction.Amount,
                transaction.Currency,
                transaction.CurrentLayer,
                transaction.ApoState,
                DebitAccount = request.SourceAccount,
                CreditAccount = "SUSPENSE-TRANSIT",
                Timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("LedgerTransactionCreated", new
            {
                transaction.TransactionId,
                transaction.KoreId,
                transaction.Uetr,
                transaction.Amount,
                transaction.Currency,
                EntriesCreated = l1Entries.Count
            });

            _logger.LogInformation(
                "Ledger transaction created: {TransactionId}, Layer: {Layer}, APO: {Apo}",
                transaction.TransactionId, transaction.CurrentLayer, transaction.ApoState);

            return new LedgerTransactionResult
            {
                Success = true,
                TransactionId = transaction.TransactionId,
                KoreId = transaction.KoreId,
                CurrentLayer = transaction.CurrentLayer,
                ApoState = transaction.ApoState,
                Entries = l1Entries
            };
        }

        public async Task<CreditDebitStatus> GetCreditDebitStatusAsync(
            string koreId,
            CancellationToken ct = default)
        {

            lock (_lock)
            {
                if (!_transactions.TryGetValue(koreId, out var transaction))
                {
                    return new CreditDebitStatus
                    {
                        KoreId = koreId,
                        Found = false
                    };
                }

                var totalDebits = transaction.LedgerEntries
                    .Where(e => e.EntryType == EntryTypeEnum.DEBIT)
                    .Sum(e => e.Amount);

                var totalCredits = transaction.LedgerEntries
                    .Where(e => e.EntryType == EntryTypeEnum.CREDIT)
                    .Sum(e => e.Amount);

                return new CreditDebitStatus
                {
                    KoreId = koreId,
                    Found = true,
                    TransactionId = transaction.TransactionId,
                    Uetr = transaction.Uetr,
                    Amount = transaction.Amount,
                    Currency = transaction.Currency,
                    CurrentLayer = transaction.CurrentLayer,
                    ApoState = transaction.ApoState,
                    TotalDebits = totalDebits,
                    TotalCredits = totalCredits,
                    IsBalanced = totalDebits == totalCredits,
                    EntryCount = transaction.LedgerEntries.Count,
                    LayerSummary = GetLayerSummary(transaction)
                };
            }
        }

        public async Task<LayerProgressionResult> ProgressToNextLayerAsync(
            string koreId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Progressing transaction {KoreId} to next layer", koreId);

            LedgerTransaction transaction;
            lock (_lock)
            {
                if (!_transactions.TryGetValue(koreId, out transaction!))
                {
                    return new LayerProgressionResult
                    {
                        Success = false,
                        ErrorMessage = $"Transaction {koreId} not found"
                    };
                }
            }

            var previousLayer = transaction.CurrentLayer;
            var previousApo = transaction.ApoState;
            List<LedgerEntry> newEntries;

            switch (transaction.CurrentLayer)
            {
                case LedgerLayerType.L1_INITIATION:
                    // Progress to L2 CLEARING
                    newEntries = CreateLayerEntries(
                        transaction,
                        LedgerLayerType.L2_CLEARING,
                        "SUSPENSE-TRANSIT",     // DEBIT: Suspense/Transit
                        "CLEARING-SAMOS"        // CREDIT: Clearing account
                    );
                    transaction.CurrentLayer = LedgerLayerType.L2_CLEARING;
                    transaction.ApoState = ApoStateType.PENDING;
                    break;

                case LedgerLayerType.L2_CLEARING:
                    // Progress to L3 SETTLEMENT
                    newEntries = CreateLayerEntries(
                        transaction,
                        LedgerLayerType.L3_SETTLEMENT,
                        "CLEARING-SAMOS",       // DEBIT: Clearing account
                        "NOSTRO-VOSTRO"         // CREDIT: Nostro/Vostro
                    );
                    transaction.CurrentLayer = LedgerLayerType.L3_SETTLEMENT;
                    transaction.ApoState = ApoStateType.VISIBLE;
                    break;

                case LedgerLayerType.L3_SETTLEMENT:
                    // Progress to L4 POSTING
                    newEntries = CreateLayerEntries(
                        transaction,
                        LedgerLayerType.L4_POSTING,
                        "NOSTRO-VOSTRO",        // DEBIT: Nostro/Vostro
                        transaction.BeneficiaryAccount  // CREDIT: Beneficiary account
                    );
                    transaction.CurrentLayer = LedgerLayerType.L4_POSTING;
                    transaction.ApoState = ApoStateType.DEPENDABLE;
                    break;

                case LedgerLayerType.L4_POSTING:
                    // Progress to L5 VISIBILITY
                    newEntries = CreateLayerEntries(
                        transaction,
                        LedgerLayerType.L5_VISIBILITY,
                        transaction.BeneficiaryAccount,  // DEBIT: Beneficiary (visibility entry)
                        $"{transaction.BeneficiaryAccount}-VISIBLE"  // CREDIT: Visible balance
                    );
                    transaction.CurrentLayer = LedgerLayerType.L5_VISIBILITY;
                    transaction.ApoState = ApoStateType.AVAILABLE;
                    break;

                case LedgerLayerType.L5_VISIBILITY:
                    // Progress to L6 SPENDABLE
                    newEntries = CreateLayerEntries(
                        transaction,
                        LedgerLayerType.L6_SPENDABLE,
                        $"{transaction.BeneficiaryAccount}-VISIBLE",  // DEBIT: Visible balance
                        $"{transaction.BeneficiaryAccount}-SPENDABLE" // CREDIT: Spendable balance
                    );
                    transaction.CurrentLayer = LedgerLayerType.L6_SPENDABLE;
                    transaction.ApoState = ApoStateType.SPENDABLE;
                    break;

                case LedgerLayerType.L6_SPENDABLE:
                    return new LayerProgressionResult
                    {
                        Success = false,
                        ErrorMessage = "Transaction already at final layer (L6 SPENDABLE)"
                    };

                default:
                    return new LayerProgressionResult
                    {
                        Success = false,
                        ErrorMessage = $"Unknown layer: {transaction.CurrentLayer}"
                    };
            }

            transaction.LedgerEntries.AddRange(newEntries);
            transaction.UpdatedAt = DateTime.UtcNow;

            // Publish progression event
            await _messageBus.PublishAsync("ledger-layer-progressed", new
            {
                EventType = "LEDGER_LAYER_PROGRESSED",
                transaction.TransactionId,
                transaction.KoreId,
                transaction.Uetr,
                PreviousLayer = previousLayer.ToString(),
                NewLayer = transaction.CurrentLayer.ToString(),
                PreviousApoState = previousApo.ToString(),
                NewApoState = transaction.ApoState.ToString(),
                NewEntries = newEntries.Select(e => new { e.EntryId, e.EntryType, e.DebitAccount, e.CreditAccount, e.Amount }),
                Timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("LedgerLayerProgressed", new
            {
                transaction.TransactionId,
                transaction.KoreId,
                PreviousLayer = previousLayer.ToString(),
                NewLayer = transaction.CurrentLayer.ToString(),
                PreviousApoState = previousApo.ToString(),
                NewApoState = transaction.ApoState.ToString()
            });

            _logger.LogInformation(
                "Transaction {KoreId} progressed: {PrevLayer} -> {NewLayer}, APO: {PrevApo} -> {NewApo}",
                koreId, previousLayer, transaction.CurrentLayer, previousApo, transaction.ApoState);

            return new LayerProgressionResult
            {
                Success = true,
                KoreId = koreId,
                PreviousLayer = previousLayer,
                NewLayer = transaction.CurrentLayer,
                PreviousApoState = previousApo,
                NewApoState = transaction.ApoState,
                NewEntries = newEntries
            };
        }

        public async Task<CreditDebitLedgerTrace> GetLedgerTraceAsync(
            string koreId,
            CancellationToken ct = default)
        {

            lock (_lock)
            {
                if (!_transactions.TryGetValue(koreId, out var transaction))
                {
                    return new CreditDebitLedgerTrace
                    {
                        KoreId = koreId,
                        Found = false
                    };
                }

                var trace = new CreditDebitLedgerTrace
                {
                    KoreId = koreId,
                    Found = true,
                    TransactionId = transaction.TransactionId,
                    Uetr = transaction.Uetr,
                    Amount = transaction.Amount,
                    Currency = transaction.Currency,
                    SourceAccount = transaction.SourceAccount,
                    SourceBank = transaction.SourceBank,
                    BeneficiaryAccount = transaction.BeneficiaryAccount,
                    BeneficiaryBank = transaction.BeneficiaryBank,
                    BeneficiaryName = transaction.BeneficiaryName,
                    CurrentLayer = transaction.CurrentLayer,
                    ApoState = transaction.ApoState,
                    CreatedAt = transaction.CreatedAt,
                    UpdatedAt = transaction.UpdatedAt,
                    Entries = transaction.LedgerEntries,
                    LayerBreakdown = new Dictionary<string, LayerBreakdown>()
                };

                // Group entries by layer
                foreach (var layer in Enum.GetValues<LedgerLayerType>())
                {
                    var layerEntries = transaction.LedgerEntries
                        .Where(e => e.Layer == layer)
                        .ToList();

                    if (layerEntries.Any())
                    {
                        trace.LayerBreakdown[layer.ToString()] = new LayerBreakdown
                        {
                            Layer = layer,
                            LayerName = GetLayerName(layer),
                            Entries = layerEntries,
                            TotalDebits = layerEntries.Where(e => e.EntryType == EntryTypeEnum.DEBIT).Sum(e => e.Amount),
                            TotalCredits = layerEntries.Where(e => e.EntryType == EntryTypeEnum.CREDIT).Sum(e => e.Amount),
                            IsBalanced = layerEntries.Where(e => e.EntryType == EntryTypeEnum.DEBIT).Sum(e => e.Amount) ==
                                        layerEntries.Where(e => e.EntryType == EntryTypeEnum.CREDIT).Sum(e => e.Amount)
                        };
                    }
                }

                // Calculate totals
                trace.TotalDebits = transaction.LedgerEntries
                    .Where(e => e.EntryType == EntryTypeEnum.DEBIT)
                    .Sum(e => e.Amount);
                trace.TotalCredits = transaction.LedgerEntries
                    .Where(e => e.EntryType == EntryTypeEnum.CREDIT)
                    .Sum(e => e.Amount);
                trace.IsBalanced = trace.TotalDebits == trace.TotalCredits;

                return trace;
            }
        }

        private List<LedgerEntry> CreateLayerEntries(
            LedgerTransaction transaction,
            LedgerLayerType layer,
            string debitAccount,
            string creditAccount)
        {
            var timestamp = DateTime.UtcNow;
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            // Create DEBIT entry
            var debitEntry = new LedgerEntry
            {
                EntryId = _koreIdService.GenerateSpecialKoreId("DBT", layer.ToString()[^4..]),
                TransactionId = transaction.TransactionId,
                KoreId = transaction.KoreId,
                Uetr = transaction.Uetr,
                Layer = layer,
                EntryType = EntryTypeEnum.DEBIT,
                DebitAccount = debitAccount,
                CreditAccount = string.Empty,
                Amount = transaction.Amount,
                Currency = transaction.Currency,
                Narrative = $"DEBIT: {GetLayerName(layer)} - {debitAccount}",
                CreatedAt = timestamp
            };
            debitEntry.LickSignature = _lickSigner.Sign(
                JsonSerializer.Serialize(new { debitEntry.EntryId, debitEntry.Amount, debitEntry.DebitAccount }), ts);

            // Create CREDIT entry
            var creditEntry = new LedgerEntry
            {
                EntryId = _koreIdService.GenerateSpecialKoreId("CRD", layer.ToString()[^4..]),
                TransactionId = transaction.TransactionId,
                KoreId = transaction.KoreId,
                Uetr = transaction.Uetr,
                Layer = layer,
                EntryType = EntryTypeEnum.CREDIT,
                DebitAccount = string.Empty,
                CreditAccount = creditAccount,
                Amount = transaction.Amount,
                Currency = transaction.Currency,
                Narrative = $"CREDIT: {GetLayerName(layer)} - {creditAccount}",
                CreatedAt = timestamp
            };
            creditEntry.LickSignature = _lickSigner.Sign(
                JsonSerializer.Serialize(new { creditEntry.EntryId, creditEntry.Amount, creditEntry.CreditAccount }), ts);

            return new List<LedgerEntry> { debitEntry, creditEntry };
        }

        private string GetLayerName(LedgerLayerType layer) => layer switch
        {
            LedgerLayerType.L1_INITIATION => "Initiation Layer (Payment Initiated)",
            LedgerLayerType.L2_CLEARING => "Clearing Layer (SAMOS/RTGS)",
            LedgerLayerType.L3_SETTLEMENT => "Settlement Layer (Confirmed)",
            LedgerLayerType.L4_POSTING => "Posting Layer (Beneficiary Bank)",
            LedgerLayerType.L5_VISIBILITY => "Visibility Layer (Customer Visible)",
            LedgerLayerType.L6_SPENDABLE => "Spendable Layer (Funds Available)",
            _ => layer.ToString()
        };

        private Dictionary<string, string> GetLayerSummary(LedgerTransaction transaction)
        {
            var summary = new Dictionary<string, string>();
            
            foreach (var layer in Enum.GetValues<LedgerLayerType>())
            {
                var layerEntries = transaction.LedgerEntries.Where(e => e.Layer == layer).ToList();
                if (layerEntries.Any())
                {
                    var debits = layerEntries.Where(e => e.EntryType == EntryTypeEnum.DEBIT).Sum(e => e.Amount);
                    var credits = layerEntries.Where(e => e.EntryType == EntryTypeEnum.CREDIT).Sum(e => e.Amount);
                    summary[layer.ToString()] = $"DEBIT: {debits:N2} | CREDIT: {credits:N2} | Balanced: {debits == credits}";
                }
                else
                {
                    summary[layer.ToString()] = "NOT YET PROCESSED";
                }
            }

            return summary;
        }
    }

    #region Enums

    /// <summary>
    /// Ledger layer types - clear progression through the payment lifecycle
    /// </summary>
    public enum LedgerLayerType
    {
        /// <summary>L1: Payment initiated - DEBIT source, CREDIT suspense</summary>
        L1_INITIATION = 1,

        /// <summary>L2: Payment cleared through SAMOS/RTGS - DEBIT suspense, CREDIT clearing</summary>
        L2_CLEARING = 2,

        /// <summary>L3: Settlement confirmed - DEBIT clearing, CREDIT nostro/vostro</summary>
        L3_SETTLEMENT = 3,

        /// <summary>L4: Posted to beneficiary bank - DEBIT nostro/vostro, CREDIT beneficiary</summary>
        L4_POSTING = 4,

        /// <summary>L5: Visible to customer - APO state: AVAILABLE</summary>
        L5_VISIBILITY = 5,

        /// <summary>L6: Funds spendable - APO state: SPENDABLE</summary>
        L6_SPENDABLE = 6
    }

    /// <summary>
    /// APO State - Available, Pending, Outstanding visibility states
    /// </summary>
    public enum ApoStateType
    {
        /// <summary>Transaction pending - not yet visible</summary>
        PENDING = 0,

        /// <summary>Transaction visible but not yet dependable</summary>
        VISIBLE = 1,

        /// <summary>Transaction dependable - can be relied upon</summary>
        DEPENDABLE = 2,

        /// <summary>Transaction available - funds accessible</summary>
        AVAILABLE = 3,

        /// <summary>Transaction spendable - funds can be used</summary>
        SPENDABLE = 4
    }

    /// <summary>
    /// Entry type - DEBIT or CREDIT
    /// </summary>
    public enum EntryTypeEnum
    {
        /// <summary>Debit entry - increases assets/expenses, decreases liabilities/equity/revenue</summary>
        DEBIT = 1,

        /// <summary>Credit entry - decreases assets/expenses, increases liabilities/equity/revenue</summary>
        CREDIT = 2
    }

    #endregion

    #region Models

    public class LedgerTransactionRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
    }

    public class LedgerTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public LedgerLayerType CurrentLayer { get; set; }
        public ApoStateType ApoState { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public List<LedgerEntry> LedgerEntries { get; set; } = new();
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public LedgerLayerType Layer { get; set; }
        public EntryTypeEnum EntryType { get; set; }
        public string DebitAccount { get; set; } = string.Empty;
        public string CreditAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Narrative { get; set; } = string.Empty;
        public string? LickSignature { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class LedgerTransactionResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public LedgerLayerType CurrentLayer { get; set; }
        public ApoStateType ApoState { get; set; }
        public List<LedgerEntry> Entries { get; set; } = new();
    }

    public class CreditDebitStatus
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Found { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public LedgerLayerType CurrentLayer { get; set; }
        public ApoStateType ApoState { get; set; }
        public decimal TotalDebits { get; set; }
        public decimal TotalCredits { get; set; }
        public bool IsBalanced { get; set; }
        public int EntryCount { get; set; }
        public Dictionary<string, string> LayerSummary { get; set; } = new();
    }

    public class LayerProgressionResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public LedgerLayerType PreviousLayer { get; set; }
        public LedgerLayerType NewLayer { get; set; }
        public ApoStateType PreviousApoState { get; set; }
        public ApoStateType NewApoState { get; set; }
        public List<LedgerEntry> NewEntries { get; set; } = new();
    }

    public class CreditDebitLedgerTrace
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Found { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public LedgerLayerType CurrentLayer { get; set; }
        public ApoStateType ApoState { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public List<LedgerEntry> Entries { get; set; } = new();
        public Dictionary<string, LayerBreakdown> LayerBreakdown { get; set; } = new();
        public decimal TotalDebits { get; set; }
        public decimal TotalCredits { get; set; }
        public bool IsBalanced { get; set; }
    }

    public class LayerBreakdown
    {
        public LedgerLayerType Layer { get; set; }
        public string LayerName { get; set; } = string.Empty;
        public List<LedgerEntry> Entries { get; set; } = new();
        public decimal TotalDebits { get; set; }
        public decimal TotalCredits { get; set; }
        public bool IsBalanced { get; set; }
    }

    #endregion
}
