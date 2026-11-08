using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Config;
using Fabric.Data.Data;
using Sentinel.Inbound.Module.Data.Entities;
using Sentinel.Inbound.Module.Models;

namespace Sentinel.Inbound.Module.Services;

/// <summary>
/// Bank-Based Escalation Router.
/// Routes escalations based on bank brand:
/// - FNB (First National Bank / FIRNZAJJ / ZAFN*): Primary Escalation to Muzi Mavaso (Head of Ops)
/// - ABSA (ABSA / ABSAZAJJ): Primary Escalation to Nick Swindler (Head of Forensics)
/// - Other: Default Ops + Compliance Distribution
/// 
/// All routing targets loaded from Key Vault (koreconfigsa).
/// 
/// HANDOVER: Verify escalation contacts for the 10 new banks are configured in
/// Key Vault (koreconfigsa) before production go-live. The following routing config
/// keys must be populated with real ops contacts:
///   - StandardBankPrimaryName / StandardBankPrimaryEmail
///   - NedbankPrimaryName / NedbankPrimaryEmail
///   - InvestecPrimaryName / InvestecPrimaryEmail
///   - HsbcPrimaryName / HsbcPrimaryEmail
///   - BarclaysPrimaryName / BarclaysPrimaryEmail
///   - WellsFargoPrimaryName / WellsFargoPrimaryEmail
///   - BoaPrimaryName / BoaPrimaryEmail
///   - BnpParibasPrimaryName / BnpParibasPrimaryEmail
///   - UbsPrimaryName / UbsPrimaryEmail
///   - IngPrimaryName / IngPrimaryEmail
///   - BniPrimaryName / BniPrimaryEmail (Mr. Abu Santosa, Director of Treasury and International Banking)
/// </summary>
public interface IBankEscalationRouter
{
    Task<RoutingTarget> GetRoutingTargetAsync(string bankBrand);
    Task<EscalationResult> EscalateAsync(long incidentId, int level, string triggerReason);
    Task<EscalationResult> EscalateForNarrativeContradictionAsync(long incidentId, NarrativeAnalysisResult analysisResult);
    Task<List<SentinelInboundEscalationEntity>> GetEscalationsAsync(long incidentId);
    Task<bool> AcknowledgeEscalationAsync(long escalationId, string acknowledgedBy);
}

public class EscalationResult
{
    public bool Success { get; set; }
    public long? EscalationId { get; set; }
    public string? EscalationGuid { get; set; }
    public int Level { get; set; }
    public string? RoutingTarget { get; set; }
    public List<string> NotificationChannels { get; set; } = new();
    public string? Status { get; set; }
    public bool RegulatorPackReady { get; set; }
    public string? ErrorMessage { get; set; }
}

public class BankEscalationRouter : IBankEscalationRouter
{
    private readonly ILogger<BankEscalationRouter> _logger;
    private readonly FabricDbContext _dbContext;
    private readonly ISentinelConfigService _configService;

    private const string L1EscalationMessageTemplate =
        "Settlement confirmed but funds not posted nor rejected within SLA. " +
        "Confirm ledger location: Incoming Payments Control Ledger / Suspense / " +
        "Compliance Holding / Memo. Provide legal basis if held.";

    private const string L2EscalationMessageTemplate =
        "ESCALATION L2: Incident remains unresolved after L1 escalation. " +
        "Regulator briefing pack has been prepared. Immediate action required.";

    private const string NarrativeContradictionMessageTemplate =
        "IMMEDIATE ESCALATION: Narrative contradiction detected with high confidence. " +
        "Previous statement contradicts current statement. Evidence preserved. " +
        "Regulator briefing pack has been prepared.";

    public BankEscalationRouter(
        ILogger<BankEscalationRouter> logger,
        FabricDbContext dbContext,
        ISentinelConfigService configService)
    {
        _logger = logger;
        _dbContext = dbContext;
        _configService = configService;
    }

