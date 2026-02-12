using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;

namespace KoreNet.Sentinel.Services;

/// <summary>
/// Service for generating ops packs in Active mode.
/// Generates technical inquiry, ops evidence, compliance notice, executive brief, and regulatory readiness packs.
/// Language is neutral and regulator-safe.
/// </summary>
public class OpsPackGeneratorService : IOpsPackGeneratorService
{
    private readonly ILogger<OpsPackGeneratorService> _logger;
    private readonly IAnomalyRepository _anomalyRepository;
    private readonly IOpsPackRepository _opsPackRepository;
    private readonly ISentinelModeService _modeService;

    public OpsPackGeneratorService(
        ILogger<OpsPackGeneratorService> logger,
        IAnomalyRepository anomalyRepository,
        IOpsPackRepository opsPackRepository,
        ISentinelModeService modeService)
    {
        _logger = logger;
        _anomalyRepository = anomalyRepository;
        _opsPackRepository = opsPackRepository;
        _modeService = modeService;
    }

    public async Task<GenerateOpsPackResult> GenerateOpsPackAsync(
        GenerateOpsPackRequest request,
        CancellationToken ct = default)
    {
        var result = new GenerateOpsPackResult();

        try
        {
            if (!await _modeService.IsActionAllowedAsync("GENERATE_OPS_PACK", null, ct))
            {
                result.Success = false;
                result.ErrorCode = "ACTION_NOT_ALLOWED";
                result.ErrorMessage = "Ops pack generation is not allowed in current mode";
                return result;
            }

            _logger.LogInformation(
                "SENTINEL_OPS_PACK: Generating {PackType} pack for anomaly {AnomalyId}",
                request.PackType, request.AnomalyId);

            var opsPack = request.PackType switch
            {
                OpsPackType.TechnicalInquiry => await GenerateTechnicalInquiryPackAsync(request.AnomalyId, ct),
                OpsPackType.OpsEvidence => await GenerateOpsEvidencePackAsync(request.AnomalyId, ct),
                OpsPackType.ComplianceNotice => await GenerateComplianceNoticePackAsync(request.AnomalyId, ct),
                OpsPackType.ExecutiveBrief => await GenerateExecutiveBriefPackAsync(request.AnomalyId, ct),
                OpsPackType.RegulatoryReadiness => await GenerateRegulatoryReadinessPackAsync(request.AnomalyId, ct),
                _ => throw new ArgumentException($"Unknown pack type: {request.PackType}")
            };

            result.Success = true;
            result.OpsPack = opsPack;

            _logger.LogInformation(
                "SENTINEL_OPS_PACK: Generated pack {OpsPackId} for anomaly {AnomalyId}",
                opsPack.OpsPackId, request.AnomalyId);

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SENTINEL_OPS_PACK: Failed to generate pack for anomaly {AnomalyId}", request.AnomalyId);

            result.Success = false;
            result.ErrorCode = "PACK_GENERATION_FAILED";
            result.ErrorMessage = ex.Message;
            return result;
        }
    }

