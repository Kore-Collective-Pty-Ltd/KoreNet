using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Durable projection of a Q.U.E.S.T. training attestation. The KoreChain
/// decision log remains the cryptographic authority for each attestation's
/// hash/signature; this row is the queryable source of truth for coverage
/// so attestations written by parallel candidate sessions are visible
/// across replicas and restarts.
/// One row per (CandidateOperatorId, ScenarioId) — re-certification
/// overwrites the prior record.
/// </summary>
[Table("QuestTrainingAttestations")]
public class QuestTrainingAttestationEntity
{
    [Required][MaxLength(256)]
    public string CandidateOperatorId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string ScenarioId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string ShadowCampaignId { get; set; } = string.Empty;

    /// <summary>TrainingResult enum name (Passed / Failed / Incomplete).</summary>
    [Required][MaxLength(32)]
    public string Result { get; set; } = string.Empty;

    /// <summary>JSON array of the doctrine assertions exercised.</summary>
    [Required]
    public string AssertionsJson { get; set; } = "[]";

    public DateTime ExecutedAtUtc { get; set; }
    public DateTime ValidUntilUtc { get; set; }

    [MaxLength(2000)]
    public string? FailureReason { get; set; }

    /// <summary>Chain signature "{AnchorHash}:{TxId}" — null only for unanchored test rows.</summary>
    [MaxLength(256)]
    public string? Signature { get; set; }

    public DateTime AnchoredAtUtc { get; set; } = DateTime.UtcNow;
}