    public async Task<RoutingTarget> GetRoutingTargetAsync(string bankBrand)
    {
        var config = await _configService.LoadConfigAsync();

        return bankBrand.ToUpperInvariant() switch
        {
            "FNB" => new RoutingTarget
            {
                BankBrand = BankBrand.Fnb,
                PrimaryName = config.Routing.FnbPrimaryName,
                PrimaryEmail = config.Routing.FnbPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "ABSA" => new RoutingTarget
            {
                BankBrand = BankBrand.Absa,
                PrimaryName = config.Routing.AbsaPrimaryName,
                PrimaryEmail = config.Routing.AbsaPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "STANDARD_BANK" => new RoutingTarget
            {
                BankBrand = BankBrand.StandardBank,
                PrimaryName = config.Routing.StandardBankPrimaryName,
                PrimaryEmail = config.Routing.StandardBankPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "NEDBANK" => new RoutingTarget
            {
                BankBrand = BankBrand.Nedbank,
                PrimaryName = config.Routing.NedbankPrimaryName,
                PrimaryEmail = config.Routing.NedbankPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "CAPITEC" => new RoutingTarget
            {
                BankBrand = BankBrand.Capitec,
                PrimaryName = config.Routing.CapitecPrimaryName,
                PrimaryEmail = config.Routing.CapitecPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "INVESTEC" => new RoutingTarget
            {
                BankBrand = BankBrand.Investec,
                PrimaryName = config.Routing.InvestecPrimaryName,
                PrimaryEmail = config.Routing.InvestecPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "HSBC" => new RoutingTarget
            {
                BankBrand = BankBrand.Hsbc,
                PrimaryName = config.Routing.HsbcPrimaryName,
                PrimaryEmail = config.Routing.HsbcPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "BARCLAYS" => new RoutingTarget
            {
                BankBrand = BankBrand.Barclays,
                PrimaryName = config.Routing.BarclaysPrimaryName,
                PrimaryEmail = config.Routing.BarclaysPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "WELLS_FARGO" => new RoutingTarget
            {
                BankBrand = BankBrand.WellsFargo,
                PrimaryName = config.Routing.WellsFargoPrimaryName,
                PrimaryEmail = config.Routing.WellsFargoPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "BOA" => new RoutingTarget
            {
                BankBrand = BankBrand.BankOfAmerica,
                PrimaryName = config.Routing.BoaPrimaryName,
                PrimaryEmail = config.Routing.BoaPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "BNP_PARIBAS" => new RoutingTarget
            {
                BankBrand = BankBrand.BnpParibas,
                PrimaryName = config.Routing.BnpParibasPrimaryName,
                PrimaryEmail = config.Routing.BnpParibasPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "UBS" => new RoutingTarget
            {
                BankBrand = BankBrand.Ubs,
                PrimaryName = config.Routing.UbsPrimaryName,
                PrimaryEmail = config.Routing.UbsPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "ING" => new RoutingTarget
            {
                BankBrand = BankBrand.Ing,
                PrimaryName = config.Routing.IngPrimaryName,
                PrimaryEmail = config.Routing.IngPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "DEUTSCHE" => new RoutingTarget
            {
                BankBrand = BankBrand.Deutsche,
                PrimaryName = config.Routing.DeutschePrimaryName,
                PrimaryEmail = config.Routing.DeutschePrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "ABN_AMRO" => new RoutingTarget
            {
                BankBrand = BankBrand.AbnAmro,
                PrimaryName = config.Routing.AbnAmroPrimaryName,
                PrimaryEmail = config.Routing.AbnAmroPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "JPM" => new RoutingTarget
            {
                BankBrand = BankBrand.Jpm,
                PrimaryName = config.Routing.JpmPrimaryName,
                PrimaryEmail = config.Routing.JpmPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "CITI" => new RoutingTarget
            {
                BankBrand = BankBrand.Citi,
                PrimaryName = config.Routing.CitiPrimaryName,
                PrimaryEmail = config.Routing.CitiPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            "BNI" => new RoutingTarget
            {
                BankBrand = BankBrand.Bni,
                PrimaryName = config.Routing.BniPrimaryName,
                PrimaryEmail = config.Routing.BniPrimaryEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            },
            _ => new RoutingTarget
            {
                BankBrand = BankBrand.Other,
                PrimaryName = "Default Operations",
                PrimaryEmail = config.Routing.DefaultOpsEmail,
                DefaultOpsEmail = config.Routing.DefaultOpsEmail,
                DefaultComplianceEmail = config.Routing.DefaultComplianceEmail
            }
        };
    }

    public async Task<EscalationResult> EscalateAsync(long incidentId, int level, string triggerReason)
    {
        _logger.LogInformation(
            "Escalating incident: IncidentId={IncidentId}, Level={Level}, Trigger={Trigger}",
            incidentId, level, triggerReason);

        try
        {
            var incident = await _dbContext.SentinelInboundIncidents
                .Include(i => i.Escalations)
                .FirstOrDefaultAsync(i => i.Id == incidentId);

            if (incident == null)
            {
                return new EscalationResult
                {
                    Success = false,
                    ErrorMessage = $"Incident {incidentId} not found"
                };
            }

            var existingEscalation = incident.Escalations
                .FirstOrDefault(e => e.Level == level && e.Status != "ACKNOWLEDGED");

            if (existingEscalation != null)
            {
                _logger.LogWarning(
                    "Escalation already exists for incident {IncidentId} at level {Level}",
                    incidentId, level);

                return new EscalationResult
                {
                    Success = true,
                    EscalationId = existingEscalation.Id,
                    EscalationGuid = existingEscalation.EscalationId,
                    Level = level,
                    Status = existingEscalation.Status
                };
            }

            var routingTarget = await GetRoutingTargetAsync(incident.BankBrand);
            var notificationChannels = BuildNotificationChannels(level, routingTarget);
            var messageSubject = BuildMessageSubject(incident, level);
            var messageBody = BuildMessageBody(incident, level, triggerReason);

            var escalation = new SentinelInboundEscalationEntity
            {
                EscalationId = Guid.NewGuid().ToString(),
                IncidentId = incidentId,
                Level = level,
                TriggerReason = triggerReason,
                RoutingTarget = routingTarget.PrimaryName,
                NotificationChannelsJson = JsonSerializer.Serialize(notificationChannels),
                MessageSubject = messageSubject,
                MessageBody = messageBody,
                Status = "PENDING",
                CreatedAtUtc = DateTime.UtcNow
            };

            _dbContext.SentinelInboundEscalations.Add(escalation);

            var previousStatus = incident.Status;
            incident.EscalationLevel = level;
            incident.Status = level switch
            {
                1 => IncidentStatus.L1Escalated,
                2 => IncidentStatus.L2Escalated,
                _ => incident.Status
            };

            if (level >= 2)
            {
                incident.RegulatorPackReady = true;
            }

            incident.UpdatedAtUtc = DateTime.UtcNow;

            var transition = new SentinelInboundTransitionEntity
            {
                IncidentId = incidentId,
                FromStatus = previousStatus,
                ToStatus = incident.Status,
                Trigger = $"ESCALATION_L{level}",
                TriggeredBy = "SYSTEM",
                Notes = triggerReason,
                DataHash = ComputeTransitionHash(incident, $"ESCALATION_L{level}"),
                TransitionedAtUtc = DateTime.UtcNow
            };

            _dbContext.SentinelInboundTransitions.Add(transition);

            var evidence = CreateEscalationEvidence(incident, escalation);
            _dbContext.SentinelInboundEvidence.Add(evidence);

            await _dbContext.SaveChangesAsync();

            _logger.LogWarning(
                "ESCALATION CREATED: IncidentId={IncidentId}, Level={Level}, " +
                "Target={Target}, RegulatorPackReady={RegulatorPackReady}",
                incidentId, level, routingTarget.PrimaryName, incident.RegulatorPackReady);

            return new EscalationResult
            {
                Success = true,
                EscalationId = escalation.Id,
                EscalationGuid = escalation.EscalationId,
                Level = level,
                RoutingTarget = routingTarget.PrimaryName,
                NotificationChannels = notificationChannels,
                Status = escalation.Status,
                RegulatorPackReady = incident.RegulatorPackReady
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to escalate incident {IncidentId}", incidentId);
            throw;
        }
    }

    public async Task<EscalationResult> EscalateForNarrativeContradictionAsync(
        long incidentId,
        NarrativeAnalysisResult analysisResult)
    {
        _logger.LogWarning(
            "Escalating for narrative contradiction: IncidentId={IncidentId}, " +
            "ChangeType={ChangeType}, Confidence={Confidence:P0}",
            incidentId, analysisResult.ChangeType, analysisResult.ConfidenceScore);

        var triggerReason = $"Narrative {analysisResult.ChangeType} detected with " +
                           $"{analysisResult.ConfidenceScore:P0} confidence. " +
                           $"Patterns: {string.Join(", ", analysisResult.DetectedPatterns)}";

        var result = await EscalateAsync(incidentId, 2, triggerReason);

        if (result.Success)
        {
            var incident = await _dbContext.SentinelInboundIncidents.FindAsync(incidentId);
            if (incident != null)
            {
                incident.RegulatorPackReady = true;
                incident.Status = IncidentStatus.RegulatorPackReady;
                incident.UpdatedAtUtc = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync();

                result.RegulatorPackReady = true;
            }
        }

        return result;
    }

    public async Task<List<SentinelInboundEscalationEntity>> GetEscalationsAsync(long incidentId)
    {
        return await _dbContext.SentinelInboundEscalations
            .Where(e => e.IncidentId == incidentId)
            .OrderByDescending(e => e.CreatedAtUtc)
            .ToListAsync();
    }

    public async Task<bool> AcknowledgeEscalationAsync(long escalationId, string acknowledgedBy)
    {
        var escalation = await _dbContext.SentinelInboundEscalations.FindAsync(escalationId);
        if (escalation == null)
        {
            return false;
        }

        escalation.Status = "ACKNOWLEDGED";
        escalation.AcknowledgedAtUtc = DateTime.UtcNow;
        escalation.AcknowledgedBy = acknowledgedBy;

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Escalation acknowledged: EscalationId={EscalationId}, AcknowledgedBy={AcknowledgedBy}",
            escalationId, acknowledgedBy);

        return true;
    }

    private List<string> BuildNotificationChannels(int level, RoutingTarget target)
    {
        var channels = new List<string>();

        if (!string.IsNullOrEmpty(target.PrimaryEmail))
        {
            channels.Add($"EMAIL:{target.PrimaryEmail}");
        }

        if (!string.IsNullOrEmpty(target.DefaultOpsEmail))
        {
            channels.Add($"EMAIL:{target.DefaultOpsEmail}");
        }

        if (level >= 2 && !string.IsNullOrEmpty(target.DefaultComplianceEmail))
        {
            channels.Add($"EMAIL:{target.DefaultComplianceEmail}");
        }

        channels.Add("TEAMS:SENTINEL_ALERTS");

        return channels;
    }

    private string BuildMessageSubject(SentinelInboundIncidentEntity incident, int level)
    {
        return $"[SENTINEL L{level}] Non-Posted Inbound Funds - {incident.BankBrand} - {incident.KoreId}";
    }

    private string BuildMessageBody(SentinelInboundIncidentEntity incident, int level, string triggerReason)
    {
        var template = level switch
        {
            1 => L1EscalationMessageTemplate,
            2 => L2EscalationMessageTemplate,
            _ => L1EscalationMessageTemplate
        };

        var body = new StringBuilder();
        body.AppendLine("=== SENTINEL ESCALATION ===");
        body.AppendLine();
        body.AppendLine($"Level: L{level}");
        body.AppendLine($"Incident ID: {incident.IncidentId}");
        body.AppendLine($"KoreID: {incident.KoreId}");
        body.AppendLine($"UETR: {incident.Uetr ?? "N/A"}");
        body.AppendLine($"TRN: {incident.Trn ?? "N/A"}");
        body.AppendLine();
        body.AppendLine($"Amount: {incident.Currency} {incident.Amount:N2}");
        body.AppendLine($"Beneficiary: {incident.BeneficiaryName}");
        body.AppendLine($"Bank: {incident.BankBrand}");
        body.AppendLine();
        body.AppendLine("=== TIMELINE ===");
        body.AppendLine($"Settlement Confirmed: {incident.SettlementConfirmedAtUtc?.ToString("O") ?? "N/A"}");
        body.AppendLine($"Armed At: {incident.ArmedAtUtc?.ToString("O") ?? "N/A"}");
        body.AppendLine($"SLA Due: {incident.SlaDueAtUtc?.ToString("O") ?? "N/A"}");
        body.AppendLine($"Violation Detected: {incident.ViolationDetectedAtUtc?.ToString("O") ?? "N/A"}");
        body.AppendLine();
        body.AppendLine("=== STATUS ===");
        body.AppendLine($"Ledger Posted: {incident.LedgerPosted}");
        body.AppendLine($"Reject Returned: {incident.RejectReturned}");
        body.AppendLine($"Freeze Notice Served: {incident.FreezeNoticeServed}");
        body.AppendLine();
        body.AppendLine("=== TRIGGER ===");
        body.AppendLine(triggerReason);
        body.AppendLine();
        body.AppendLine("=== ACTION REQUIRED ===");
        body.AppendLine(template);
        body.AppendLine();
        body.AppendLine("---");
        body.AppendLine("KoreNet Sentinel - Automated Escalation System");

        return body.ToString();
    }

    private SentinelInboundEvidenceEntity CreateEscalationEvidence(
        SentinelInboundIncidentEntity incident,
        SentinelInboundEscalationEntity escalation)
    {
        var content = $"ESCALATION|{incident.Id}|{escalation.Level}|" +
                      $"{escalation.TriggerReason}|{escalation.RoutingTarget}|{DateTime.UtcNow:O}";

        var contentHash = ComputeSha256Hash(content);
        var previousHash = GetLastEvidenceHash(incident.Id);

        return new SentinelInboundEvidenceEntity
        {
            EvidenceId = Guid.NewGuid().ToString(),
            IncidentId = incident.Id,
            EvidenceType = $"ESCALATION_L{escalation.Level}",
            Description = $"Escalation L{escalation.Level}: {escalation.TriggerReason}",
            ContentHash = contentHash,
            PreviousHash = previousHash,
            ChainPosition = GetNextChainPosition(incident.Id),
            CollectedAtUtc = DateTime.UtcNow,
            CollectedBy = "SYSTEM"
        };
    }

    private string? GetLastEvidenceHash(long incidentId)
    {
        var lastEvidence = _dbContext.SentinelInboundEvidence
            .Where(e => e.IncidentId == incidentId)
            .OrderByDescending(e => e.ChainPosition)
            .FirstOrDefault();

        return lastEvidence?.ContentHash;
    }

    private int GetNextChainPosition(long incidentId)
    {
        var maxPosition = _dbContext.SentinelInboundEvidence
            .Where(e => e.IncidentId == incidentId)
            .Max(e => (int?)e.ChainPosition) ?? 0;

        return maxPosition + 1;
    }

    private static string ComputeTransitionHash(SentinelInboundIncidentEntity incident, string trigger)
    {
        var data = $"{incident.Id}|{incident.Status}|{trigger}|{DateTime.UtcNow:O}";
        return ComputeSha256Hash(data);
    }

    private static string ComputeSha256Hash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