    public async Task<OpsPack> GenerateTechnicalInquiryPackAsync(string anomalyId, CancellationToken ct = default)
    {
        var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(anomalyId, ct)
            ?? throw new InvalidOperationException($"Anomaly {anomalyId} not found");

        var pack = CreateBasePack(anomaly, OpsPackType.TechnicalInquiry, 1);

        pack.Subject = $"Technical Inquiry: Transaction {anomaly.TransactionId}";
        pack.Summary = GenerateNeutralSummary(anomaly, "technical inquiry");

        pack.Sections = new List<OpsPackSection>
        {
            new OpsPackSection
            {
                Order = 1,
                Title = "Transaction Overview",
                SectionType = "OVERVIEW",
                Content = GenerateTransactionOverview(anomaly)
            },
            new OpsPackSection
            {
                Order = 2,
                Title = "Observed State",
                SectionType = "OBSERVATION",
                Content = GenerateObservedStateSection(anomaly)
            },
            new OpsPackSection
            {
                Order = 3,
                Title = "Expected State",
                SectionType = "EXPECTATION",
                Content = GenerateExpectedStateSection(anomaly)
            },
            new OpsPackSection
            {
                Order = 4,
                Title = "Timeline",
                SectionType = "TIMELINE",
                Content = GenerateTimelineSection(anomaly)
            },
            new OpsPackSection
            {
                Order = 5,
                Title = "Request for Information",
                SectionType = "REQUEST",
                Content = GenerateTechnicalInquiryRequest(anomaly)
            }
        };

        pack.Recommendations = new List<OpsPackRecommendation>
        {
            new OpsPackRecommendation
            {
                Priority = 1,
                Action = "Review transaction status in source system",
                Rationale = "Confirm current state matches expected progression"
            },
            new OpsPackRecommendation
            {
                Priority = 2,
                Action = "Verify posting status with operations team",
                Rationale = "Ensure no manual intervention is pending"
            }
        };

        pack.DetailedAnalysis = GenerateDetailedAnalysis(anomaly);
        pack.PackHash = ComputePackHash(pack);
        pack.PdfContent = GeneratePdfContent(pack);
        pack.JsonContent = GenerateJsonContent(pack);

        await _opsPackRepository.InsertOpsPackAsync(pack, ct);

        var updatedAnomaly = anomaly;
        updatedAnomaly.OpsPackId = pack.OpsPackId;
        updatedAnomaly.Status = AnomalyStatus.OpsPackGenerated;
        await _anomalyRepository.UpdateAnomalyAsync(updatedAnomaly, ct);

        return pack;
    }

    public async Task<OpsPack> GenerateOpsEvidencePackAsync(string anomalyId, CancellationToken ct = default)
    {
        var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(anomalyId, ct)
            ?? throw new InvalidOperationException($"Anomaly {anomalyId} not found");

        var pack = CreateBasePack(anomaly, OpsPackType.OpsEvidence, 2);

        pack.Subject = $"Operations Evidence Pack: Transaction {anomaly.TransactionId}";
        pack.Summary = GenerateNeutralSummary(anomaly, "operations evidence compilation");

        pack.Sections = new List<OpsPackSection>
        {
            new OpsPackSection
            {
                Order = 1,
                Title = "Executive Summary",
                SectionType = "SUMMARY",
                Content = GenerateExecutiveSummary(anomaly)
            },
            new OpsPackSection
            {
                Order = 2,
                Title = "Transaction Details",
                SectionType = "DETAILS",
                Content = GenerateTransactionDetails(anomaly)
            },
            new OpsPackSection
            {
                Order = 3,
                Title = "Evidence Compilation",
                SectionType = "EVIDENCE",
                Content = GenerateEvidenceCompilation(anomaly)
            },
            new OpsPackSection
            {
                Order = 4,
                Title = "Chronological Record",
                SectionType = "CHRONOLOGY",
                Content = GenerateChronologicalRecord(anomaly)
            },
            new OpsPackSection
            {
                Order = 5,
                Title = "Classification Request",
                SectionType = "CLASSIFICATION",
                Content = GenerateClassificationRequest(anomaly)
            }
        };

        pack.Recommendations = new List<OpsPackRecommendation>
        {
            new OpsPackRecommendation
            {
                Priority = 1,
                Action = "Classify transaction status",
                Rationale = "Required response: CONFIRMED_DELAY, COMPLIANCE_REVIEW, or UNEXPLAINED_NON_RESPONSE"
            },
            new OpsPackRecommendation
            {
                Priority = 2,
                Action = "Provide written position within SLA",
                Rationale = "Documentation required for audit trail"
            }
        };

        pack.DetailedAnalysis = GenerateDetailedAnalysis(anomaly);
        pack.PackHash = ComputePackHash(pack);
        pack.PdfContent = GeneratePdfContent(pack);
        pack.JsonContent = GenerateJsonContent(pack);

        await _opsPackRepository.InsertOpsPackAsync(pack, ct);

        return pack;
    }

