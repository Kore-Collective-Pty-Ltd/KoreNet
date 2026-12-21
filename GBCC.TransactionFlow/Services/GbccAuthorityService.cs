using System.Collections.Concurrent;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// GBCC Authority - Per-bank automation overrides with risk classifications and SLA enforcement.
/// Monitors transaction timelines and escalates based on bank-specific SLA configurations.
/// </summary>
public interface IGbccAuthorityService
{
    Task<GbccPipelineResult> EnforceSlaAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<GbccBankProfile?> GetBankProfileAsync(string bankCode, CancellationToken ct = default);
    Task<List<GbccTransaction>> GetSlaBreachesAsync(CancellationToken ct = default);
    GbccEscalationAction DetermineEscalationAction(GbccBankProfile profile, int hoursElapsed);
}

public class GbccAuthorityService : IGbccAuthorityService
{
    private readonly ILogger<GbccAuthorityService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    private readonly ConcurrentDictionary<string, GbccBankProfile> _bankProfiles = new();
    private readonly ConcurrentDictionary<string, GbccTransaction> _slaBreaches = new();

    public GbccAuthorityService(
        ILogger<GbccAuthorityService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;

        InitializeBankProfiles();
    }

    public async Task<GbccPipelineResult> EnforceSlaAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("GBCC-AUTHORITY: Enforcing SLA for {TransactionId} (Bank: {BankCode})",
            transaction.TransactionId, transaction.ReceiverBankCode);

        var profile = await GetBankProfileAsync(transaction.ReceiverBankCode, ct);
        if (profile == null)
        {
            profile = await GetBankProfileAsync(transaction.SenderBankCode, ct);
        }

        if (profile == null)
        {
            _logger.LogWarning("GBCC-AUTHORITY: No bank profile for {BankCode}, using default SLA",
                transaction.ReceiverBankCode);
            return new GbccPipelineResult
            {
                Success = true,
                TransactionId = transaction.TransactionId,
                CurrentState = transaction.CurrentState,
                Layer = "GBCC-AUTHORITY",
                Message = "No specific bank profile - default SLA applied"
            };
        }

        // Calculate hours since creation
        var hoursElapsed = (int)(DateTime.UtcNow - transaction.CreatedAt).TotalHours;
        transaction.GbccRiskClass = profile.RiskClass;

        // Check SLA breach
        if (hoursElapsed > profile.SlaPostingMaxHours && transaction.CurrentState != TransactionState.SETTLED)
        {
            transaction.GbccSlaBreach = hoursElapsed - profile.SlaPostingMaxHours;
            var escalationAction = DetermineEscalationAction(profile, hoursElapsed);
            transaction.GbccCurrentAction = escalationAction;
            transaction.GbccEscalationDeadline = transaction.CreatedAt.AddHours(profile.SlaPostingMaxHours);

            _slaBreaches[transaction.TransactionId] = transaction;

            _logger.LogWarning(
                "GBCC-AUTHORITY: SLA BREACH for {TransactionId} ({Bank}) - {Hours}h elapsed (max: {Max}h) - Action: {Action}",
                transaction.TransactionId, profile.BankName, hoursElapsed, profile.SlaPostingMaxHours, escalationAction);

            await _auditTrail.LogAsync("GBCC.Authority.SlaBreach", new
            {
                transaction.TransactionId,
                bankCode = profile.BankCode,
                bankName = profile.BankName,
                hoursElapsed,
                slaMax = profile.SlaPostingMaxHours,
                escalationAction = escalationAction.ToString(),
                riskClass = profile.RiskClass.ToString(),
                timestamp = DateTime.UtcNow
            });

            return new GbccPipelineResult
            {
                Success = true,
                TransactionId = transaction.TransactionId,
                CurrentState = transaction.CurrentState,
                Layer = "GBCC-AUTHORITY",
                Message = $"SLA BREACH: {hoursElapsed}h elapsed (max: {profile.SlaPostingMaxHours}h). Action: {escalationAction}",
                Details = new Dictionary<string, string>
                {
                    ["bankCode"] = profile.BankCode,
                    ["bankName"] = profile.BankName,
                    ["riskClass"] = profile.RiskClass.ToString(),
                    ["hoursElapsed"] = hoursElapsed.ToString(),
                    ["slaMaxHours"] = profile.SlaPostingMaxHours.ToString(),
                    ["escalationAction"] = escalationAction.ToString(),
                    ["breachHours"] = transaction.GbccSlaBreach.ToString()
                }
            };
        }

