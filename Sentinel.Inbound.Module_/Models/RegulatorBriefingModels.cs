using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;
using System.Security.Cryptography;

namespace Sentinel.Inbound.Module.Models;

/// <summary>
/// Regulator briefing structure for per-bank generation.
/// </summary>
public class RegulatorBriefing
{
    [JsonPropertyName("briefingId")]
    public string BriefingId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("generatedAtUtc")]
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("identification")]
    public BriefingIdentification Identification { get; set; } = new();

    [JsonPropertyName("factualTimeline")]
    public List<TimelineEvent> FactualTimeline { get; set; } = new();

    [JsonPropertyName("breachConditionDescription")]
    public string BreachConditionDescription { get; set; } = string.Empty;

    [JsonPropertyName("ledgerClassification")]
    public LedgerClassification LedgerClassification { get; set; } = new();

    [JsonPropertyName("narrativeIntegrityFindings")]
    public NarrativeIntegrityFindings? NarrativeIntegrityFindings { get; set; }

    [JsonPropertyName("currentStatus")]
    public string CurrentStatus { get; set; } = string.Empty;

    /// <summary>
    /// W6 settlement-truth reporting: highest canonical evidence class
    /// recorded for this payment (TRANSPORT_ACK / RAIL_SETTLEMENT /
    /// DESTINATION_POSTING / BENEFICIARY_CREDIT / END_TO_END), or
    /// PENDING_EVIDENCE / UNVERIFIED. Signal-reported settlement/ledger
    /// flags are caller claims — they are never promoted to canonical
    /// beneficiary credit or end-to-end completion.
    /// </summary>
    [JsonPropertyName("canonicalEvidenceClass")]
    public string CanonicalEvidenceClass { get; set; } = "PENDING_EVIDENCE";

    [JsonPropertyName("beneficiaryCreditVerified")]
    public bool BeneficiaryCreditVerified { get; set; }

    [JsonPropertyName("endToEndVerified")]
    public bool EndToEndVerified { get; set; }

    [JsonPropertyName("settlementTruthNote")]
    public string SettlementTruthNote { get; set; } = string.Empty;

    [JsonPropertyName("evidenceIntegrity")]
    public EvidenceIntegrity EvidenceIntegrity { get; set; } = new();
}

public class BriefingIdentification
{
    [JsonPropertyName("bank")]
    public string Bank { get; set; } = string.Empty;

    [JsonPropertyName("regulator")]
    public string Regulator { get; set; } = string.Empty;

    [JsonPropertyName("frameworks")]
    public string Frameworks { get; set; } = string.Empty;

    [JsonPropertyName("incidentId")]
    public long IncidentId { get; set; }

    [JsonPropertyName("koreId")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("uetr")]
    public string? Uetr { get; set; }

    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    [JsonPropertyName("beneficiaryLegalName")]
    public string? BeneficiaryLegalName { get; set; }
}

public class TimelineEvent
{
    [JsonPropertyName("timestampUtc")]
    public DateTime TimestampUtc { get; set; }

    [JsonPropertyName("event")]
    public string Event { get; set; } = string.Empty;

    [JsonPropertyName("source")]
    public string Source { get; set; } = string.Empty;
}

public class LedgerClassification
{
    [JsonPropertyName("suspectedLocations")]
    public List<SuspectedLedgerLocation> SuspectedLocations { get; set; } = new();

    [JsonPropertyName("basis")]
    public string Basis { get; set; } = string.Empty;
}

public class SuspectedLedgerLocation
{
    [JsonPropertyName("ledgerType")]
    public string LedgerType { get; set; } = string.Empty;

    [JsonPropertyName("confidenceScore")]
    public double ConfidenceScore { get; set; }
}

public class NarrativeIntegrityFindings
{
    [JsonPropertyName("totalNarrativeChanges")]
    public int TotalNarrativeChanges { get; set; }

    [JsonPropertyName("contradictionsDetected")]
    public int ContradictionsDetected { get; set; }

    [JsonPropertyName("examples")]
    public List<NarrativeContradictionExample> Examples { get; set; } = new();
}

public class NarrativeContradictionExample
{
    [JsonPropertyName("timestampA")]
    public DateTime TimestampA { get; set; }

    [JsonPropertyName("statementA")]
    public string StatementA { get; set; } = string.Empty;