    public async Task<OpsPack> GenerateComplianceNoticePackAsync(string anomalyId, CancellationToken ct = default)
    {
        var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(anomalyId, ct)
            ?? throw new InvalidOperationException($"Anomaly {anomalyId} not found");

        var pack = CreateBasePack(anomaly, OpsPackType.ComplianceNotice, 3);

        pack.Subject = $"Compliance Notice: Transaction {anomaly.TransactionId}";
        pack.Summary = GenerateNeutralSummary(anomaly, "compliance documentation");

        pack.Sections = new List<OpsPackSection>
        {
            new OpsPackSection
            {
                Order = 1,
                Title = "Notice Summary",
                SectionType = "NOTICE",
                Content = GenerateComplianceNoticeSummary(anomaly)
            },
            new OpsPackSection
            {
                Order = 2,
                Title = "Factual Record",
                SectionType = "FACTS",
                Content = GenerateFactualRecord(anomaly)
            },
            new OpsPackSection
            {
                Order = 3,
                Title = "Documentation Status",
                SectionType = "DOCUMENTATION",
                Content = GenerateDocumentationStatus(anomaly)
            },
            new OpsPackSection
            {
                Order = 4,
                Title = "Audit Trail",
                SectionType = "AUDIT",
                Content = GenerateAuditTrailSection(anomaly)
            },
            new OpsPackSection
            {
                Order = 5,
                Title = "Required Response",
                SectionType = "RESPONSE",
                Content = GenerateRequiredResponseSection(anomaly)
            }
        };

        pack.Recommendations = new List<OpsPackRecommendation>
        {
            new OpsPackRecommendation
            {
                Priority = 1,
                Action = "Provide written position",
                Rationale = "Formal response required for compliance record"
            }
        };

        pack.DetailedAnalysis = GenerateDetailedAnalysis(anomaly);
        pack.PackHash = ComputePackHash(pack);
        pack.PdfContent = GeneratePdfContent(pack);
        pack.JsonContent = GenerateJsonContent(pack);

        await _opsPackRepository.InsertOpsPackAsync(pack, ct);

        return pack;
    }

    public async Task<OpsPack> GenerateExecutiveBriefPackAsync(string anomalyId, CancellationToken ct = default)
    {
        var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(anomalyId, ct)
            ?? throw new InvalidOperationException($"Anomaly {anomalyId} not found");

        var pack = CreateBasePack(anomaly, OpsPackType.ExecutiveBrief, 4);

        pack.Subject = $"Executive Brief: Transaction {anomaly.TransactionId}";
        pack.Summary = GenerateNeutralSummary(anomaly, "executive briefing");

        pack.Sections = new List<OpsPackSection>
        {
            new OpsPackSection
            {
                Order = 1,
                Title = "Executive Summary",
                SectionType = "EXECUTIVE_SUMMARY",
                Content = GenerateExecutiveBriefSummary(anomaly)
            },
            new OpsPackSection
            {
                Order = 2,
                Title = "Situation Overview",
                SectionType = "SITUATION",
                Content = GenerateSituationOverview(anomaly)
            },
            new OpsPackSection
            {
                Order = 3,
                Title = "Escalation History",
                SectionType = "ESCALATION",
                Content = GenerateEscalationHistory(anomaly)
            },
            new OpsPackSection
            {
                Order = 4,
                Title = "Financial Impact",
                SectionType = "IMPACT",
                Content = GenerateFinancialImpact(anomaly)
            },
            new OpsPackSection
            {
                Order = 5,
                Title = "Recommended Actions",
                SectionType = "ACTIONS",
                Content = GenerateRecommendedActions(anomaly)
            }
        };

        pack.Recommendations = new List<OpsPackRecommendation>
        {
            new OpsPackRecommendation
            {
                Priority = 1,
                Action = "Executive intervention",
                Rationale = "Prolonged non-response requires executive attention"
            }
        };

        pack.DetailedAnalysis = GenerateDetailedAnalysis(anomaly);
        pack.PackHash = ComputePackHash(pack);
        pack.PdfContent = GeneratePdfContent(pack);
        pack.JsonContent = GenerateJsonContent(pack);

        await _opsPackRepository.InsertOpsPackAsync(pack, ct);

        return pack;
    }

