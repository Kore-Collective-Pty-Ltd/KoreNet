using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Sentinel.ForceClear.Domain.Models;

/// <summary>
/// Evidence record - append-only, tamper-evident record
/// </summary>
public class EvidenceRecord
{
    [JsonPropertyName("id")]
    public string Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("decisionId")]
    public string DecisionId { get; set; } = string.Empty;

    [JsonPropertyName("eventId")]
    public string EventId { get; set; } = string.Empty;

    [JsonPropertyName("evidenceType")]
    public string EvidenceType { get; set; } = string.Empty;

    [JsonPropertyName("contentType")]
    public string ContentType { get; set; } = "application/json";

    [JsonPropertyName("payloadHash")]
    public string PayloadHash { get; set; } = string.Empty;

    [JsonPropertyName("blobUri")]
    public string BlobUri { get; set; } = string.Empty;

    [JsonPropertyName("sequenceNumber")]
    public long SequenceNumber { get; set; }

    [JsonPropertyName("prevHash")]
    public string PrevHash { get; set; } = string.Empty;

    [JsonPropertyName("hash")]
    public string Hash { get; set; } = string.Empty;

    [JsonPropertyName("metadata")]
    public Dictionary<string, object> Metadata { get; set; } = new();

    [JsonPropertyName("correlationId")]
    public string CorrelationId { get; set; } = string.Empty;

    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("partitionKey")]
    public string PartitionKey => DecisionId;

    /// <summary>
    /// Serialize to canonical JSON (stable ordering for hashing)
    /// </summary>
    public string ToCanonicalJson()
    {
        var canonicalObject = new SortedDictionary<string, object>
        {
            ["id"] = Id,
            ["decisionId"] = DecisionId,
            ["eventId"] = EventId,
            ["evidenceType"] = EvidenceType,
            ["contentType"] = ContentType,
            ["payloadHash"] = PayloadHash,
            ["blobUri"] = BlobUri,
            ["sequenceNumber"] = SequenceNumber,
            ["prevHash"] = PrevHash,
            ["correlationId"] = CorrelationId,
            ["createdAt"] = CreatedAt.ToString("O")
        };

        var options = new JsonSerializerOptions
        {
            WriteIndented = false
        };
        return JsonSerializer.Serialize(canonicalObject, options);
    }

    /// <summary>
    /// Compute hash for this record (includes prevHash for chain integrity)
    /// </summary>
    public string ComputeHash()
    {
        var canonical = ToCanonicalJson();
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(canonical));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }

    /// <summary>
    /// Compute payload hash
    /// </summary>
    public static string ComputePayloadHash(byte[] payload)
    {
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(payload);
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }
}

/// <summary>
/// Merkle root record - hourly merkle roots for tamper evidence
/// </summary>
public class MerkleRootRecord
{
    [JsonPropertyName("id")]
    public string Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("periodStart")]
    public DateTime PeriodStart { get; set; }

    [JsonPropertyName("periodEnd")]
    public DateTime PeriodEnd { get; set; }

    [JsonPropertyName("merkleRoot")]
    public string MerkleRoot { get; set; } = string.Empty;

    [JsonPropertyName("evidenceCount")]
    public long EvidenceCount { get; set; }

    [JsonPropertyName("leafHashes")]
    public List<string> LeafHashes { get; set; } = new();

    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("partitionKey")]
    public string PartitionKey => PeriodStart.ToString("yyyy-MM-dd");
}

/// <summary>
/// Merkle tree builder for evidence records
/// </summary>
public static class MerkleTreeBuilder
{
    /// <summary>
    /// Build merkle root from a list of evidence hashes
    /// </summary>
    public static string BuildMerkleRoot(List<string> hashes)
    {
        if (hashes == null || hashes.Count == 0)
        {
            return string.Empty; // Production: empty string return
        }

        if (hashes.Count == 1)
        {
            return hashes[0];
        }

        var currentLevel = new List<string>(hashes);

        while (currentLevel.Count > 1)
        {
            var nextLevel = new List<string>();

            for (int i = 0; i < currentLevel.Count; i += 2)
            {
                if (i + 1 < currentLevel.Count)
                {
                    // Hash pair of nodes
                    var combined = currentLevel[i] + currentLevel[i + 1];
                    nextLevel.Add(ComputeHash(combined));
                }
                else
                {
                    // Odd node, promote to next level
                    nextLevel.Add(currentLevel[i]);
                }
            }

            currentLevel = nextLevel;
        }

        return currentLevel[0];
    }