    [JsonPropertyName("timestampB")]
    public DateTime TimestampB { get; set; }

    [JsonPropertyName("statementB")]
    public string StatementB { get; set; } = string.Empty;

    [JsonPropertyName("classification")]
    public string Classification { get; set; } = string.Empty;

    [JsonPropertyName("confidenceScore")]
    public double ConfidenceScore { get; set; }
}

public class EvidenceIntegrity
{
    [JsonPropertyName("totalEvidenceItems")]
    public int TotalEvidenceItems { get; set; }

    [JsonPropertyName("hashAlgorithm")]
    public string HashAlgorithm { get; set; } = "SHA-256";

    [JsonPropertyName("evidenceChainHeadHash")]
    public string EvidenceChainHeadHash { get; set; } = string.Empty;

    [JsonPropertyName("integrityStatement")]
    public string IntegrityStatement { get; set; } =
        "All events, narratives, and escalations are time-stamped, hashed, and preserved without modification.";
}

/// <summary>
/// Submission kit metadata.
/// </summary>
public class SubmissionKitMetadata
{
    [JsonPropertyName("incidentId")]
    public long IncidentId { get; set; }

    [JsonPropertyName("bankBrand")]
    public string BankBrand { get; set; } = string.Empty;

    [JsonPropertyName("regulatorName")]
    public string RegulatorName { get; set; } = string.Empty;

    [JsonPropertyName("submissionMode")]
    public string SubmissionMode { get; set; } = string.Empty;

    [JsonPropertyName("preparedAtUtc")]
    public DateTime PreparedAtUtc { get; set; }

    [JsonPropertyName("requiresHumanAck")]
    public bool RequiresHumanAck { get; set; }

    [JsonPropertyName("attachments")]
    public List<SubmissionAttachment> Attachments { get; set; } = new();
}

public class SubmissionAttachment
{
    [JsonPropertyName("fileName")]
    public string FileName { get; set; } = string.Empty;

    [JsonPropertyName("contentType")]
    public string ContentType { get; set; } = string.Empty;

    [JsonPropertyName("sha256")]
    public string Sha256 { get; set; } = string.Empty;

    [JsonPropertyName("blobUri")]
    public string? BlobUri { get; set; }
}

/// <summary>
/// Hash manifest for submission kit.
/// </summary>
public class HashManifest
{
    [JsonPropertyName("manifestId")]
    public string ManifestId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("generatedAtUtc")]
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("chainHeadHash")]
    public string ChainHeadHash { get; set; } = string.Empty;

    [JsonPropertyName("files")]
    public List<HashManifestEntry> Files { get; set; } = new();
}

public class HashManifestEntry
{
    [JsonPropertyName("fileName")]
    public string FileName { get; set; } = string.Empty;

    [JsonPropertyName("sha256")]
    public string Sha256 { get; set; } = string.Empty;

    [JsonPropertyName("generatedAtUtc")]
    public DateTime GeneratedAtUtc { get; set; }
}

/// <summary>
/// Evidence pack structure.
/// </summary>
public class EvidencePack
{
    [JsonPropertyName("packId")]
    public string PackId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("incidentId")]
    public long IncidentId { get; set; }

    [JsonPropertyName("koreId")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("generatedAtUtc")]
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("timeline")]
    public List<TimelineEvent> Timeline { get; set; } = new();

    [JsonPropertyName("slaClock")]
    public SlaClockInfo SlaClock { get; set; } = new();

    [JsonPropertyName("ledgerInference")]
    public LedgerClassification LedgerInference { get; set; } = new();

    [JsonPropertyName("escalations")]
    public List<EscalationInfo> Escalations { get; set; } = new();

    [JsonPropertyName("narrativeTimeline")]
    public List<NarrativeTimelineEntry> NarrativeTimeline { get; set; } = new();

    [JsonPropertyName("narrativeContradictionsCount")]
    public int NarrativeContradictionsCount { get; set; }

    [JsonPropertyName("hashChain")]
    public List<HashChainEntry> HashChain { get; set; } = new();

    [JsonPropertyName("chainHeadHash")]
    public string ChainHeadHash { get; set; } = string.Empty;

    /// <summary>W6: highest canonical evidence class for this payment, or PENDING_EVIDENCE/UNVERIFIED.</summary>
    [JsonPropertyName("canonicalEvidenceClass")]
    public string CanonicalEvidenceClass { get; set; } = "PENDING_EVIDENCE";

    [JsonPropertyName("beneficiaryCreditVerified")]
    public bool BeneficiaryCreditVerified { get; set; }

    [JsonPropertyName("endToEndVerified")]
    public bool EndToEndVerified { get; set; }

    [JsonPropertyName("settlementTruthNote")]
    public string SettlementTruthNote { get; set; } = string.Empty;
}

