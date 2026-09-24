using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// Phase 5: Bank Narrative Lock Service
/// Prevents story-swapping by capturing and locking the first explanation from a bank.
/// Any narrative drift triggers CREDIBILITY_BREACH_EVENT.
/// </summary>
public interface INarrativeLockService
{
    Task<NarrativeLock> RecordNarrativeAsync(Guid transactionId, NarrativeInput input);
    Task<NarrativeLock?> GetFirstNarrativeAsync(Guid transactionId, string bankCode);
    Task<IEnumerable<NarrativeLock>> GetNarrativeHistoryAsync(Guid transactionId);
    Task<bool> DetectDriftAsync(Guid transactionId, string bankCode, string newNarrative);
    Task<int> CalculateDriftScoreAsync(string originalNarrative, string newNarrative);
}

public class NarrativeLockService : INarrativeLockService
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILogger<NarrativeLockService> _logger;

    // Drift threshold - narratives with drift score above this trigger CREDIBILITY_BREACH_EVENT
    private const int DriftThreshold = 30;

    public NarrativeLockService(
        LedgerFinalityDbContext dbContext,
        ILickSignatureService lickService,
        ILogger<NarrativeLockService> logger)
    {
        _dbContext = dbContext;
        _lickService = lickService;
        _logger = logger;
    }

    public async Task<NarrativeLock> RecordNarrativeAsync(Guid transactionId, NarrativeInput input)
    {
        var transaction = await _dbContext.Transactions
            .Include(t => t.NarrativeLocks)
            .FirstOrDefaultAsync(t => t.Id == transactionId);

        if (transaction == null)
        {
            throw new ArgumentException($"Transaction {transactionId} not found");
        }

        // Get existing narratives from this bank
        var existingNarratives = transaction.NarrativeLocks
            .Where(n => n.BankCode == input.BankCode)
            .OrderBy(n => n.SequenceNumber)
            .ToList();

        var isFirstNarrative = !existingNarratives.Any();
        var sequenceNumber = existingNarratives.Count + 1;
        var narrativeHash = ComputeHash(input.NarrativeText);

        var narrativeLock = new NarrativeLock
        {
            TransactionId = transactionId,
            BankCode = input.BankCode,
            SequenceNumber = sequenceNumber,
            NarrativeText = input.NarrativeText,
            NarrativeHash = narrativeHash,
            Status = isFirstNarrative ? NarrativeLockStatus.LOCKED : NarrativeLockStatus.AWAITING,
            IsFirstNarrative = isFirstNarrative,
            NarrativeSource = input.NarrativeSource,
            NarrativeProvider = input.NarrativeProvider,
            ReceivedAt = DateTime.UtcNow
        };

        // If not first narrative, check for drift
        if (!isFirstNarrative)
        {
            var firstNarrative = existingNarratives.First();
            narrativeLock.PriorNarrativeHash = firstNarrative.NarrativeHash;
            narrativeLock.DeltaExplanation = input.DeltaExplanation;

            // Calculate drift score
            var driftScore = await CalculateDriftScoreAsync(firstNarrative.NarrativeText, input.NarrativeText);
            narrativeLock.DriftScore = driftScore;

            if (driftScore > DriftThreshold)
            {
                narrativeLock.DriftDetected = true;
                narrativeLock.Status = NarrativeLockStatus.DRIFT_DETECTED;

                // Check if delta explanation is provided
                if (string.IsNullOrWhiteSpace(input.DeltaExplanation))
                {
                    // No delta explanation - trigger CREDIBILITY_BREACH_EVENT
                    narrativeLock.CredibilityBreachTriggered = true;
                    narrativeLock.CredibilityBreachAt = DateTime.UtcNow;
                    narrativeLock.Status = NarrativeLockStatus.CREDIBILITY_BREACH;

                    await RecordCredibilityBreachViolation(transaction, narrativeLock, firstNarrative);
                }

                _logger.LogWarning(
                    "Narrative drift detected for transaction {TransactionId} from bank {BankCode}. Drift score: {DriftScore}",
                    transactionId, input.BankCode, driftScore);
            }
        }

        // Generate LICK signature
        narrativeLock.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{narrativeLock.Id}|{narrativeLock.NarrativeHash}|{narrativeLock.ReceivedAt:O}");

        _dbContext.NarrativeLocks.Add(narrativeLock);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Recorded narrative {SequenceNumber} for transaction {TransactionId} from bank {BankCode}. IsFirst: {IsFirst}",
            sequenceNumber, transactionId, input.BankCode, isFirstNarrative);

        return narrativeLock;
    }

    public async Task<NarrativeLock?> GetFirstNarrativeAsync(Guid transactionId, string bankCode)
    {
        return await _dbContext.NarrativeLocks
            .Where(n => n.TransactionId == transactionId && n.BankCode == bankCode && n.IsFirstNarrative)
            .FirstOrDefaultAsync();
    }

    public async Task<IEnumerable<NarrativeLock>> GetNarrativeHistoryAsync(Guid transactionId)
    {
        return await _dbContext.NarrativeLocks
            .Where(n => n.TransactionId == transactionId)
            .OrderBy(n => n.BankCode)
            .ThenBy(n => n.SequenceNumber)
            .ToListAsync();
    }

    public async Task<bool> DetectDriftAsync(Guid transactionId, string bankCode, string newNarrative)
    {
        var firstNarrative = await GetFirstNarrativeAsync(transactionId, bankCode);
        if (firstNarrative == null)
        {
            return false; // No first narrative to compare against
        }

        var driftScore = await CalculateDriftScoreAsync(firstNarrative.NarrativeText, newNarrative);
        return driftScore > DriftThreshold;
    }

    public Task<int> CalculateDriftScoreAsync(string originalNarrative, string newNarrative)
    {
        // Calculate drift score using multiple metrics
        var score = 0;

        // 1. Levenshtein distance normalized (0-40 points)
        var levenshteinScore = CalculateLevenshteinScore(originalNarrative, newNarrative);
        score += levenshteinScore;

        // 2. Key phrase changes (0-30 points)
        var keyPhraseScore = CalculateKeyPhraseScore(originalNarrative, newNarrative);
        score += keyPhraseScore;

        // 3. Sentiment/tone shift (0-30 points)
        var sentimentScore = CalculateSentimentScore(originalNarrative, newNarrative);
        score += sentimentScore;

        return Task.FromResult(Math.Min(score, 100));
    }

    private int CalculateLevenshteinScore(string original, string newText)
    {
        var distance = LevenshteinDistance(original.ToLowerInvariant(), newText.ToLowerInvariant());
        var maxLength = Math.Max(original.Length, newText.Length);
        if (maxLength == 0) return 0;

        var normalizedDistance = (double)distance / maxLength;
        return (int)(normalizedDistance * 40);
    }

    private int CalculateKeyPhraseScore(string original, string newText)
    {
        // Key phrases that indicate different narratives
        var contradictoryPhrases = new[]
        {
            ("posted", "not posted"),
            ("available", "unavailable"),
            ("credited", "not credited"),
            ("processed", "pending"),
            ("completed", "in progress"),
            ("received", "not received"),
            ("confirmed", "unconfirmed"),
            ("approved", "rejected"),
            ("cleared", "held"),
            ("released", "blocked")
        };

        var score = 0;
        var originalLower = original.ToLowerInvariant();
        var newLower = newText.ToLowerInvariant();

        foreach (var (positive, negative) in contradictoryPhrases)
        {
            var originalHasPositive = originalLower.Contains(positive) && !originalLower.Contains(negative);
            var newHasNegative = newLower.Contains(negative) || !newLower.Contains(positive);

            if (originalHasPositive && newHasNegative)
            {
                score += 6; // Each contradiction adds 6 points (max 5 contradictions = 30)
            }
        }

        return Math.Min(score, 30);
    }

    private int CalculateSentimentScore(string original, string newText)
    {
        // Simple sentiment analysis based on key words
        var positiveWords = new[] { "completed", "successful", "confirmed", "processed", "available", "credited", "posted", "cleared" };
        var negativeWords = new[] { "failed", "rejected", "pending", "delayed", "held", "blocked", "unavailable", "error", "issue", "problem" };

        var originalPositive = positiveWords.Count(w => MentionsTerm(original, w));
        var originalNegative = negativeWords.Count(w => MentionsTerm(original, w));
        var newPositive = positiveWords.Count(w => MentionsTerm(newText, w));
        var newNegative = negativeWords.Count(w => MentionsTerm(newText, w));

        var originalSentiment = originalPositive - originalNegative;
        var newSentiment = newPositive - newNegative;

        var sentimentShift = Math.Abs(originalSentiment - newSentiment);
        return Math.Min(sentimentShift * 10, 30);
    }

    /// <summary>
    /// Whole-word, negation-aware term match. A plain Contains() treats "unavailable" as
    /// containing "available" and "not posted" as containing "posted", which scores a fully
    /// negated bank narrative as positive and hides exactly the contradiction this service exists
    /// to detect.
    /// </summary>
    private static bool MentionsTerm(string text, string term)
    {
        var pattern = $@"(?<!\bnot\s)(?<!\bno\s)(?<!\bnever\s)\b{Regex.Escape(term)}\b";
        return Regex.IsMatch(text, pattern, RegexOptions.IgnoreCase);
    }

    private int LevenshteinDistance(string s1, string s2)
    {
        var m = s1.Length;
        var n = s2.Length;
        var d = new int[m + 1, n + 1];

        for (var i = 0; i <= m; i++) d[i, 0] = i;
        for (var j = 0; j <= n; j++) d[0, j] = j;

        for (var j = 1; j <= n; j++)
        {
            for (var i = 1; i <= m; i++)
            {
                var cost = s1[i - 1] == s2[j - 1] ? 0 : 1;
                d[i, j] = Math.Min(
                    Math.Min(d[i - 1, j] + 1, d[i, j - 1] + 1),
                    d[i - 1, j - 1] + cost);
            }
        }

        return d[m, n];
    }

    private async Task RecordCredibilityBreachViolation(
        LedgerFinalityTransaction transaction,
        NarrativeLock newNarrative,
        NarrativeLock firstNarrative)
    {
        var violation = new LedgerViolationEvent
        {
            TransactionId = transaction.Id,
            ViolationType = LedgerViolationType.NARRATIVE_DRIFT,
            ViolationCode = "CREDIBILITY-BREACH",
            Description = $"Bank {newNarrative.BankCode} provided contradictory narrative without explanation. " +
                         $"Original: '{firstNarrative.NarrativeText.Substring(0, Math.Min(100, firstNarrative.NarrativeText.Length))}...' " +
                         $"New: '{newNarrative.NarrativeText.Substring(0, Math.Min(100, newNarrative.NarrativeText.Length))}...' " +
                         $"Drift score: {newNarrative.DriftScore}",
            Severity = 4,
            ResponsibleBankCode = newNarrative.BankCode,
            HasTriggeredAutoEscalation = true,
            AutoEscalationTriggeredAt = DateTime.UtcNow,
            EscalationTierAtViolation = transaction.EscalationTier,
            EvidenceJson = System.Text.Json.JsonSerializer.Serialize(new
            {
                FirstNarrativeId = firstNarrative.Id,
                FirstNarrativeHash = firstNarrative.NarrativeHash,
                NewNarrativeId = newNarrative.Id,
                NewNarrativeHash = newNarrative.NarrativeHash,
                DriftScore = newNarrative.DriftScore
            }),
            RecordHash = ComputeHash($"{transaction.Id}|CREDIBILITY-BREACH|{DateTime.UtcNow:O}")
        };

        violation.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{violation.Id}|{violation.ViolationCode}|{violation.DetectedAt:O}");

        transaction.IsInViolation = true;
        transaction.ViolationType = LedgerViolationType.NARRATIVE_DRIFT;
        transaction.ViolationDetectedAt = DateTime.UtcNow;

        _dbContext.ViolationEvents.Add(violation);

        _logger.LogWarning(
            "CREDIBILITY_BREACH_EVENT triggered for transaction {TransactionId} from bank {BankCode}",
            transaction.Id, newNarrative.BankCode);
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public class NarrativeInput
{
    public required string BankCode { get; set; }
    public required string NarrativeText { get; set; }
    public required string NarrativeSource { get; set; } // EMAIL, API, PHONE, LETTER
    public string? NarrativeProvider { get; set; }
    public string? DeltaExplanation { get; set; } // Required for subsequent narratives
}