    public async Task<OpsPack> GenerateRegulatoryReadinessPackAsync(string anomalyId, CancellationToken ct = default)
    {
        var anomaly = await _anomalyRepository.GetAnomalyByIdAsync(anomalyId, ct)
            ?? throw new InvalidOperationException($"Anomaly {anomalyId} not found");

        var pack = CreateBasePack(anomaly, OpsPackType.RegulatoryReadiness, 5);

        pack.Subject = $"Regulatory Readiness Pack: Transaction {anomaly.TransactionId}";
        pack.Summary = GenerateNeutralSummary(anomaly, "regulatory readiness preparation");

        pack.Sections = new List<OpsPackSection>
        {
            new OpsPackSection
            {
                Order = 1,
                Title = "Regulatory Summary",
                SectionType = "REGULATORY_SUMMARY",
                Content = GenerateRegulatorySummary(anomaly)
            },
            new OpsPackSection
            {
                Order = 2,
                Title = "Complete Factual Record",
                SectionType = "COMPLETE_FACTS",
                Content = GenerateCompleteFactualRecord(anomaly)
            },
            new OpsPackSection
            {
                Order = 3,
                Title = "Evidence Chain",
                SectionType = "EVIDENCE_CHAIN",
                Content = GenerateEvidenceChain(anomaly)
            },
            new OpsPackSection
            {
                Order = 4,
                Title = "Escalation Documentation",
                SectionType = "ESCALATION_DOCS",
                Content = GenerateEscalationDocumentation(anomaly)
            },
            new OpsPackSection
            {
                Order = 5,
                Title = "Submission Readiness",
                SectionType = "READINESS",
                Content = GenerateSubmissionReadiness(anomaly)
            }
        };

        pack.Recommendations = new List<OpsPackRecommendation>
        {
            new OpsPackRecommendation
            {
                Priority = 1,
                Action = "Human gate authorization required",
                Rationale = "Regulatory submission requires explicit authorization from designated actor"
            }
        };

        pack.DetailedAnalysis = GenerateDetailedAnalysis(anomaly);
        pack.PackHash = ComputePackHash(pack);
        pack.PdfContent = GeneratePdfContent(pack);
        pack.JsonContent = GenerateJsonContent(pack);

        await _opsPackRepository.InsertOpsPackAsync(pack, ct);

        return pack;
    }

    public async Task<OpsPack?> GetOpsPackAsync(string opsPackId, CancellationToken ct = default)
    {
        return await _opsPackRepository.GetOpsPackByIdAsync(opsPackId, ct);
    }

    public async Task<List<OpsPack>> GetOpsPacksForAnomalyAsync(string anomalyId, CancellationToken ct = default)
    {
        return await _opsPackRepository.GetOpsPacksForAnomalyAsync(anomalyId, ct);
    }

    private OpsPack CreateBasePack(DetectedAnomaly anomaly, OpsPackType packType, int escalationTier)
    {
        var opsPackId = GenerateOpsPackId();
        var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();

        return new OpsPack
        {
            OpsPackId = opsPackId,
            EpochId = anomaly.EpochId,
            PackType = packType,
            AnomalyId = anomaly.AnomalyId,
            TransactionId = anomaly.TransactionId,
            KoreId = anomaly.KoreId,
            GeneratedAtUtc = DateTime.UtcNow,
            GeneratedBy = "SENTINEL_ACTIVE_MODE",
            EscalationTier = escalationTier,
            LickSignature = lickTimestamp
        };
    }

    private string GenerateNeutralSummary(DetectedAnomaly anomaly, string context)
    {
        return $"This {context} document provides factual information regarding transaction {anomaly.TransactionId}. " +
               $"The document presents observed states and expected states without attribution of cause. " +
               $"All statements are based on system records and are provided for informational purposes.";
    }

    private string GenerateTransactionOverview(DetectedAnomaly anomaly)
    {
        return $"Transaction ID: {anomaly.TransactionId}\n" +
               $"Vault ID: {anomaly.VaultId}\n" +
               $"KoreID: {anomaly.KoreId ?? "Not assigned"}\n" +
               $"Detection Time: {anomaly.DetectedAtUtc:O}\n" +
               $"Anomaly Type: {anomaly.AnomalyType}\n" +
               $"Current Status: {anomaly.Status}";
    }

    private string GenerateObservedStateSection(DetectedAnomaly anomaly)
    {
        return $"Observed State: {anomaly.ActualState}\n" +
               $"Observed Value: {anomaly.ActualValue?.ToString("N2") ?? "N/A"} {anomaly.Currency}\n" +
               $"Description: {anomaly.Description}";
    }

    private string GenerateExpectedStateSection(DetectedAnomaly anomaly)
    {
        return $"Expected State: {anomaly.ExpectedState}\n" +
               $"Expected Value: {anomaly.ExpectedValue?.ToString("N2") ?? "N/A"} {anomaly.Currency}";
    }