public class SlaClockInfo
{
    [JsonPropertyName("armedAtUtc")]
    public DateTime? ArmedAtUtc { get; set; }

    [JsonPropertyName("slaDueAtUtc")]
    public DateTime? SlaDueAtUtc { get; set; }

    [JsonPropertyName("slaMinutes")]
    public int? SlaMinutes { get; set; }

    [JsonPropertyName("slaBreached")]
    public bool SlaBreached { get; set; }

    [JsonPropertyName("breachedAtUtc")]
    public DateTime? BreachedAtUtc { get; set; }
}

public class EscalationInfo
{
    [JsonPropertyName("level")]
    public int Level { get; set; }

    [JsonPropertyName("triggerReason")]
    public string TriggerReason { get; set; } = string.Empty;

    [JsonPropertyName("escalatedAtUtc")]
    public DateTime EscalatedAtUtc { get; set; }

    [JsonPropertyName("routingTarget")]
    public string? RoutingTarget { get; set; }

    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;
}

public class NarrativeTimelineEntry
{
    [JsonPropertyName("capturedAtUtc")]
    public DateTime CapturedAtUtc { get; set; }

    [JsonPropertyName("source")]
    public string Source { get; set; } = string.Empty;

    [JsonPropertyName("channel")]
    public string Channel { get; set; } = string.Empty;

    [JsonPropertyName("actor")]
    public string? Actor { get; set; }

    [JsonPropertyName("textSummary")]
    public string TextSummary { get; set; } = string.Empty;

    [JsonPropertyName("textHash")]
    public string TextHash { get; set; } = string.Empty;

    [JsonPropertyName("changeDetected")]
    public bool ChangeDetected { get; set; }

    [JsonPropertyName("changeType")]
    public string? ChangeType { get; set; }
}

public class HashChainEntry
{
    [JsonPropertyName("position")]
    public int Position { get; set; }

    [JsonPropertyName("evidenceType")]
    public string EvidenceType { get; set; } = string.Empty;

    [JsonPropertyName("contentHash")]
    public string ContentHash { get; set; } = string.Empty;

    [JsonPropertyName("previousHash")]
    public string? PreviousHash { get; set; }

    [JsonPropertyName("collectedAtUtc")]
    public DateTime CollectedAtUtc { get; set; }
}

/// <summary>
/// Routing target information.
/// </summary>
public class RoutingTarget
{
    [JsonPropertyName("bankBrand")]
    public string BankBrand { get; set; } = string.Empty;

    [JsonPropertyName("primaryName")]
    public string PrimaryName { get; set; } = string.Empty;

    [JsonPropertyName("primaryEmail")]
    public string PrimaryEmail { get; set; } = string.Empty;

    [JsonPropertyName("defaultOpsEmail")]
    public string? DefaultOpsEmail { get; set; }

    [JsonPropertyName("defaultComplianceEmail")]
    public string? DefaultComplianceEmail { get; set; }
}

/// <summary>
/// Regulator target information.
/// </summary>
public class RegulatorTarget
{
    [JsonPropertyName("bankBrand")]
    public string BankBrand { get; set; } = string.Empty;

    [JsonPropertyName("regulatorName")]
    public string RegulatorName { get; set; } = string.Empty;

    [JsonPropertyName("frameworks")]
    public string Frameworks { get; set; } = string.Empty;

    [JsonPropertyName("emailTo")]
    public string? EmailTo { get; set; }

    [JsonPropertyName("emailCc")]
    public string? EmailCc { get; set; }

    [JsonPropertyName("webhookUrl")]
    public string? WebhookUrl { get; set; }

    [JsonPropertyName("ticketUrl")]
    public string? TicketUrl { get; set; }
}