    private static string ComputeHash(string input)
    {
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }
}

/// <summary>
/// Evidence package for regulator submission
/// </summary>
public class EvidencePackage
{
    [JsonPropertyName("packageId")]
    public string PackageId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("decisionId")]
    public string DecisionId { get; set; } = string.Empty;

    [JsonPropertyName("decision")]
    public Decision? Decision { get; set; }

    [JsonPropertyName("evidenceRecords")]
    public List<EvidenceRecord> EvidenceRecords { get; set; } = new();

    [JsonPropertyName("merkleRoot")]
    public string MerkleRoot { get; set; } = string.Empty;

    [JsonPropertyName("packageHash")]
    public string PackageHash { get; set; } = string.Empty;

    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Generate PDF-ready layout JSON
    /// </summary>
    public string GeneratePdfLayoutJson()
    {
        var decisionSummary = new Dictionary<string, object?>
        {
            ["decisionId"] = Decision?.Id,
            ["bankName"] = Decision?.BankName,
            ["accountNumber"] = Decision?.AccountNumber,
            ["classification"] = Decision?.Classification.ToString(),
            ["outcome"] = Decision?.Outcome.ToString(),
            ["fundStatus"] = Decision?.FundStatus.ToString(),
            ["triggeredRules"] = Decision?.TriggeredRules,
            ["requiredActions"] = Decision?.RequiredActions.Select(a => a.ToString()).ToList()
        };

        var evidenceChain = new Dictionary<string, object>
        {
            ["evidenceCount"] = EvidenceRecords.Count,
            ["merkleRoot"] = MerkleRoot,
            ["records"] = EvidenceRecords.Select(e => new Dictionary<string, object>
            {
                ["id"] = e.Id,
                ["type"] = e.EvidenceType,
                ["hash"] = e.Hash,
                ["prevHash"] = e.PrevHash,
                ["sequenceNumber"] = e.SequenceNumber,
                ["createdAt"] = e.CreatedAt.ToString("O")
            }).ToList()
        };

        var refusalRecord = Decision?.RefusalRecord != null ? new Dictionary<string, object?>
        {
            ["refusalId"] = Decision.RefusalRecord.RefusalId,
            ["decisionMaker"] = Decision.RefusalRecord.DecisionMaker,
            ["department"] = Decision.RefusalRecord.Department,
            ["legalBasisCitation"] = Decision.RefusalRecord.LegalBasisCitation,
            ["duration"] = Decision.RefusalRecord.Duration,
            ["scope"] = Decision.RefusalRecord.Scope,
            ["regulatoryEscalationReady"] = Decision.RefusalRecord.RegulatoryEscalationReady
        } : null;

        var sections = new List<Dictionary<string, object?>>
        {
            new() { ["title"] = "Decision Summary", ["content"] = decisionSummary },
            new() { ["title"] = "Evidence Chain", ["content"] = evidenceChain },
            new() { ["title"] = "Refusal Record", ["content"] = refusalRecord }
        };

        var layout = new Dictionary<string, object?>
        {
            ["title"] = "Sentinel Force Clear Evidence Package",
            ["subtitle"] = $"Decision ID: {DecisionId}",
            ["generatedAt"] = CreatedAt.ToString("O"),
            ["sections"] = sections,
            ["footer"] = new Dictionary<string, object>
            {
                ["packageHash"] = PackageHash,
                ["disclaimer"] = "This document is generated by Sentinel Force Clear system for regulatory submission."
            }
        };

        return JsonSerializer.Serialize(layout, new JsonSerializerOptions { WriteIndented = true });
    }
}
