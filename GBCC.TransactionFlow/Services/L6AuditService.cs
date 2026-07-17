using System.Security.Cryptography;
using System.Text;
using System.Collections.Concurrent;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// L6 - AUDIT &amp; FORENSIC IMMUTABILITY
/// Logs all transitions with hash-anchored, timestamped forensic records.
/// Generates proof packs with persistent hashes for audit protection.
/// Maintains continuous audit artifact emission for compliance monitoring.
/// </summary>
public interface IL6AuditService
{
    Task<GbccPipelineResult> RecordAuditTrailAsync(GbccTransaction transaction, string action, string details, AuditSeverity severity = AuditSeverity.INFO, CancellationToken ct = default);
    Task<GbccPipelineResult> AnchorHashAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<List<GbccAuditEntry>> GetAuditTrailAsync(string transactionId, CancellationToken ct = default);
    Task<bool> VerifyAuditChainAsync(string transactionId, CancellationToken ct = default);
    Task<GbccPipelineResult> GenerateProofPackAsync(GbccTransaction transaction, CancellationToken ct = default);
}

public class L6AuditService : IL6AuditService
{
    private readonly ILogger<L6AuditService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    private readonly ConcurrentDictionary<string, List<GbccAuditEntry>> _auditStore = new();
    private readonly ConcurrentDictionary<string, string> _lastTransactionHash = new();

    public L6AuditService(
        ILogger<L6AuditService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<GbccPipelineResult> RecordAuditTrailAsync(
        GbccTransaction transaction,
        string action,
        string details,
        AuditSeverity severity = AuditSeverity.INFO,
        CancellationToken ct = default)
    {
        _logger.LogInformation("L6-AUDIT: Recording audit entry for {TransactionId} - {Action}",
            transaction.TransactionId, action);

        var previousHash = _lastTransactionHash.GetValueOrDefault(transaction.TransactionId, "");

        var entry = new GbccAuditEntry
        {
            AuditId = GenerateId("AUD"),
            TransactionId = transaction.TransactionId,
            Layer = DetermineLayer(action),
            Action = action,
            Severity = severity,
            Details = details,
            ActorId = "GBCC-TransactionFlow",
            PreviousRecordHash = previousHash,
            Timestamp = DateTime.UtcNow,
            Metadata = new Dictionary<string, string>
            {
                ["koreId"] = transaction.KoreId,
                ["currentState"] = transaction.CurrentState.ToString(),
                ["ledgerAssignment"] = transaction.LedgerAssignment.ToString()
            }
        };

        // Compute hash chain
        entry.RecordHash = ComputeHash(
            $"{entry.AuditId}|{entry.TransactionId}|{entry.Action}|{entry.Details}|{previousHash}|{entry.Timestamp:O}");
        entry.LickSignature = GenerateLickSignature(entry.RecordHash);

        _lastTransactionHash[transaction.TransactionId] = entry.RecordHash;

        // Store audit entry
        var txAudit = _auditStore.GetOrAdd(transaction.TransactionId, _ => new List<GbccAuditEntry>());
        lock (txAudit)
        {
            txAudit.Add(entry);
        }

        // Also add to transaction's local audit entries
        transaction.AuditEntries.Add(entry);
        transaction.AuditHash = entry.RecordHash;

        await _auditTrail.LogAsync("GBCC.L6.AuditEntry", new
        {
            entry.AuditId,
            entry.TransactionId,
            entry.Layer,
            entry.Action,
            entry.Severity,
            entry.RecordHash,
            entry.PreviousRecordHash,
            timestamp = entry.Timestamp
        });

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L6-AUDIT",
            Message = $"Audit entry recorded: {entry.AuditId}",
            Details = new Dictionary<string, string>
            {
                ["auditId"] = entry.AuditId,
                ["recordHash"] = entry.RecordHash,
                ["lickSignature"] = entry.LickSignature,
                ["severity"] = severity.ToString()
            }
        };
    }

    public async Task<GbccPipelineResult> AnchorHashAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("L6-AUDIT: Anchoring hash for {TransactionId}", transaction.TransactionId);

        var auditEntries = await GetAuditTrailAsync(transaction.TransactionId, ct);
        if (auditEntries.Count == 0)
        {
            return new GbccPipelineResult
            {
                Success = false,
                TransactionId = transaction.TransactionId,
                Layer = "L6-AUDIT",
                ErrorCode = "NO_AUDIT_ENTRIES",
                ErrorMessage = "No audit entries found to anchor"
            };
        }

        // Create anchor hash from all audit entry hashes
        var allHashes = string.Join("|", auditEntries.Select(e => e.RecordHash));
        var anchorHash = ComputeHash($"ANCHOR|{transaction.TransactionId}|{allHashes}|{DateTime.UtcNow:O}");

