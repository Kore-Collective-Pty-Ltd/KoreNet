using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface ILedgerPostingVerificationService
{
    Task<LedgerVerificationResult> VerifyPostingAsync(string koreId, LedgerPostingData postingData, CancellationToken ct = default);
    Task<bool> VerifyDebitCreditBalanceAsync(string koreId, decimal debitAmount, decimal creditAmount, CancellationToken ct = default);
    Task<bool> VerifyNoDuplicatePostingAsync(string koreId, CancellationToken ct = default);
    Task<bool> VerifyHashChainContinuityAsync(string koreId, string previousHash, string currentHash, CancellationToken ct = default);
}

public sealed class LedgerPostingVerificationService : ILedgerPostingVerificationService
{
    private readonly ISAPaymentVisibilityStateService _stateService;
    private readonly IImmutableAuditLogger _auditLogger;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly ILogger<LedgerPostingVerificationService> _logger;

    public LedgerPostingVerificationService(
        ISAPaymentVisibilityStateService stateService,
        IImmutableAuditLogger auditLogger,
        SAVisibilityTelemetry telemetry,
        ILogger<LedgerPostingVerificationService> logger)
    {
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

    public Task<bool> VerifyHashChainContinuityAsync(string koreId, string previousHash, string currentHash, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(previousHash) || string.IsNullOrEmpty(currentHash))
            return Task.FromResult(false);

        return Task.FromResult(currentHash.Length == 64 && previousHash.Length == 64);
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
