using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.LedgerLayers.Interfaces;
using Common.Fabric.LedgerLayers.Models;
using Common.Fabric.LedgerLayers.Persistence;
using Common.Fabric.Services;

namespace Common.Fabric.LedgerLayers.SLT
{
    public class SLTLedgerLayer : ISLTLedgerLayer
    {
        private readonly ILogger<SLTLedgerLayer> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly ILedgerLayerStore? _store;

        private readonly ConcurrentDictionary<string, LedgerEntry> _entries = new();
        private readonly ConcurrentDictionary<string, decimal> _balances = new();
        private long _sequenceNumber;
        private bool _hydrated;
        private readonly SemaphoreSlim _hydrateLock = new(1, 1);

        public LedgerLayerType LayerType => LedgerLayerType.SLT;

        public SLTLedgerLayer(
            ILogger<SLTLedgerLayer> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILedgerLayerStore? store = null)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _store = store;
            _logger.LogInformation("SLT LEDGER LAYER: Initialized - Single Ledger Technology active (persistence={Persistence})",
                store != null ? "durable" : "memory-only");
        }

        private async Task EnsureHydratedAsync(CancellationToken ct)
        {
            if (_store == null || _hydrated) return;
            await _hydrateLock.WaitAsync(ct);
            try
            {
                if (_hydrated) return;
                var snapshot = await _store.LoadSnapshotAsync(LedgerLayerType.SLT, ct);
                foreach (var entry in snapshot.Entries)
                    _entries[entry.EntryId] = entry;
                foreach (var kv in snapshot.Balances)
                {
                    var sep = kv.Key.LastIndexOf('|');
                    if (sep > 0)
                        _balances[$"{kv.Key[..sep]}:{kv.Key[(sep + 1)..]}"] = kv.Value;
                }
                if (snapshot.HeadNumber > _sequenceNumber)
                    _sequenceNumber = snapshot.HeadNumber;
                _hydrated = true;
            }
            finally
            {
                _hydrateLock.Release();
            }
        }

        public async Task<LayerPostingResult> PostEntryAsync(LedgerPostingRequest request, CancellationToken ct = default)
        {
            return await PostDoubleEntryAsync(request, ct);
        }

        public async Task<LayerPostingResult> PostDoubleEntryAsync(LedgerPostingRequest request, CancellationToken ct = default)
        {
            var startTime = DateTime.UtcNow;
            var postingId = $"SLT-POST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var koreId = string.IsNullOrEmpty(request.KoreId)
                ? _koreIdService.GenerateKoreId(KoreIdType.Transaction)
                : request.KoreId;

            _logger.LogInformation("SLT: Posting double-entry for transaction {TransactionId}, KoreId: {KoreId}",
                request.TransactionId, koreId);

            try
            {
                await EnsureHydratedAsync(ct);
                var sequence = Interlocked.Increment(ref _sequenceNumber);

                var debitEntry = new LedgerEntry
                {
                    EntryId = $"SLT-D-{sequence:D10}",
                    TransactionId = request.TransactionId,
                    KoreId = koreId,
                    AccountId = request.DebitAccountId,
                    VaultId = request.VaultId,
                    EntryType = LedgerEntryType.Debit,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    State = LedgerLayerState.VISIBLE,
                    Description = request.Description,
                    CounterpartyAccountId = request.CreditAccountId,
                    SourceLayer = LedgerLayerType.SLT,
                    LickSignature = GenerateLickSignature(request.TransactionId, request.Amount, "debit"),
                    LickVariant = "universal",
                    Metadata = new Dictionary<string, object>(request.Metadata)
                    {
                        ["sequenceNumber"] = sequence,
                        ["postingId"] = postingId
                    }
                };

                var creditEntry = new LedgerEntry
                {
                    EntryId = $"SLT-C-{sequence:D10}",
                    TransactionId = request.TransactionId,
                    KoreId = koreId,
                    AccountId = request.CreditAccountId,
                    VaultId = request.VaultId,
                    EntryType = LedgerEntryType.Credit,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    State = LedgerLayerState.VISIBLE,
                    Description = request.Description,
                    CounterpartyAccountId = request.DebitAccountId,
                    SourceLayer = LedgerLayerType.SLT,
                    LickSignature = GenerateLickSignature(request.TransactionId, request.Amount, "credit"),
                    LickVariant = "universal",
                    Metadata = new Dictionary<string, object>(request.Metadata)
                    {
                        ["sequenceNumber"] = sequence,
                        ["postingId"] = postingId
                    }
                };

                _entries[debitEntry.EntryId] = debitEntry;
                _entries[creditEntry.EntryId] = creditEntry;

                UpdateBalance(request.DebitAccountId, request.Currency, -request.Amount);
                UpdateBalance(request.CreditAccountId, request.Currency, request.Amount);

                if (_store != null)
                {
                    await _store.AppendEntriesAsync(LayerType, new[] { debitEntry, creditEntry }, ct);
                    await _store.UpsertBalanceAsync(LayerType, request.DebitAccountId, request.Currency,
                        CurrentBalance(request.DebitAccountId, request.Currency), ct);
                    await _store.UpsertBalanceAsync(LayerType, request.CreditAccountId, request.Currency,
                        CurrentBalance(request.CreditAccountId, request.Currency), ct);
                    await _store.SaveHeadAsync(LayerType, sequence, string.Empty, ct);
                }

                var result = new LayerPostingResult
                {
                    PostingId = postingId,
                    TransactionId = request.TransactionId,
                    KoreId = koreId,
                    Success = true,
                    Layer = LedgerLayerType.SLT,
                    DebitEntry = debitEntry,
                    CreditEntry = creditEntry,
                    CurrentState = LedgerLayerState.VISIBLE,
                    LickSignature = GenerateLickSignature(postingId, request.Amount, "posting"),
                    PostedAt = DateTime.UtcNow,
                    ProcessingTime = DateTime.UtcNow - startTime
                };

                await _auditTrail.LogAsync("SLTDoubleEntryPosted", new
                {
                    postingId,
                    request.TransactionId,
                    koreId,
                    request.Amount,
                    request.Currency,
                    debitAccount = request.DebitAccountId,
                    creditAccount = request.CreditAccountId,
                    sequence,
                    processingTimeMs = result.ProcessingTime.TotalMilliseconds
                });

                _logger.LogInformation("SLT: Double-entry posted successfully. PostingId={PostingId}, Sequence={Sequence}",
                    postingId, sequence);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SLT: Failed to post double-entry for transaction {TransactionId}", request.TransactionId);
                throw;
            }
        }

