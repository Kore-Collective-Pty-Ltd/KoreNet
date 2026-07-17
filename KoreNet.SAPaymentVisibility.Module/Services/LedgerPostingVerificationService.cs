using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.SAPaymentVisibility.Module.Data;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface ILedgerPostingVerificationService
{
    Task<LedgerVerificationResult> VerifyPostingAsync(string koreId, LedgerPostingData postingData, CancellationToken ct = default);
    Task<bool> VerifyDebitCreditBalanceAsync(string koreId, decimal debitAmount, decimal creditAmount, CancellationToken ct = default);
    Task<bool> VerifyNoDuplicatePostingAsync(string koreId, CancellationToken ct = default);
    Task<bool> VerifyHashChainContinuityAsync(string koreId, string previousHash, string currentHash, CancellationToken ct = default);
    Task<HashChainVerificationReport> VerifyFullHashChainAsync(string koreId, CancellationToken ct = default);
}

public sealed class LedgerPostingVerificationService : ILedgerPostingVerificationService
{
    private readonly SAPaymentVisibilityDbContext _db;
    private readonly ISAPaymentVisibilityStateService _stateService;
    private readonly IImmutableAuditLogger _auditLogger;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly ILogger<LedgerPostingVerificationService> _logger;

    public LedgerPostingVerificationService(
        SAPaymentVisibilityDbContext db,
        ISAPaymentVisibilityStateService stateService,
        IImmutableAuditLogger auditLogger,
        SAVisibilityTelemetry telemetry,
        ILogger<LedgerPostingVerificationService> logger)
    {
        _db = db;
        _stateService = stateService;
        _auditLogger = auditLogger;
        _telemetry = telemetry;
        _logger = logger;
    }

    public async Task<LedgerVerificationResult> VerifyPostingAsync(
        string koreId,
        LedgerPostingData postingData,
        CancellationToken ct = default)
    {
        _logger.LogInformation("Verifying ledger posting for KoreId {KoreId}", koreId);

        var result = new LedgerVerificationResult { KoreId = koreId };

        result.DebitCreditBalanced = Math.Abs(postingData.DebitAmount - postingData.CreditAmount) < 0.01m;
        if (!result.DebitCreditBalanced)
        {
            result.Failures.Add($"Debit-credit imbalance: debit={postingData.DebitAmount}, credit={postingData.CreditAmount}");
            _telemetry.RecordLedgerVerificationFailure("debit_credit_imbalance");
        }

        result.NoDuplicatePosting = await VerifyNoDuplicatePostingAsync(koreId, ct);
        if (!result.NoDuplicatePosting)
        {
            result.Failures.Add("Duplicate posting detected for same KoreId");
            _telemetry.RecordLedgerVerificationFailure("duplicate_posting");
        }

        if (!string.IsNullOrEmpty(postingData.PreviousLedgerHash) && !string.IsNullOrEmpty(postingData.CurrentLedgerHash))
        {
            result.HashChainValid = await VerifyHashChainContinuityAsync(
                koreId, postingData.PreviousLedgerHash, postingData.CurrentLedgerHash, ct);
            if (!result.HashChainValid)
            {
                result.Failures.Add("Ledger hash chain discontinuity detected");
                _telemetry.RecordLedgerVerificationFailure("hash_chain_break");
            }
        }

        var expectedHash = ComputePostingHash(postingData);
        result.PostingHashValid = string.Equals(expectedHash, postingData.CurrentLedgerHash, StringComparison.OrdinalIgnoreCase);
        if (!result.PostingHashValid)
        {
            result.Failures.Add($"Posting hash mismatch: expected={expectedHash}, actual={postingData.CurrentLedgerHash}");
            _telemetry.RecordLedgerVerificationFailure("posting_hash_mismatch");
        }

        result.IsValid = result.DebitCreditBalanced && result.NoDuplicatePosting && result.HashChainValid && result.PostingHashValid;

        if (result.IsValid)
        {
            var entry = await _stateService.GetByKoreIdAsync(koreId, ct);
            if (entry != null)
            {
                entry.LedgerPostedAt = DateTime.UtcNow;
                entry.LedgerHash = postingData.CurrentLedgerHash;
                entry.DebitCreditBalanced = true;

                await _stateService.TransitionAsync(koreId, SAPaymentState.POSTED, "LEDGER_POSTING_VERIFIED",
                    new Dictionary<string, object>
                    {
                        ["debit_amount"] = postingData.DebitAmount,
                        ["credit_amount"] = postingData.CreditAmount,
                        ["ledger_hash"] = postingData.CurrentLedgerHash ?? string.Empty,
                        ["posting_reference"] = postingData.PostingReference ?? string.Empty
                    }, ct);
            }

            _telemetry.RecordLedgerVerificationSuccess();
        }

        await _auditLogger.LogAsync(koreId, "LEDGER_POSTING_VERIFICATION", new
        {
            result.IsValid,
            result.DebitCreditBalanced,
            result.NoDuplicatePosting,
            result.HashChainValid,
            result.PostingHashValid,
            result.Failures,
            postingData.DebitAmount,
            postingData.CreditAmount,
            postingData.PostingReference
        }, ct);

        _logger.LogInformation("Ledger posting verification for KoreId {KoreId}: {Status}", koreId, result.IsValid ? "PASSED" : "FAILED");

        return result;
    }

