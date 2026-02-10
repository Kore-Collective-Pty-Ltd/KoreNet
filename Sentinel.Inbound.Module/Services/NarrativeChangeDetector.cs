using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Data.Entities;
using Sentinel.Inbound.Module.Models;

namespace Sentinel.Inbound.Module.Services;

/// <summary>
/// Narrative Change Detector (Anti-Gaslight Engine)
/// Captures and analyzes narratives from bank ops, RM, compliance, and system notes.
/// Detects contradictions, denials after acknowledgement, scope shifts, and delay loops.
/// Uses SHA-256 hashing for immutable narrative tracking.
/// </summary>
public interface INarrativeChangeDetector
{
    Task<NarrativeAnalysisResult> CaptureNarrativeAsync(NarrativeEntry narrative);
    Task<NarrativeAnalysisResult> AnalyzeNarrativeAsync(long incidentId, string newText, string source);
    Task<List<SentinelNarrativeChangeEntity>> GetNarrativeChangesAsync(long incidentId);
    Task<int> GetContradictionCountAsync(long incidentId);
    bool ShouldTriggerImmediateEscalation(NarrativeAnalysisResult result);
}

public class NarrativeAnalysisResult
{
    public bool Success { get; set; }
    public long? NarrativeId { get; set; }
    public string? NarrativeGuid { get; set; }
    public bool ChangeDetected { get; set; }
    public string? ChangeType { get; set; }
    public double ConfidenceScore { get; set; }
    public string? LexicalDiff { get; set; }
    public List<string> DetectedPatterns { get; set; } = new();
    public bool TriggerEscalation { get; set; }
    public string? ErrorMessage { get; set; }
}

public class NarrativeChangeDetector : INarrativeChangeDetector
{
    private readonly ILogger<NarrativeChangeDetector> _logger;
    private readonly SentinelInboundDbContext _dbContext;

    private static readonly List<ContradictionPattern> ContradictionPatterns = new()
    {
        new("received", "not received", NarrativeChangeType.Contradiction, 0.95),
        new("received", "no record", NarrativeChangeType.Contradiction, 0.90),
        new("pending posting", "no record", NarrativeChangeType.Contradiction, 0.90),
        new("in compliance", "nothing on system", NarrativeChangeType.Contradiction, 0.85),
        new("funds received", "no funds", NarrativeChangeType.Contradiction, 0.95),
        new("confirmed", "not confirmed", NarrativeChangeType.Contradiction, 0.90),
        new("credited", "not credited", NarrativeChangeType.Contradiction, 0.95),
        new("posted", "not posted", NarrativeChangeType.Contradiction, 0.95),
        new("settled", "not settled", NarrativeChangeType.Contradiction, 0.95),
        new("acknowledged", "no acknowledgement", NarrativeChangeType.DenialAfterAcknowledge, 0.90),
        new("confirmed receipt", "deny receipt", NarrativeChangeType.DenialAfterAcknowledge, 0.95),
        new("we have the funds", "we don't have", NarrativeChangeType.DenialAfterAcknowledge, 0.95),
        new("processing", "never received", NarrativeChangeType.DenialAfterAcknowledge, 0.90),
        new("will post today", "will post tomorrow", NarrativeChangeType.DelayLoop, 0.70),
        new("will post tomorrow", "will post next week", NarrativeChangeType.DelayLoop, 0.75),
        new("checking with", "still checking", NarrativeChangeType.DelayLoop, 0.65),
        new("escalating", "still escalating", NarrativeChangeType.DelayLoop, 0.65),
        new("compliance issue", "operational issue", NarrativeChangeType.ScopeShift, 0.70),
        new("technical issue", "compliance issue", NarrativeChangeType.ScopeShift, 0.70),
        new("bank error", "customer error", NarrativeChangeType.ScopeShift, 0.80),
        new("our side", "your side", NarrativeChangeType.ScopeShift, 0.75),
    };

    private static readonly List<string> AcknowledgementIndicators = new()
    {
        "received", "confirmed", "acknowledged", "credited", "posted",
        "settled", "processed", "completed", "have the funds", "in our system"
    };