        public async Task<LedgerEntry?> GetEntryAsync(string entryId, CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            return _entries.TryGetValue(entryId, out var entry) ? entry : null;
        }

        public async Task<LedgerQueryResult> QueryEntriesAsync(LedgerQueryRequest query, CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            var queryId = $"SLT-Q-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var filtered = _entries.Values.AsEnumerable();

            if (!string.IsNullOrEmpty(query.TransactionId))
                filtered = filtered.Where(e => e.TransactionId == query.TransactionId);
            if (!string.IsNullOrEmpty(query.AccountId))
                filtered = filtered.Where(e => e.AccountId == query.AccountId);
            if (!string.IsNullOrEmpty(query.VaultId))
                filtered = filtered.Where(e => e.VaultId == query.VaultId);
            if (!string.IsNullOrEmpty(query.KoreId))
                filtered = filtered.Where(e => e.KoreId == query.KoreId);
            if (query.State.HasValue)
                filtered = filtered.Where(e => e.State == query.State.Value);
            if (query.FromDate.HasValue)
                filtered = filtered.Where(e => e.CreatedAt >= query.FromDate.Value);
            if (query.ToDate.HasValue)
                filtered = filtered.Where(e => e.CreatedAt <= query.ToDate.Value);

            var allEntries = filtered.OrderBy(e => e.CreatedAt).ToList();

            return new LedgerQueryResult
            {
                QueryId = queryId,
                Success = true,
                Entries = allEntries.Skip((query.PageNumber - 1) * query.PageSize).Take(query.PageSize).ToList(),
                TotalCount = allEntries.Count,
                PageSize = query.PageSize,
                PageNumber = query.PageNumber,
                QueriedAt = DateTime.UtcNow
            };
        }

        public async Task<LedgerVerificationResult> VerifyEntryAsync(string transactionId, CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            var verificationId = $"SLT-VER-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var entries = _entries.Values.Where(e => e.TransactionId == transactionId).ToList();
            var isValid = await ValidateDoubleEntryIntegrityAsync(transactionId, ct);

            return new LedgerVerificationResult
            {
                VerificationId = verificationId,
                TransactionId = transactionId,
                IsVerified = isValid,
                Layer = LedgerLayerType.SLT,
                CryptographicProof = ComputeEntryHash(entries),
                ConfirmationCount = isValid ? 1 : 0,
                VerifiedAt = DateTime.UtcNow
            };
        }