    public async Task<bool> VerifyDebitCreditBalanceAsync(string koreId, decimal debitAmount, decimal creditAmount, CancellationToken ct = default)
    {
        var balanced = Math.Abs(debitAmount - creditAmount) < 0.01m;
        await _auditLogger.LogAsync(koreId, "DEBIT_CREDIT_BALANCE_CHECK", new { debitAmount, creditAmount, balanced }, ct);
        return balanced;
    }

    public async Task<bool> VerifyNoDuplicatePostingAsync(string koreId, CancellationToken ct = default)
    {
        var transitions = await _stateService.GetTransitionHistoryAsync(koreId, ct);
        var postingCount = transitions.Count(t => t.ToState == SAPaymentState.POSTED && t.Trigger == "LEDGER_POSTING_VERIFIED");
        return postingCount <= 1;
    }

    public async Task<bool> VerifyHashChainContinuityAsync(string koreId, string previousHash, string currentHash, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(previousHash) || string.IsNullOrEmpty(currentHash))
        {
            _logger.LogWarning("Hash chain continuity check failed for KoreId {KoreId}: null or empty hash parameters", koreId);
            _telemetry.RecordLedgerVerificationFailure("null_hash_parameter");
            return false;
        }

        if (previousHash.Length != 64 || currentHash.Length != 64)
        {
            _logger.LogWarning("Hash chain continuity check failed for KoreId {KoreId}: invalid hash length (previous={PrevLen}, current={CurLen})",
                koreId, previousHash.Length, currentHash.Length);
            _telemetry.RecordLedgerVerificationFailure("invalid_hash_length");
            return false;
        }

        var transitions = await _db.StateTransitions
            .Where(t => t.KoreId == koreId)
            .OrderBy(t => t.TransitionedAt)
            .ThenBy(t => t.Id)
            .ToListAsync(ct);

        if (transitions.Count == 0)
        {
            _logger.LogWarning("Hash chain continuity check failed for KoreId {KoreId}: no state transitions found", koreId);
            _telemetry.RecordLedgerVerificationFailure("no_transitions");
            return false;
        }

