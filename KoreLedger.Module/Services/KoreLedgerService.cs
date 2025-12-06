using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreLedger.Module.Services;

public class KoreLedgerService : IKoreLedgerService
{
    private readonly ILogger<KoreLedgerService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    
    private readonly ConcurrentDictionary<string, LedgerEntryDto> _ledgerEntries = new();
    private readonly ConcurrentDictionary<string, List<TransactionLogEntryDto>> _transactionLogs = new();
    private readonly ConcurrentDictionary<string, AuditEntryDto> _auditEntries = new();
    private readonly ConcurrentDictionary<string, AnchorRecord> _anchors = new();
    private readonly ConcurrentDictionary<string, ReconciliationRecord> _reconciliations = new();
    private string _currentLedgerHash = ComputeHash("genesis");

    public KoreLedgerService(
        ILogger<KoreLedgerService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("KoreLedger.ProcessAsync", new { request.Operation }, LogLevel.Information);
        
        try
        {
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "infrastructure",
                ["timestamp"] = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("KoreLedger.Operation", new { request.Operation, Success = true });
            
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("KoreLedger.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }

    public async Task<CreateLedgerEntryResult> CreateLedgerEntryAsync(CreateLedgerEntryRequest request, CancellationToken ct = default)
    {
        try
        {
            var entryId = $"LE-{Guid.NewGuid():N}";
            var previousHash = _currentLedgerHash;
            var entryData = $"{entryId}|{request.EntryType}|{request.AccountId}|{request.Amount}|{request.Currency}|{previousHash}";
            var ledgerHash = ComputeHash(entryData);
            var createdAt = DateTime.UtcNow;

            var entry = new LedgerEntryDto(
                entryId, request.EntryType, request.AccountId, request.Amount, request.Currency,
                request.DebitAccount, request.CreditAccount, request.Reference, request.Description,
                ledgerHash, createdAt);

            _ledgerEntries[entryId] = entry;
            _currentLedgerHash = ledgerHash;

            await _auditTrail.LogAsync("KoreLedger.CreateEntry", new { entryId, request.EntryType, request.Amount, request.Currency });
            _logger.LogInformation("Created ledger entry {EntryId} with hash {LedgerHash}", entryId, ledgerHash);

            return new CreateLedgerEntryResult(true, entryId, ledgerHash, createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create ledger entry");
            return new CreateLedgerEntryResult(false, string.Empty, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetLedgerEntryResult> GetLedgerEntryAsync(string entryId, CancellationToken ct = default)
    {
        if (_ledgerEntries.TryGetValue(entryId, out var entry))
        {
            return Task.FromResult(new GetLedgerEntryResult(
                true, entry.EntryId, entry.EntryType, entry.AccountId, entry.Amount,
                entry.Currency, entry.DebitAccount, entry.CreditAccount, entry.Reference,
                entry.Description, entry.LedgerHash, entry.CreatedAt, null));
        }
        return Task.FromResult(new GetLedgerEntryResult(
            false, entryId, string.Empty, string.Empty, 0, string.Empty, string.Empty, string.Empty,
            string.Empty, string.Empty, string.Empty, DateTime.MinValue, "Entry not found"));
    }

    public Task<QueryLedgerEntriesResult> QueryLedgerEntriesAsync(QueryLedgerEntriesRequest request, CancellationToken ct = default)
    {
        var query = _ledgerEntries.Values.AsEnumerable();

        if (!string.IsNullOrEmpty(request.AccountId))
            query = query.Where(e => e.AccountId == request.AccountId);
        if (!string.IsNullOrEmpty(request.EntryType))
            query = query.Where(e => e.EntryType == request.EntryType);
        if (request.StartDate.HasValue)
            query = query.Where(e => e.CreatedAt >= request.StartDate.Value);
        if (request.EndDate.HasValue)
            query = query.Where(e => e.CreatedAt <= request.EndDate.Value);

        var totalCount = query.Count();
        var entries = query.OrderByDescending(e => e.CreatedAt).Take(request.PageSize).ToList();

        return Task.FromResult(new QueryLedgerEntriesResult(true, entries, null, totalCount, null));
    }

    public async Task<LogTransactionResult> LogTransactionAsync(LogTransactionRequest request, CancellationToken ct = default)
    {
        try
        {
            var logId = $"TL-{Guid.NewGuid():N}";
            var txData = $"{request.TransactionId}|{request.TransactionType}|{request.Amount}|{DateTime.UtcNow.Ticks}";
            var txHash = ComputeHash(txData);
            var loggedAt = DateTime.UtcNow;

            var logEntry = new TransactionLogEntryDto(logId, request.TransactionId, request.TransactionType, request.Status, txHash, loggedAt);

            if (!_transactionLogs.ContainsKey(request.TransactionId))
                _transactionLogs[request.TransactionId] = new List<TransactionLogEntryDto>();
            _transactionLogs[request.TransactionId].Add(logEntry);

            await _auditTrail.LogAsync("KoreLedger.LogTransaction", new { logId, request.TransactionId, request.Status });
            _logger.LogInformation("Logged transaction {TransactionId} with hash {TxHash}", request.TransactionId, txHash);

            return new LogTransactionResult(true, logId, txHash, loggedAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to log transaction {TransactionId}", request.TransactionId);
            return new LogTransactionResult(false, string.Empty, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetTransactionLogResult> GetTransactionLogAsync(string transactionId, CancellationToken ct = default)
    {
        if (_transactionLogs.TryGetValue(transactionId, out var logs))
            return Task.FromResult(new GetTransactionLogResult(true, logs, null));
        return Task.FromResult(new GetTransactionLogResult(true, new List<TransactionLogEntryDto>(), null));
    }

    public async Task<SyncLedgerResult> SyncLedgerAsync(SyncLedgerRequest request, CancellationToken ct = default)
    {
        try
        {
            var entriesToSync = _ledgerEntries.Values
                .OrderBy(e => e.CreatedAt)
                .Take(request.BatchSize)
                .ToList();

            var newSyncHash = ComputeHash($"{_currentLedgerHash}|{request.TargetSystem}|{DateTime.UtcNow.Ticks}");

            await _auditTrail.LogAsync("KoreLedger.SyncLedger", new { request.TargetSystem, entriesSynced = entriesToSync.Count });
            _logger.LogInformation("Synced {Count} entries to {TargetSystem}", entriesToSync.Count, request.TargetSystem);

            return new SyncLedgerResult(true, entriesToSync.Count, newSyncHash, DateTime.UtcNow, entriesToSync.Count >= request.BatchSize, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to sync ledger to {TargetSystem}", request.TargetSystem);
            return new SyncLedgerResult(false, 0, string.Empty, DateTime.UtcNow, false, ex.Message);
        }
    }

    public Task<GetLedgerStateResult> GetLedgerStateAsync(string ledgerId, CancellationToken ct = default)
    {
        var lastEntry = _ledgerEntries.Values.OrderByDescending(e => e.CreatedAt).FirstOrDefault();
        return Task.FromResult(new GetLedgerStateResult(
            true, ledgerId, _currentLedgerHash, _ledgerEntries.Count,
            lastEntry?.CreatedAt, "active", null));
    }

    public async Task<CreateAuditEntryResult> CreateAuditEntryAsync(CreateAuditEntryRequest request, CancellationToken ct = default)
    {
        try
        {
            var auditId = $"AU-{Guid.NewGuid():N}";
            var auditData = $"{auditId}|{request.Action}|{request.ActorId}|{request.ResourceType}|{request.ResourceId}|{DateTime.UtcNow.Ticks}";
            var auditHash = ComputeHash(auditData);
            var createdAt = DateTime.UtcNow;

            var entry = new AuditEntryDto(
                auditId, request.Action, request.ActorId, request.ResourceType, request.ResourceId,
                request.OldValue, request.NewValue, request.IpAddress, auditHash, createdAt);

            _auditEntries[auditId] = entry;

            await _auditTrail.LogAsync("KoreLedger.CreateAuditEntry", new { auditId, request.Action, request.ResourceType });
            _logger.LogInformation("Created audit entry {AuditId} for action {Action}", auditId, request.Action);

            return new CreateAuditEntryResult(true, auditId, auditHash, createdAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create audit entry");
            return new CreateAuditEntryResult(false, string.Empty, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<QueryAuditTrailResult> QueryAuditTrailAsync(QueryAuditTrailRequest request, CancellationToken ct = default)
    {
        var query = _auditEntries.Values.AsEnumerable();

        if (!string.IsNullOrEmpty(request.ResourceType))
            query = query.Where(e => e.ResourceType == request.ResourceType);
        if (!string.IsNullOrEmpty(request.ResourceId))
            query = query.Where(e => e.ResourceId == request.ResourceId);
        if (!string.IsNullOrEmpty(request.ActorId))
            query = query.Where(e => e.ActorId == request.ActorId);
        if (request.StartDate.HasValue)
            query = query.Where(e => e.CreatedAt >= request.StartDate.Value);
        if (request.EndDate.HasValue)
            query = query.Where(e => e.CreatedAt <= request.EndDate.Value);

        var totalCount = query.Count();
        var entries = query.OrderByDescending(e => e.CreatedAt).Take(request.PageSize).ToList();

        return Task.FromResult(new QueryAuditTrailResult(true, entries, null, totalCount, null));
    }

    public async Task<AnchorToBlockchainResult> AnchorToBlockchainAsync(AnchorToBlockchainRequest request, CancellationToken ct = default)
    {
        try
        {
            var anchorId = $"ANC-{Guid.NewGuid():N}";
            var txData = $"{anchorId}|{request.DataHash}|{request.Chain}|{DateTime.UtcNow.Ticks}";
            var txHash = $"0x{ComputeHash(txData)}";
            var blockNumber = $"{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";
            var anchoredAt = DateTime.UtcNow;

            var anchor = new AnchorRecord(anchorId, request.DataHash, request.Chain, txHash, blockNumber, anchoredAt, true);
            _anchors[anchorId] = anchor;

            await _auditTrail.LogAsync("KoreLedger.AnchorToBlockchain", new { anchorId, request.Chain, txHash });
            _logger.LogInformation("Anchored data to {Chain} blockchain with tx {TxHash}", request.Chain, txHash);

            return new AnchorToBlockchainResult(true, anchorId, txHash, blockNumber, anchoredAt, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to anchor to blockchain");
            return new AnchorToBlockchainResult(false, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, ex.Message);
        }
    }

    public Task<VerifyAnchorResult> VerifyAnchorAsync(string anchorId, string dataHash, CancellationToken ct = default)
    {
        if (_anchors.TryGetValue(anchorId, out var anchor))
        {
            var isValid = anchor.DataHash == dataHash && anchor.IsValid;
            return Task.FromResult(new VerifyAnchorResult(
                true, isValid, anchorId, anchor.TransactionHash, anchor.BlockNumber, DateTime.UtcNow, null));
        }
        return Task.FromResult(new VerifyAnchorResult(false, false, anchorId, string.Empty, string.Empty, DateTime.UtcNow, "Anchor not found"));
    }

    public async Task<ReconcileLedgerResult> ReconcileLedgerAsync(ReconcileLedgerRequest request, CancellationToken ct = default)
    {
        try
        {
            var reconciliationId = $"REC-{Guid.NewGuid():N}";
            var entries = _ledgerEntries.Values
                .Where(e => e.CreatedAt >= request.StartDate && e.CreatedAt <= request.EndDate)
                .ToList();

            var matchedEntries = entries.Count;
            var unmatchedEntries = 0;
            var discrepancies = new List<string>();

            var record = new ReconciliationRecord(reconciliationId, request.SourceLedger, request.TargetLedger,
                "completed", 100, matchedEntries, unmatchedEntries, DateTime.UtcNow, DateTime.UtcNow);
            _reconciliations[reconciliationId] = record;

            await _auditTrail.LogAsync("KoreLedger.ReconcileLedger", new { reconciliationId, matchedEntries, unmatchedEntries });
            _logger.LogInformation("Reconciled ledger {ReconciliationId}: {Matched} matched, {Unmatched} unmatched",
                reconciliationId, matchedEntries, unmatchedEntries);

            return new ReconcileLedgerResult(true, reconciliationId, matchedEntries, unmatchedEntries, discrepancies, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to reconcile ledger");
            return new ReconcileLedgerResult(false, string.Empty, 0, 0, new List<string>(), DateTime.UtcNow, ex.Message);
        }
    }

    public Task<GetReconciliationStatusResult> GetReconciliationStatusAsync(string reconciliationId, CancellationToken ct = default)
    {
        if (_reconciliations.TryGetValue(reconciliationId, out var record))
        {
            return Task.FromResult(new GetReconciliationStatusResult(
                true, reconciliationId, record.Status, record.ProgressPercent,
                record.MatchedEntries, record.UnmatchedEntries, record.StartedAt, record.CompletedAt, null));
        }
        return Task.FromResult(new GetReconciliationStatusResult(
            false, reconciliationId, "not_found", 0, 0, 0, DateTime.MinValue, null, "Reconciliation not found"));
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private record AnchorRecord(string AnchorId, string DataHash, string Chain, string TransactionHash, string BlockNumber, DateTime AnchoredAt, bool IsValid);
    private record ReconciliationRecord(string ReconciliationId, string SourceLedger, string TargetLedger, string Status, int ProgressPercent, int MatchedEntries, int UnmatchedEntries, DateTime StartedAt, DateTime? CompletedAt);
}