        // Early escalation check
        if (profile.EarlyEscalationEnabled)
        {
            var warningThreshold = (int)(profile.SlaPostingMaxHours * 0.75);
            if (hoursElapsed > warningThreshold && transaction.CurrentState != TransactionState.SETTLED)
            {
                _logger.LogInformation(
                    "GBCC-AUTHORITY: Early warning for {TransactionId} ({Bank}) - {Hours}h of {Max}h",
                    transaction.TransactionId, profile.BankName, hoursElapsed, profile.SlaPostingMaxHours);
            }
        }

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "GBCC-AUTHORITY",
            Message = $"SLA OK: {hoursElapsed}h of {profile.SlaPostingMaxHours}h (Bank: {profile.BankName})",
            Details = new Dictionary<string, string>
            {
                ["bankCode"] = profile.BankCode,
                ["bankName"] = profile.BankName,
                ["riskClass"] = profile.RiskClass.ToString(),
                ["hoursElapsed"] = hoursElapsed.ToString(),
                ["slaMaxHours"] = profile.SlaPostingMaxHours.ToString()
            }
        };
    }

    public Task<GbccBankProfile?> GetBankProfileAsync(string bankCode, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(bankCode))
            return Task.FromResult<GbccBankProfile?>(null);

        _bankProfiles.TryGetValue(bankCode.ToUpper(), out var profile);
        return Task.FromResult(profile);
    }

    public Task<List<GbccTransaction>> GetSlaBreachesAsync(CancellationToken ct = default)
    {
        return Task.FromResult(_slaBreaches.Values.ToList());
    }

    public GbccEscalationAction DetermineEscalationAction(GbccBankProfile profile, int hoursElapsed)
    {
        var applicableStep = profile.EscalationSteps
            .Where(s => hoursElapsed >= s.TriggerHours)
            .OrderByDescending(s => s.TriggerHours)
            .FirstOrDefault();

        return applicableStep?.Action ?? GbccEscalationAction.MONITOR;
    }

    private void InitializeBankProfiles()
    {
        // FNB (ZA) - GBCC_RISK_CLASS: HIGH, SLA_POSTING_MAX: 6h, EARLY_ESCALATION: ENABLED
        // Diversion emphasis: Hogan suspense vs core ledger mismatch, visibility != posting treated as breach
        // Default action: IF SLA_BREACH THEN EXECUTE_WITHDRAWAL(LIVE)
        _bankProfiles["FNB"] = new GbccBankProfile
        {
            BankCode = "FNB",
            BankName = "FNB (ZA)",
            Country = "ZA",
            RiskClass = GbccRiskClass.HIGH,
            SlaPostingMaxHours = 6,
            EarlyEscalationEnabled = true,
            EscalationSteps = new List<GbccEscalationStep>
            {
                new() { TriggerHours = 2, Action = GbccEscalationAction.OPS_ESCALATION, Description = "T+2h: Ops + Sentinel monitor" },
                new() { TriggerHours = 6, Action = GbccEscalationAction.FORCE_WITHDRAWAL_PREP, Description = "T+6h: GBCC_FORCE_WITHDRAWAL_PREP" },
                new() { TriggerHours = 12, Action = GbccEscalationAction.ROUTE_DOWNGRADE, Description = "T+12h: ROUTE_DOWNGRADE(FNB)" },
                new() { TriggerHours = 24, Action = GbccEscalationAction.GENERATE_REGULATOR_PACK, Description = "T+24h: GENERATE_REGULATOR_PACK(SARB, FSCA)" }
            },
            DiversionEmphasis = "Hogan suspense vs core ledger mismatch, visibility != posting treated as breach",
            DefaultAction = "IF SLA_BREACH THEN EXECUTE_WITHDRAWAL(LIVE)",
            RegulatorCode = "SARB"
        };

        // ABSA (ZA) - GBCC_RISK_CLASS: MEDIUM, SLA_POSTING_MAX: 24h
        // Diversion emphasis: Nostro/Vostro reconciliation delay, compliance queue exposure
        // Default action: IF REPEAT_BREACH THEN ROUTE_DOWNGRADE(ABSA)
        _bankProfiles["ABSA"] = new GbccBankProfile
        {
            BankCode = "ABSA",
            BankName = "ABSA (ZA)",
            Country = "ZA",
            RiskClass = GbccRiskClass.MEDIUM,
            SlaPostingMaxHours = 24,
            EarlyEscalationEnabled = false,
            EscalationSteps = new List<GbccEscalationStep>
            {
                new() { TriggerHours = 6, Action = GbccEscalationAction.TREASURY_ESCALATION, Description = "T+6h: Treasury reconciliation" },
                new() { TriggerHours = 24, Action = GbccEscalationAction.COMPLIANCE_ESCALATION, Description = "T+24h: GBCC_COMPLIANCE_ESCALATION" },
                new() { TriggerHours = 36, Action = GbccEscalationAction.GENERATE_REGULATOR_PACK, Description = "T+36h: GENERATE_REGULATOR_PACK(FSCA)" }
            },
            DiversionEmphasis = "Nostro/Vostro reconciliation delay, compliance queue exposure",
            DefaultAction = "IF REPEAT_BREACH THEN ROUTE_DOWNGRADE(ABSA)",
            RegulatorCode = "SARB"
        };

        // CAPITEC (ZA) - GBCC_RISK_CLASS: VERY_HIGH, SLA_POSTING_MAX: 2h, EARLY_ESCALATION: IMMEDIATE
        // Diversion emphasis: Retail visibility masking, treasury credits treated as hostile
        // Default action: ALWAYS EXIT ON FIRST SLA BREACH
        _bankProfiles["CAPITEC"] = new GbccBankProfile
        {
            BankCode = "CAPITEC",
            BankName = "CAPITEC (ZA)",
            Country = "ZA",
            RiskClass = GbccRiskClass.VERY_HIGH,
            SlaPostingMaxHours = 2,
            EarlyEscalationEnabled = true,
            EscalationSteps = new List<GbccEscalationStep>
            {
                new() { TriggerHours = 2, Action = GbccEscalationAction.FORCE_WITHDRAWAL_PREP, Description = "T+2h: GBCC_FORCE_WITHDRAWAL_PREP" },
                new() { TriggerHours = 6, Action = GbccEscalationAction.EXECUTE_WITHDRAWAL, Description = "T+6h: EXECUTE_WITHDRAWAL(LIVE)" },
                new() { TriggerHours = 12, Action = GbccEscalationAction.ROUTE_EXIT, Description = "T+12h: ROUTE_EXIT(CAPITEC)" }
            },
            DiversionEmphasis = "Retail visibility masking, treasury credits treated as hostile",
            DefaultAction = "ALWAYS EXIT ON FIRST SLA BREACH",
            RegulatorCode = "SARB"
        };

        // DEUTSCHE BANK (DE) - GBCC_RISK_CLASS: MEDIUM_LOW, SLA_POSTING_MAX: 24h
        // Diversion emphasis: TARGET2 confirmation vs internal posting, ops queue latency
        // Default action: NO WITHDRAWAL UNTIL REPEAT_BREACH
        _bankProfiles["DEUTSCHE"] = new GbccBankProfile
        {
            BankCode = "DEUTSCHE",
            BankName = "DEUTSCHE BANK (DE)",
            Country = "DE",
            RiskClass = GbccRiskClass.MEDIUM_LOW,
            SlaPostingMaxHours = 24,
            EarlyEscalationEnabled = false,
            EscalationSteps = new List<GbccEscalationStep>
            {
                new() { TriggerHours = 12, Action = GbccEscalationAction.TREASURY_ESCALATION, Description = "T+12h: Treasury ops escalation" },
                new() { TriggerHours = 24, Action = GbccEscalationAction.NOTICE_ONLY, Description = "T+24h: GBCC_NOTICE_ONLY" },
                new() { TriggerHours = 36, Action = GbccEscalationAction.GENERATE_REGULATOR_PACK, Description = "T+36h: GENERATE_REGULATOR_PACK(BaFin)" }
            },
            DiversionEmphasis = "TARGET2 confirmation vs internal posting, ops queue latency",
            DefaultAction = "NO WITHDRAWAL UNTIL REPEAT_BREACH",
            RegulatorCode = "BaFin"
        };

        // ABN AMRO (NL) - GBCC_RISK_CLASS: LOW, SLA_POSTING_MAX: 36h
        // Diversion emphasis: Management sign-off delays, non-hostile but slow
        // Default action: NO EARLY WITHDRAWAL
        _bankProfiles["ABNAMRO"] = new GbccBankProfile
        {
            BankCode = "ABNAMRO",
            BankName = "ABN AMRO (NL)",
            Country = "NL",
            RiskClass = GbccRiskClass.LOW,
            SlaPostingMaxHours = 36,
            EarlyEscalationEnabled = false,
            EscalationSteps = new List<GbccEscalationStep>
            {
                new() { TriggerHours = 24, Action = GbccEscalationAction.TREASURY_ESCALATION, Description = "T+24h: Internal treasury escalation" },
                new() { TriggerHours = 36, Action = GbccEscalationAction.NOTICE_ONLY, Description = "T+36h: GBCC_NOTICE_ONLY" }
            },
            DiversionEmphasis = "Management sign-off delays, non-hostile but slow",
            DefaultAction = "NO EARLY WITHDRAWAL",
            RegulatorCode = "BaFin"
        };

        // JPMORGAN (US) - GBCC_RISK_CLASS: MEDIUM, SLA_POSTING_MAX: 6h, EARLY_ESCALATION: ENABLED
        // Diversion emphasis: Fedwire IMAD/OMAD vs direction channel blocks
        // Default action: WITHDRAW ON SECOND BREACH
        _bankProfiles["JPM"] = new GbccBankProfile
        {
            BankCode = "JPM",
            BankName = "JPMORGAN (US)",
            Country = "US",
            RiskClass = GbccRiskClass.MEDIUM,
            SlaPostingMaxHours = 6,
            EarlyEscalationEnabled = true,
            EscalationSteps = new List<GbccEscalationStep>
            {
                new() { TriggerHours = 6, Action = GbccEscalationAction.TREASURY_ESCALATION, Description = "T+6h: GBCC_TREASURY_ESCALATION" },
                new() { TriggerHours = 12, Action = GbccEscalationAction.ROUTE_DOWNGRADE, Description = "T+12h: ROUTE_DOWNGRADE(JPM)" },
                new() { TriggerHours = 24, Action = GbccEscalationAction.GENERATE_REGULATOR_PACK, Description = "T+24h: GENERATE_REGULATOR_PACK(OCC, FED)" }
            },
            DiversionEmphasis = "Fedwire IMAD/OMAD vs direction channel blocks",
            DefaultAction = "WITHDRAW ON SECOND BREACH",
            RegulatorCode = "OCC"
        };

        // CITIBANK (US) - GBCC_RISK_CLASS: HIGH, SLA_POSTING_MAX: 24h
        // Diversion emphasis: Trust accounting breach risk, provisional credit without posting
        // Default action: ESCALATE BEFORE WITHDRAWAL
        _bankProfiles["CITI"] = new GbccBankProfile
        {
            BankCode = "CITI",
            BankName = "CITIBANK (US)",
            Country = "US",
            RiskClass = GbccRiskClass.HIGH,
            SlaPostingMaxHours = 24,
            EarlyEscalationEnabled = false,
            EscalationSteps = new List<GbccEscalationStep>
            {
                new() { TriggerHours = 24, Action = GbccEscalationAction.LEGAL_PREP, Description = "T+24h: GBCC_LEGAL_PREP" },
                new() { TriggerHours = 36, Action = GbccEscalationAction.GENERATE_REGULATOR_PACK, Description = "T+36h: GENERATE_REGULATOR_PACK(OCC, FED)" }
            },
            DiversionEmphasis = "Trust accounting breach risk, provisional credit without posting",
            DefaultAction = "ESCALATE BEFORE WITHDRAWAL",
            RegulatorCode = "OCC"
        };
    }
}