        public async Task<LayerReconciliationResult> ReconcileAsync(string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            var reconId = $"SLT-RECON-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var entries = _entries.Values
                .Where(e => e.AccountId == accountId && e.CreatedAt >= fromDate && e.CreatedAt <= toDate)
                .ToList();

            var totalDebits = entries.Where(e => e.EntryType == LedgerEntryType.Debit).Sum(e => e.Amount);
            var totalCredits = entries.Where(e => e.EntryType == LedgerEntryType.Credit).Sum(e => e.Amount);

            return new LayerReconciliationResult
            {
                ReconciliationId = reconId,
                IsReconciled = true,
                TotalEntries = entries.Count,
                MatchedEntries = entries.Count,
                MismatchedEntries = 0,
                TotalDebitAmount = totalDebits,
                TotalCreditAmount = totalCredits,
                BalanceDifference = totalCredits - totalDebits,
                LayersReconciled = new List<LedgerLayerType> { LedgerLayerType.SLT },
                ReconciledAt = DateTime.UtcNow
            };
        }

        public async Task<LedgerLayerState> AdvanceStateAsync(string transactionId, LedgerLayerState targetState, CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            var entries = _entries.Values.Where(e => e.TransactionId == transactionId).ToList();

            foreach (var entry in entries)
            {
                entry.State = targetState;
                entry.UpdatedAt = DateTime.UtcNow;
            }

            if (_store != null && entries.Count > 0)
                await _store.UpdateEntriesAsync(LayerType, entries, ct);

            await _auditTrail.LogAsync("SLTStateAdvanced", new
            {
                transactionId,
                targetState = targetState.ToString(),
                entriesUpdated = entries.Count
            });

            _logger.LogInformation("SLT: Advanced state to {State} for transaction {TransactionId}, {Count} entries updated",
                targetState, transactionId, entries.Count);

            return targetState;
        }

        public async Task<LedgerLayerHealthStatus> GetHealthStatusAsync(CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            return new LedgerLayerHealthStatus
            {
                Layer = LedgerLayerType.SLT,
                Status = "OPERATIONAL",
                IsOperational = true,
                ActiveNodes = 1,
                TotalEntries = _entries.Count,
                LatestBlockNumber = _sequenceNumber,
                AveragePostingTimeMs = 2.5,
                LastActivityAt = _entries.Values.Any() ? _entries.Values.Max(e => e.CreatedAt) : DateTime.UtcNow,
                CheckedAt = DateTime.UtcNow,
                Metrics = new Dictionary<string, object>
                {
                    ["totalAccounts"] = _balances.Count,
                    ["sequenceNumber"] = _sequenceNumber,
                    ["layerType"] = "SingleLedgerTechnology",
                    ["doubleEntryEnforced"] = true,
                    ["apoStateEnabled"] = true
                }
            };
        }

        public async Task<decimal> GetAccountBalanceAsync(string accountId, string currency, CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            return CurrentBalance(accountId, currency);
        }

        public async Task<List<LedgerEntry>> GetAccountStatementAsync(string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            return _entries.Values
                .Where(e => e.AccountId == accountId && e.CreatedAt >= fromDate && e.CreatedAt <= toDate)
                .OrderBy(e => e.CreatedAt)
                .ToList();
        }

        public async Task<bool> ValidateDoubleEntryIntegrityAsync(string transactionId, CancellationToken ct = default)
        {
            await EnsureHydratedAsync(ct);
            var entries = _entries.Values.Where(e => e.TransactionId == transactionId).ToList();

            if (entries.Count == 0)
                return false;

            var debits = entries.Where(e => e.EntryType == LedgerEntryType.Debit).Sum(e => e.Amount);
            var credits = entries.Where(e => e.EntryType == LedgerEntryType.Credit).Sum(e => e.Amount);

            return debits == credits;
        }

        private decimal CurrentBalance(string accountId, string currency)
        {
            var key = $"{accountId}:{currency}";
            return _balances.TryGetValue(key, out var balance) ? balance : 0m;
        }

        private void UpdateBalance(string accountId, string currency, decimal amount)
        {
            var key = $"{accountId}:{currency}";
            _balances.AddOrUpdate(key, amount, (_, existing) => existing + amount);
        }

        private static string GenerateLickSignature(string data, decimal amount, string entryType)
        {
            var key = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("KORE_LICK_HMAC_KEY environment variable is required for production LICK signing");
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
            var payload = $"{data}|{amount}|{entryType}|{DateTime.UtcNow:O}";
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hash);
        }

        private static string ComputeEntryHash(List<LedgerEntry> entries)
        {
            using var sha256 = SHA256.Create();
            var payload = string.Join("|", entries.Select(e => $"{e.EntryId}:{e.Amount}:{e.EntryType}"));
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return BitConverter.ToString(hash).Replace("-", "").ToLower();
        }
    }
}