        for (int i = 0; i < transitions.Count; i++)
        {
            var transition = transitions[i];
            var expectedPreviousHash = i == 0 ? "GENESIS" : transitions[i - 1].AuditHash;

            if (!string.Equals(transition.PreviousAuditHash, expectedPreviousHash, StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogError(
                    "Hash chain BROKEN for KoreId {KoreId} at transition {TransitionId} (index {Index}): expected PreviousAuditHash={Expected}, got={Actual}, FromState={From}, ToState={To}, Trigger={Trigger}",
                    koreId, transition.Id, i, expectedPreviousHash, transition.PreviousAuditHash,
                    transition.FromState, transition.ToState, transition.Trigger);
                _telemetry.RecordLedgerVerificationFailure("chain_link_broken");

                await _auditLogger.LogAsync(koreId, "HASH_CHAIN_BREAK_DETECTED", new
                {
                    transitionId = transition.Id,
                    index = i,
                    expectedPreviousHash,
                    actualPreviousHash = transition.PreviousAuditHash,
                    fromState = transition.FromState.ToString(),
                    toState = transition.ToState.ToString(),
                    trigger = transition.Trigger,
                    transitionedAt = transition.TransitionedAt
                }, ct);

                return false;
            }

            if (string.IsNullOrEmpty(transition.AuditHash) || transition.AuditHash.Length != 64)
            {
                _logger.LogError(
                    "Hash chain INVALID for KoreId {KoreId} at transition {TransitionId}: AuditHash is malformed (length={Len})",
                    koreId, transition.Id, transition.AuditHash?.Length ?? 0);
                _telemetry.RecordLedgerVerificationFailure("malformed_audit_hash");
                return false;
            }
        }

        bool previousHashFound = false;
        bool currentHashFound = false;
        bool pairIsConsecutive = false;

        for (int i = 0; i < transitions.Count; i++)
        {
            if (string.Equals(transitions[i].AuditHash, previousHash, StringComparison.OrdinalIgnoreCase))
            {
                previousHashFound = true;
                if (i + 1 < transitions.Count &&
                    string.Equals(transitions[i + 1].AuditHash, currentHash, StringComparison.OrdinalIgnoreCase))
                {
                    pairIsConsecutive = true;
                }
            }

            if (string.Equals(transitions[i].AuditHash, currentHash, StringComparison.OrdinalIgnoreCase))
            {
                currentHashFound = true;
            }
        }

        if (string.Equals(previousHash, "GENESIS", StringComparison.OrdinalIgnoreCase) &&
            transitions.Count > 0 &&
            string.Equals(transitions[0].PreviousAuditHash, "GENESIS", StringComparison.OrdinalIgnoreCase))
        {
            previousHashFound = true;
            if (string.Equals(transitions[0].AuditHash, currentHash, StringComparison.OrdinalIgnoreCase))
                pairIsConsecutive = true;
        }

        if (!previousHashFound)
        {
            _logger.LogError("Hash chain verification failed for KoreId {KoreId}: previousHash {Hash} not found in chain", koreId, previousHash);
            _telemetry.RecordLedgerVerificationFailure("previous_hash_not_in_chain");
            return false;
        }

        if (!currentHashFound)
        {
            _logger.LogError("Hash chain verification failed for KoreId {KoreId}: currentHash {Hash} not found in chain", koreId, currentHash);
            _telemetry.RecordLedgerVerificationFailure("current_hash_not_in_chain");
            return false;
        }

        if (!pairIsConsecutive)
        {
            _logger.LogError("Hash chain verification failed for KoreId {KoreId}: previousHash and currentHash are not consecutive in chain", koreId);
            _telemetry.RecordLedgerVerificationFailure("hashes_not_consecutive");
            return false;
        }

        var entry = await _db.VisibilityEntries.FirstOrDefaultAsync(e => e.KoreId == koreId, ct);
        if (entry != null)
        {
            var lastTransition = transitions[^1];
            if (!string.Equals(entry.AuditHashChain, lastTransition.AuditHash, StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogError(
                    "Hash chain HEAD mismatch for KoreId {KoreId}: entry.AuditHashChain={EntryHash} != lastTransition.AuditHash={TransitionHash}",
                    koreId, entry.AuditHashChain, lastTransition.AuditHash);
                _telemetry.RecordLedgerVerificationFailure("head_hash_mismatch");
                return false;
            }
        }

        _logger.LogInformation("Hash chain continuity verified for KoreId {KoreId}: {Count} transitions, chain intact", koreId, transitions.Count);
        _telemetry.RecordHashChainVerificationSuccess();
        return true;
    }

    public async Task<HashChainVerificationReport> VerifyFullHashChainAsync(string koreId, CancellationToken ct = default)
    {
        var report = new HashChainVerificationReport { KoreId = koreId, VerifiedAt = DateTime.UtcNow };

        var entry = await _db.VisibilityEntries.FirstOrDefaultAsync(e => e.KoreId == koreId, ct);
        if (entry == null)
        {
            report.IsValid = false;
            report.Failures.Add("No visibility entry found for KoreId");
            return report;
        }

        var transitions = await _db.StateTransitions
            .Where(t => t.KoreId == koreId)
            .OrderBy(t => t.TransitionedAt)
            .ThenBy(t => t.Id)
            .ToListAsync(ct);

        report.TransitionCount = transitions.Count;
        report.EntryAuditHashChain = entry.AuditHashChain;

        if (transitions.Count == 0)
        {
            report.IsValid = false;
            report.Failures.Add("No state transitions found");
            return report;
        }

        report.GenesisHash = transitions[0].PreviousAuditHash;
        report.HeadHash = transitions[^1].AuditHash;

        if (!string.Equals(transitions[0].PreviousAuditHash, "GENESIS", StringComparison.OrdinalIgnoreCase))
        {
            report.IsValid = false;
            report.Failures.Add($"Chain does not start with GENESIS: first PreviousAuditHash={transitions[0].PreviousAuditHash}");
        }

        for (int i = 0; i < transitions.Count; i++)
        {
            var transition = transitions[i];
            var expectedPrevious = i == 0 ? "GENESIS" : transitions[i - 1].AuditHash;

            if (!string.Equals(transition.PreviousAuditHash, expectedPrevious, StringComparison.OrdinalIgnoreCase))
            {
                report.IsValid = false;
                report.BrokenLinks.Add(new HashChainBrokenLink
                {
                    TransitionId = transition.Id,
                    Index = i,
                    ExpectedPreviousHash = expectedPrevious,
                    ActualPreviousHash = transition.PreviousAuditHash,
                    FromState = transition.FromState,
                    ToState = transition.ToState,
                    Trigger = transition.Trigger,
                    TransitionedAt = transition.TransitionedAt
                });
            }

            if (string.IsNullOrEmpty(transition.AuditHash) || transition.AuditHash.Length != 64)
            {
                report.IsValid = false;
                report.Failures.Add($"Malformed AuditHash at transition {transition.Id} (index {i}): length={transition.AuditHash?.Length ?? 0}");
            }
        }

        if (!string.Equals(entry.AuditHashChain, transitions[^1].AuditHash, StringComparison.OrdinalIgnoreCase))
        {
            report.IsValid = false;
            report.Failures.Add($"HEAD mismatch: entry.AuditHashChain={entry.AuditHashChain}, lastTransition.AuditHash={transitions[^1].AuditHash}");
        }

        var auditChainValid = await _auditLogger.VerifyHashChainAsync(koreId, ct);
        report.AuditLogChainValid = auditChainValid;
        if (!auditChainValid)
        {
            report.IsValid = false;
            report.Failures.Add("Immutable audit log hash chain verification failed");
        }

        if (report.BrokenLinks.Count == 0 && report.Failures.Count == 0)
        {
            report.IsValid = true;
        }

        await _auditLogger.LogAsync(koreId, "FULL_HASH_CHAIN_VERIFICATION", new
        {
            report.IsValid,
            report.TransitionCount,
            brokenLinkCount = report.BrokenLinks.Count,
            failureCount = report.Failures.Count,
            report.AuditLogChainValid,
            verifiedAt = report.VerifiedAt
        }, ct);

        if (report.IsValid)
        {
            _telemetry.RecordHashChainVerificationSuccess();
            _logger.LogInformation("Full hash chain verification PASSED for KoreId {KoreId}: {Count} transitions verified", koreId, transitions.Count);
        }
        else
        {
            _telemetry.RecordHashChainVerificationFailure();
            _logger.LogError("Full hash chain verification FAILED for KoreId {KoreId}: {BrokenLinks} broken links, {Failures} failures",
                koreId, report.BrokenLinks.Count, report.Failures.Count);
        }

        return report;
    }

    private static string ComputePostingHash(LedgerPostingData data)
    {
        var input = $"{data.KoreId}:{data.DebitAmount}:{data.CreditAmount}:{data.PostingReference}:{data.PostingTimestamp:O}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public sealed class LedgerPostingData
{
    public string KoreId { get; set; } = string.Empty;
    public decimal DebitAmount { get; set; }
    public decimal CreditAmount { get; set; }
    public string? PostingReference { get; set; }
    public string? PreviousLedgerHash { get; set; }
    public string? CurrentLedgerHash { get; set; }
    public DateTime PostingTimestamp { get; set; } = DateTime.UtcNow;
}

public sealed class LedgerVerificationResult
{
    public string KoreId { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public bool DebitCreditBalanced { get; set; }
    public bool NoDuplicatePosting { get; set; }
    public bool HashChainValid { get; set; } = true;
    public bool PostingHashValid { get; set; } = true;
    public List<string> Failures { get; set; } = new();
}

public sealed class HashChainVerificationReport
{
    public string KoreId { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public int TransitionCount { get; set; }
    public string? GenesisHash { get; set; }
    public string? HeadHash { get; set; }
    public string? EntryAuditHashChain { get; set; }
    public bool AuditLogChainValid { get; set; }
    public DateTime VerifiedAt { get; set; }
    public List<HashChainBrokenLink> BrokenLinks { get; set; } = new();
    public List<string> Failures { get; set; } = new();
}

public sealed class HashChainBrokenLink
{
    public long TransitionId { get; set; }
    public int Index { get; set; }
    public string ExpectedPreviousHash { get; set; } = string.Empty;
    public string ActualPreviousHash { get; set; } = string.Empty;
    public SAPaymentState FromState { get; set; }
    public SAPaymentState ToState { get; set; }
    public string Trigger { get; set; } = string.Empty;
    public DateTime TransitionedAt { get; set; }
}