        transaction.AuditHash = anchorHash;

        await _auditTrail.LogAsync("GBCC.L6.HashAnchored", new
        {
            transaction.TransactionId,
            anchorHash,
            entryCount = auditEntries.Count,
            timestamp = DateTime.UtcNow
        });

        _logger.LogInformation("L6-AUDIT: Hash anchored for {TransactionId}: {AnchorHash}",
            transaction.TransactionId, anchorHash[..16] + "...");

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L6-AUDIT",
            Message = $"Hash anchored with {auditEntries.Count} entries",
            Details = new Dictionary<string, string>
            {
                ["anchorHash"] = anchorHash,
                ["entryCount"] = auditEntries.Count.ToString()
            }
        };
    }

    public Task<List<GbccAuditEntry>> GetAuditTrailAsync(string transactionId, CancellationToken ct = default)
    {
        if (_auditStore.TryGetValue(transactionId, out var entries))
        {
            lock (entries)
            {
                return Task.FromResult(entries.OrderBy(e => e.Timestamp).ToList());
            }
        }
        return Task.FromResult(new List<GbccAuditEntry>());
    }

    public async Task<bool> VerifyAuditChainAsync(string transactionId, CancellationToken ct = default)
    {
        var entries = await GetAuditTrailAsync(transactionId, ct);
        if (entries.Count == 0)
            return true;

        // Verify hash chain integrity
        for (int i = 1; i < entries.Count; i++)
        {
            if (entries[i].PreviousRecordHash != entries[i - 1].RecordHash)
            {
                _logger.LogCritical(
                    "L6-AUDIT: HASH CHAIN BROKEN for {TransactionId} at entry {AuditId}",
                    transactionId, entries[i].AuditId);
                return false;
            }
        }

        _logger.LogInformation("L6-AUDIT: Hash chain verified for {TransactionId} ({Count} entries)",
            transactionId, entries.Count);
        return true;
    }

    public async Task<GbccPipelineResult> GenerateProofPackAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("L6-AUDIT: Generating proof pack for {TransactionId}", transaction.TransactionId);

        var auditEntries = await GetAuditTrailAsync(transaction.TransactionId, ct);
        var chainValid = await VerifyAuditChainAsync(transaction.TransactionId, ct);

        var proofPackHash = ComputeHash(
            $"PROOF|{transaction.TransactionId}|{transaction.KoreId}|{auditEntries.Count}|{chainValid}|{DateTime.UtcNow:O}");

        await _auditTrail.LogAsync("GBCC.L6.ProofPackGenerated", new
        {
            transaction.TransactionId,
            proofPackHash,
            entryCount = auditEntries.Count,
            chainValid,
            timestamp = DateTime.UtcNow
        });

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L6-AUDIT",
            Message = $"Proof pack generated with {auditEntries.Count} entries (chain valid: {chainValid})",
            Details = new Dictionary<string, string>
            {
                ["proofPackHash"] = proofPackHash,
                ["entryCount"] = auditEntries.Count.ToString(),
                ["chainValid"] = chainValid.ToString(),
                ["generatedAt"] = DateTime.UtcNow.ToString("O")
            }
        };
    }

    private static string DetermineLayer(string action)
    {
        if (action.Contains("L1") || action.Contains("Ingest")) return "L1-INGESTION";
        if (action.Contains("L2") || action.Contains("Orchestrat") || action.Contains("Transition")) return "L2-ORCHESTRATION";
        if (action.Contains("L3") || action.Contains("Intelligen") || action.Contains("Sniff")) return "L3-INTELLIGENCE";
        if (action.Contains("L4") || action.Contains("Reconcil") || action.Contains("Bank")) return "L4-RECONCILIATION";
        if (action.Contains("L5") || action.Contains("Ledger") || action.Contains("Promot")) return "L5-LEDGER_AUTHORITY";
        if (action.Contains("L6") || action.Contains("Audit") || action.Contains("Hash")) return "L6-AUDIT";
        if (action.Contains("L7") || action.Contains("Sovereign") || action.Contains("Regulat")) return "L7-SOVEREIGN";
        return "UNKNOWN";
    }

    private static string GenerateId(string prefix)
    {
        var bytes = RandomNumberGenerator.GetBytes(6);
        return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Convert.ToHexString(bytes).ToUpper()}";
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string GenerateLickSignature(string hash)
    {
        var lickData = $"LICK-v1|{hash}|{DateTime.UtcNow:O}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(lickData));
        return $"LICK-{Convert.ToHexString(bytes).ToLowerInvariant()[..32]}";
    }
}