    private string GenerateTimelineSection(DetectedAnomaly anomaly)
    {
        return $"Detection Time: {anomaly.DetectedAtUtc:O}\n" +
               $"Acknowledgment Time: {anomaly.AcknowledgedAtUtc?.ToString("O") ?? "Pending"}\n" +
               $"Resolution Time: {anomaly.ResolvedAtUtc?.ToString("O") ?? "Pending"}";
    }

    private string GenerateTechnicalInquiryRequest(DetectedAnomaly anomaly)
    {
        return "Request for Information:\n" +
               "1. Please confirm the current status of the referenced transaction.\n" +
               "2. Please provide any relevant system logs or records.\n" +
               "3. Please indicate expected resolution timeline if applicable.";
    }

    private string GenerateExecutiveSummary(DetectedAnomaly anomaly)
    {
        return $"This document summarizes the current state of transaction {anomaly.TransactionId}. " +
               $"An anomaly of type {anomaly.AnomalyType} was detected at {anomaly.DetectedAtUtc:O}. " +
               $"The transaction is currently at escalation tier {anomaly.EscalationTier}.";
    }

    private string GenerateTransactionDetails(DetectedAnomaly anomaly)
    {
        return GenerateTransactionOverview(anomaly);
    }

    private string GenerateEvidenceCompilation(DetectedAnomaly anomaly)
    {
        var sb = new StringBuilder();
        sb.AppendLine("Evidence Items:");
        foreach (var kvp in anomaly.Evidence)
        {
            sb.AppendLine($"- {kvp.Key}: {kvp.Value}");
        }
        return sb.ToString();
    }

    private string GenerateChronologicalRecord(DetectedAnomaly anomaly)
    {
        return GenerateTimelineSection(anomaly);
    }

    private string GenerateClassificationRequest(DetectedAnomaly anomaly)
    {
        return "Classification Request:\n" +
               "Please provide one of the following classifications:\n" +
               "- CONFIRMED_DELAY: Processing delay with expected resolution\n" +
               "- COMPLIANCE_REVIEW: Under compliance review\n" +
               "- UNEXPLAINED_NON_RESPONSE: Unable to provide classification";
    }

    private string GenerateComplianceNoticeSummary(DetectedAnomaly anomaly)
    {
        return $"This compliance notice documents the current state of transaction {anomaly.TransactionId}. " +
               $"This notice is provided for audit and compliance purposes.";
    }

    private string GenerateFactualRecord(DetectedAnomaly anomaly)
    {
        return GenerateTransactionOverview(anomaly) + "\n\n" + GenerateObservedStateSection(anomaly);
    }

    private string GenerateDocumentationStatus(DetectedAnomaly anomaly)
    {
        return $"Documentation Status:\n" +
               $"- Anomaly Record: Created\n" +
               $"- Evidence Captured: {(anomaly.Evidence.Count > 0 ? "Yes" : "Pending")}\n" +
               $"- Ops Pack Generated: {(!string.IsNullOrEmpty(anomaly.OpsPackId) ? "Yes" : "In Progress")}";
    }

    private string GenerateAuditTrailSection(DetectedAnomaly anomaly)
    {
        return $"Audit Trail:\n" +
               $"- Anomaly ID: {anomaly.AnomalyId}\n" +
               $"- Anomaly Hash: {anomaly.AnomalyHash}\n" +
               $"- LICK Timestamp: {anomaly.LickTimestamp}";
    }

    private string GenerateRequiredResponseSection(DetectedAnomaly anomaly)
    {
        return "A written response is required within the SLA period. " +
               "Please provide a formal position regarding this matter.";
    }

    private string GenerateExecutiveBriefSummary(DetectedAnomaly anomaly)
    {
        return $"Executive attention is requested for transaction {anomaly.TransactionId}. " +
               $"This matter has been escalated to tier {anomaly.EscalationTier} following standard escalation procedures.";
    }

    private string GenerateSituationOverview(DetectedAnomaly anomaly)
    {
        return GenerateTransactionOverview(anomaly);
    }