    private static readonly List<string> DenialIndicators = new()
    {
        "not received", "no record", "not found", "no funds", "not credited",
        "not posted", "not settled", "never received", "don't have", "no acknowledgement",
        "nothing on system", "no trace", "cannot locate", "not in our system"
    };

    public NarrativeChangeDetector(
        ILogger<NarrativeChangeDetector> logger,
        SentinelInboundDbContext dbContext)
    {
        _logger = logger;
        _dbContext = dbContext;
    }

    public async Task<NarrativeAnalysisResult> CaptureNarrativeAsync(NarrativeEntry narrative)
    {
        _logger.LogInformation(
            "Capturing narrative: IncidentId={IncidentId}, Source={Source}, Channel={Channel}",
            narrative.IncidentId, narrative.Source, narrative.Channel);

        try
        {
            var incident = await _dbContext.Incidents.FindAsync(narrative.IncidentId);
            if (incident == null)
            {
                return new NarrativeAnalysisResult
                {
                    Success = false,
                    ErrorMessage = $"Incident {narrative.IncidentId} not found"
                };
            }

            var normalizedText = NormalizeText(narrative.Text);
            var textHash = ComputeSha256Hash(normalizedText);

            var narrativeEntity = new SentinelInboundNarrativeEntity
            {
                NarrativeId = narrative.NarrativeId,
                IncidentId = narrative.IncidentId,
                KoreId = narrative.KoreId,
                Source = narrative.Source,
                ActorName = narrative.Actor.Name,
                ActorRole = narrative.Actor.Role,
                BankBrand = narrative.BankBrand,
                Channel = narrative.Channel,
                Text = narrative.Text,
                NormalizedText = normalizedText,
                TextHash = textHash,
                CapturedAtUtc = narrative.CapturedAtUtc
            };

            _dbContext.Narratives.Add(narrativeEntity);
            await _dbContext.SaveChangesAsync();

            var analysisResult = await AnalyzeAgainstPreviousNarrativesAsync(narrativeEntity);

            if (analysisResult.ChangeDetected)
            {
                incident.NarrativeChangeCount++;
                if (analysisResult.ChangeType == NarrativeChangeType.Contradiction ||
                    analysisResult.ChangeType == NarrativeChangeType.DenialAfterAcknowledge)
                {
                    incident.ContradictionCount++;
                }
                incident.UpdatedAtUtc = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync();
            }

            analysisResult.NarrativeId = narrativeEntity.Id;
            analysisResult.NarrativeGuid = narrativeEntity.NarrativeId;
            analysisResult.Success = true;

            return analysisResult;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to capture narrative for incident {IncidentId}", narrative.IncidentId);
            return new NarrativeAnalysisResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<NarrativeAnalysisResult> AnalyzeNarrativeAsync(long incidentId, string newText, string source)
    {
        var narrative = new NarrativeEntry
        {
            IncidentId = incidentId,
            Source = source,
            Text = newText,
            CapturedAtUtc = DateTime.UtcNow
        };

        var incident = await _dbContext.Incidents.FindAsync(incidentId);
        if (incident != null)
        {
            narrative.KoreId = incident.KoreId;
            narrative.BankBrand = incident.BankBrand;
        }

        return await CaptureNarrativeAsync(narrative);
    }

    public async Task<List<SentinelNarrativeChangeEntity>> GetNarrativeChangesAsync(long incidentId)
    {
        return await _dbContext.NarrativeChanges
            .Where(nc => nc.IncidentId == incidentId)
            .OrderByDescending(nc => nc.DetectedAtUtc)
            .ToListAsync();
    }

    public async Task<int> GetContradictionCountAsync(long incidentId)
    {
        return await _dbContext.NarrativeChanges
            .Where(nc => nc.IncidentId == incidentId &&
                        (nc.ChangeType == NarrativeChangeType.Contradiction ||
                         nc.ChangeType == NarrativeChangeType.DenialAfterAcknowledge))
            .CountAsync();
    }

    public bool ShouldTriggerImmediateEscalation(NarrativeAnalysisResult result)
    {
        if (!result.ChangeDetected) return false;

        var isHighSeverityChange = result.ChangeType == NarrativeChangeType.Contradiction ||
                                   result.ChangeType == NarrativeChangeType.DenialAfterAcknowledge;

        return isHighSeverityChange && result.ConfidenceScore >= 0.7;
    }

    private async Task<NarrativeAnalysisResult> AnalyzeAgainstPreviousNarrativesAsync(
        SentinelInboundNarrativeEntity currentNarrative)
    {
        var previousNarratives = await _dbContext.Narratives
            .Where(n => n.IncidentId == currentNarrative.IncidentId && n.Id != currentNarrative.Id)
            .OrderByDescending(n => n.CapturedAtUtc)
            .Take(10)
            .ToListAsync();

        if (!previousNarratives.Any())
        {
            return new NarrativeAnalysisResult
            {
                ChangeDetected = false,
                ConfidenceScore = 0
            };
        }

        var bestMatch = new NarrativeAnalysisResult
        {
            ChangeDetected = false,
            ConfidenceScore = 0
        };

        foreach (var previous in previousNarratives)
        {
            var analysis = AnalyzeNarrativePair(previous, currentNarrative);
            if (analysis.ChangeDetected && analysis.ConfidenceScore > bestMatch.ConfidenceScore)
            {
                bestMatch = analysis;

                var changeEntity = new SentinelNarrativeChangeEntity
                {
                    ChangeId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    IncidentId = currentNarrative.IncidentId,
                    PreviousNarrativeId = previous.Id,
                    CurrentNarrativeId = currentNarrative.Id,
                    ChangeType = analysis.ChangeType!,
                    ConfidenceScore = analysis.ConfidenceScore,
                    LexicalDiff = analysis.LexicalDiff,
                    DetectedPatternsJson = JsonSerializer.Serialize(analysis.DetectedPatterns),
                    TriggeredEscalation = ShouldTriggerImmediateEscalation(analysis),
                    DetectedAtUtc = DateTime.UtcNow
                };

                _dbContext.NarrativeChanges.Add(changeEntity);

                _logger.LogWarning(
                    "NARRATIVE CHANGE DETECTED: IncidentId={IncidentId}, Type={ChangeType}, " +
                    "Confidence={Confidence:P0}, TriggerEscalation={TriggerEscalation}",
                    currentNarrative.IncidentId, analysis.ChangeType,
                    analysis.ConfidenceScore, changeEntity.TriggeredEscalation);
            }
        }

        bestMatch.TriggerEscalation = ShouldTriggerImmediateEscalation(bestMatch);
        return bestMatch;
    }

    private NarrativeAnalysisResult AnalyzeNarrativePair(
        SentinelInboundNarrativeEntity previous,
        SentinelInboundNarrativeEntity current)
    {
        var result = new NarrativeAnalysisResult
        {
            ChangeDetected = false,
            ConfidenceScore = 0
        };

        if (previous.TextHash == current.TextHash)
        {
            return result;
        }

        var previousNormalized = previous.NormalizedText ?? NormalizeText(previous.Text);
        var currentNormalized = current.NormalizedText ?? NormalizeText(current.Text);

        var lexicalDiff = ComputeLexicalDiff(previousNormalized, currentNormalized);

        var patternMatches = DetectContradictionPatterns(previousNormalized, currentNormalized);

        if (patternMatches.Any())
        {
            var bestPattern = patternMatches.OrderByDescending(p => p.Confidence).First();
            result.ChangeDetected = true;
            result.ChangeType = bestPattern.ChangeType;
            result.ConfidenceScore = bestPattern.Confidence;
            result.DetectedPatterns = patternMatches.Select(p => $"{p.Pattern1} → {p.Pattern2}").ToList();
            result.LexicalDiff = lexicalDiff;
            return result;
        }

        var denialAfterAck = DetectDenialAfterAcknowledgement(previousNormalized, currentNormalized);
        if (denialAfterAck.Detected)
        {
            result.ChangeDetected = true;
            result.ChangeType = NarrativeChangeType.DenialAfterAcknowledge;
            result.ConfidenceScore = denialAfterAck.Confidence;
            result.DetectedPatterns = denialAfterAck.Patterns;
            result.LexicalDiff = lexicalDiff;
            return result;
        }

        var semanticSimilarity = ComputeSemanticSimilarity(previousNormalized, currentNormalized);
        if (semanticSimilarity < 0.5)
        {
            result.ChangeDetected = true;
            result.ChangeType = NarrativeChangeType.Rephrase;
            result.ConfidenceScore = 1.0 - semanticSimilarity;
            result.LexicalDiff = lexicalDiff;
        }

        return result;
    }

    private List<PatternMatch> DetectContradictionPatterns(string previous, string current)
    {
        var matches = new List<PatternMatch>();

        foreach (var pattern in ContradictionPatterns)
        {
            var previousHasFirst = previous.Contains(pattern.Pattern1, StringComparison.OrdinalIgnoreCase);
            var currentHasSecond = current.Contains(pattern.Pattern2, StringComparison.OrdinalIgnoreCase);

            if (previousHasFirst && currentHasSecond)
            {
                matches.Add(new PatternMatch
                {
                    Pattern1 = pattern.Pattern1,
                    Pattern2 = pattern.Pattern2,
                    ChangeType = pattern.ChangeType,
                    Confidence = pattern.BaseConfidence
                });
            }
        }

        return matches;
    }

    private (bool Detected, double Confidence, List<string> Patterns) DetectDenialAfterAcknowledgement(
        string previous, string current)
    {
        var previousAcknowledgements = AcknowledgementIndicators
            .Where(a => previous.Contains(a, StringComparison.OrdinalIgnoreCase))
            .ToList();

        var currentDenials = DenialIndicators
            .Where(d => current.Contains(d, StringComparison.OrdinalIgnoreCase))
            .ToList();

        if (previousAcknowledgements.Any() && currentDenials.Any())
        {
            var confidence = Math.Min(0.95, 0.7 + (previousAcknowledgements.Count * 0.05) + (currentDenials.Count * 0.05));
            var patterns = previousAcknowledgements
                .SelectMany(a => currentDenials.Select(d => $"'{a}' → '{d}'"))
                .ToList();

            return (true, confidence, patterns);
        }

        return (false, 0, new List<string>());
    }

    private static string NormalizeText(string text)
    {
        if (string.IsNullOrEmpty(text)) return string.Empty; // Production: empty string return

        var normalized = text.ToLowerInvariant();
        normalized = Regex.Replace(normalized, @"[^\w\s]", " ");
        normalized = Regex.Replace(normalized, @"\s+", " ");
        normalized = normalized.Trim();

        return normalized;
    }

    private static string ComputeLexicalDiff(string previous, string current)
    {
        var previousWords = previous.Split(' ', StringSplitOptions.RemoveEmptyEntries).ToHashSet();
        var currentWords = current.Split(' ', StringSplitOptions.RemoveEmptyEntries).ToHashSet();

        var added = currentWords.Except(previousWords).ToList();
        var removed = previousWords.Except(currentWords).ToList();

        var diff = new StringBuilder();
        if (removed.Any())
        {
            diff.Append($"Removed: [{string.Join(", ", removed.Take(10))}] ");
        }
        if (added.Any())
        {
            diff.Append($"Added: [{string.Join(", ", added.Take(10))}]");
        }

        return diff.ToString().Trim();
    }

    private static double ComputeSemanticSimilarity(string text1, string text2)
    {
        var words1 = text1.Split(' ', StringSplitOptions.RemoveEmptyEntries).ToHashSet();
        var words2 = text2.Split(' ', StringSplitOptions.RemoveEmptyEntries).ToHashSet();

        if (!words1.Any() || !words2.Any()) return 0;

        var intersection = words1.Intersect(words2).Count();
        var union = words1.Union(words2).Count();

        return (double)intersection / union;
    }

    private static string ComputeSha256Hash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private class ContradictionPattern
    {
        public string Pattern1 { get; }
        public string Pattern2 { get; }
        public string ChangeType { get; }
        public double BaseConfidence { get; }

        public ContradictionPattern(string pattern1, string pattern2, string changeType, double baseConfidence)
        {
            Pattern1 = pattern1;
            Pattern2 = pattern2;
            ChangeType = changeType;
            BaseConfidence = baseConfidence;
        }
    }

    private class PatternMatch
    {
        public string Pattern1 { get; set; } = string.Empty;
        public string Pattern2 { get; set; } = string.Empty;
        public string ChangeType { get; set; } = string.Empty;
        public double Confidence { get; set; }
    }
}