    private string GenerateEscalationHistory(DetectedAnomaly anomaly)
    {
        return $"Current Escalation Tier: {anomaly.EscalationTier}\n" +
               $"Escalation Path: Tier 0 -> Tier {anomaly.EscalationTier}";
    }

    private string GenerateFinancialImpact(DetectedAnomaly anomaly)
    {
        return $"Amount Involved: {anomaly.ExpectedValue?.ToString("N2") ?? "N/A"} {anomaly.Currency}";
    }

    private string GenerateRecommendedActions(DetectedAnomaly anomaly)
    {
        return "Recommended Actions:\n" +
               "1. Review escalation history\n" +
               "2. Engage with relevant parties\n" +
               "3. Determine appropriate resolution path";
    }

    private string GenerateRegulatorySummary(DetectedAnomaly anomaly)
    {
        return $"This regulatory readiness pack has been prepared for transaction {anomaly.TransactionId}. " +
               $"This pack is prepared for potential regulatory submission and requires human gate authorization.";
    }

    private string GenerateCompleteFactualRecord(DetectedAnomaly anomaly)
    {
        return GenerateFactualRecord(anomaly) + "\n\n" + GenerateEvidenceCompilation(anomaly);
    }

    private string GenerateEvidenceChain(DetectedAnomaly anomaly)
    {
        return $"Evidence Chain:\n" +
               $"- Anomaly Hash: {anomaly.AnomalyHash}\n" +
               $"- LICK Signature: {anomaly.LickSignature}\n" +
               $"- Evidence Bundle ID: {anomaly.EvidenceBundleId ?? "Pending"}";
    }

    private string GenerateEscalationDocumentation(DetectedAnomaly anomaly)
    {
        return GenerateEscalationHistory(anomaly);
    }

    private string GenerateSubmissionReadiness(DetectedAnomaly anomaly)
    {
        return "Submission Status: READY_FOR_AUTHORIZATION\n" +
               "Human Gate Required: Yes\n" +
               "Required Actor: bryan@korenet.cloud";
    }

    private string GenerateDetailedAnalysis(DetectedAnomaly anomaly)
    {
        return $"Detailed Analysis for Anomaly {anomaly.AnomalyId}\n\n" +
               $"Type: {anomaly.AnomalyType}\n" +
               $"Severity: {anomaly.Severity}\n" +
               $"Description: {anomaly.Description}\n\n" +
               $"This analysis is provided for informational purposes. " +
               $"All statements are factual observations without attribution of cause.";
    }

    private string GenerateOpsPackId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
        return $"OPS-{timestamp}-{random}";
    }

    private string ComputePackHash(OpsPack pack)
    {
        var data = $"{pack.OpsPackId}:{pack.AnomalyId}:{pack.PackType}:{pack.GeneratedAtUtc:O}:{pack.Subject}";
        using var sha256 = SHA256.Create();
        var bytes = Encoding.UTF8.GetBytes(data);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    private byte[] GeneratePdfContent(OpsPack pack)
    {
        var sb = new StringBuilder();
        sb.AppendLine("%PDF-1.4");
        sb.AppendLine($"% KoreNet Sentinel Ops Pack: {pack.OpsPackId}");
        sb.AppendLine($"% Generated: {pack.GeneratedAtUtc:O}");
        sb.AppendLine($"% Subject: {pack.Subject}");
        sb.AppendLine($"% Summary: {pack.Summary}");
        foreach (var section in pack.Sections)
        {
            sb.AppendLine($"% Section {section.Order}: {section.Title}");
            sb.AppendLine($"% {section.Content}");
        }
        return Encoding.UTF8.GetBytes(sb.ToString());
    }

    private byte[] GenerateJsonContent(OpsPack pack)
    {
        var json = JsonSerializer.Serialize(pack, new JsonSerializerOptions { WriteIndented = true });
        return Encoding.UTF8.GetBytes(json);
    }
}

/// <summary>
/// Repository interface for ops pack data.
/// </summary>
public interface IOpsPackRepository
{
    Task InsertOpsPackAsync(OpsPack pack, CancellationToken ct = default);
    Task<OpsPack?> GetOpsPackByIdAsync(string opsPackId, CancellationToken ct = default);
    Task<List<OpsPack>> GetOpsPacksForAnomalyAsync(string anomalyId, CancellationToken ct = default);
}
