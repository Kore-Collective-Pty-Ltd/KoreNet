using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// L7 - SOVEREIGN / POLICY / REGULATORY
/// Enforces regulatory compliance rules:
/// - Recognition != Settlement (GAAP / IFRS)
/// - Dual-ledger integrity
/// - Regulatory framework compliance (SARB, FSCA, OCC, FED, BaFin, FCA, MAS)
/// - Constitutional guardrails and territorial rules
/// </summary>
public interface IL7SovereignService
{
    Task<GbccPipelineResult> EnforceRegulatoryComplianceAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<List<RegulatoryComplianceResult>> RunComplianceChecksAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<bool> ValidateDualLedgerIntegrityAsync(GbccTransaction transaction, CancellationToken ct = default);
    List<RegulatoryFramework> DetermineApplicableFrameworks(GbccTransaction transaction);
}

public class L7SovereignService : IL7SovereignService
{
    private readonly ILogger<L7SovereignService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    // Corridor → Regulatory framework mappings
    private static readonly Dictionary<string, RegulatoryFramework[]> CorridorFrameworks = new(StringComparer.OrdinalIgnoreCase)
    {
        ["ZA"] = new[] { RegulatoryFramework.SARB, RegulatoryFramework.FSCA, RegulatoryFramework.IFRS },
        ["US"] = new[] { RegulatoryFramework.OCC, RegulatoryFramework.FED, RegulatoryFramework.GAAP },
        ["DE"] = new[] { RegulatoryFramework.BaFin, RegulatoryFramework.IFRS },
        ["GB"] = new[] { RegulatoryFramework.FCA, RegulatoryFramework.IFRS },
        ["NL"] = new[] { RegulatoryFramework.BaFin, RegulatoryFramework.IFRS },
        ["SG"] = new[] { RegulatoryFramework.MAS, RegulatoryFramework.IFRS }
    };

    public L7SovereignService(
        ILogger<L7SovereignService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<GbccPipelineResult> EnforceRegulatoryComplianceAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("L7-SOVEREIGN: Enforcing regulatory compliance for {TransactionId}",
            transaction.TransactionId);

        var results = await RunComplianceChecksAsync(transaction, ct);
        var allCompliant = results.All(r => r.IsCompliant);
        var violations = results.Where(r => !r.IsCompliant).ToList();
        var warnings = results.SelectMany(r => r.Warnings).ToList();

        transaction.IsRegulatoryCompliant = allCompliant;
        transaction.ApplicableFrameworks = results.Select(r => r.Framework.ToString()).Distinct().ToList();
        transaction.ComplianceNotes = violations.Count > 0
            ? violations.SelectMany(v => v.Violations).ToList()
            : new List<string> { "All regulatory checks passed" };

        await _auditTrail.LogAsync("GBCC.L7.RegulatoryCompliance", new
        {
            transaction.TransactionId,
            isCompliant = allCompliant,
            frameworkCount = results.Count,
            violationCount = violations.Count,
            warningCount = warnings.Count,
            frameworks = string.Join(", ", transaction.ApplicableFrameworks),
            timestamp = DateTime.UtcNow
        });

        if (!allCompliant)
        {
            _logger.LogWarning("L7-SOVEREIGN: {TransactionId} has {Count} compliance violations",
                transaction.TransactionId, violations.Count);
        }
        else
        {
            _logger.LogInformation("L7-SOVEREIGN: {TransactionId} is regulatory compliant across {Count} frameworks",
                transaction.TransactionId, results.Count);
        }

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L7-SOVEREIGN",
            Message = allCompliant
                ? $"Regulatory compliant across {results.Count} frameworks"
                : $"Compliance violations detected: {violations.Count}",
            Details = new Dictionary<string, string>
            {
                ["isCompliant"] = allCompliant.ToString(),
                ["frameworks"] = string.Join(", ", transaction.ApplicableFrameworks),
                ["violationCount"] = violations.Count.ToString(),
                ["warningCount"] = warnings.Count.ToString()
            }
        };
    }

    public Task<List<RegulatoryComplianceResult>> RunComplianceChecksAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        var results = new List<RegulatoryComplianceResult>();
        var frameworks = DetermineApplicableFrameworks(transaction);

        foreach (var framework in frameworks)
        {
            var result = framework switch
            {
                RegulatoryFramework.GAAP => CheckGaapCompliance(transaction),
                RegulatoryFramework.IFRS => CheckIfrsCompliance(transaction),
                RegulatoryFramework.SARB => CheckSarbCompliance(transaction),
                RegulatoryFramework.FSCA => CheckFscaCompliance(transaction),
                RegulatoryFramework.OCC => CheckOccCompliance(transaction),
                RegulatoryFramework.FED => CheckFedCompliance(transaction),
                RegulatoryFramework.BaFin => CheckBafinCompliance(transaction),
                RegulatoryFramework.FCA => CheckFcaCompliance(transaction),
                RegulatoryFramework.MAS => CheckMasCompliance(transaction),
                _ => CreateDefaultResult(transaction, framework)
            };
            results.Add(result);
        }

        // Universal rule: Recognition != Settlement
        results.Add(CheckDualLedgerSeparation(transaction));

        return Task.FromResult(results);
    }

    public Task<bool> ValidateDualLedgerIntegrityAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        // Recognition and Settlement ledgers must remain distinct
        // A transaction cannot be in both ledgers simultaneously as POSTED
        var isValid = !(transaction.LedgerAssignment == LedgerType.RECOGNITION
            && transaction.PromotionDecision == PromotionDecision.PROMOTED
            && transaction.CurrentState == TransactionState.SETTLED);

        if (!isValid)
        {
            _logger.LogCritical(
                "L7-SOVEREIGN: DUAL LEDGER INTEGRITY VIOLATION for {TransactionId}",
                transaction.TransactionId);
        }

        return Task.FromResult(isValid);
    }

    public List<RegulatoryFramework> DetermineApplicableFrameworks(GbccTransaction transaction)
    {
        var frameworks = new HashSet<RegulatoryFramework>();

        // Determine from corridor
        if (!string.IsNullOrEmpty(transaction.Corridor))
        {
            var corridorParts = transaction.Corridor.Split('-', '/');
            foreach (var part in corridorParts)
            {
                if (CorridorFrameworks.TryGetValue(part.Trim(), out var cFrameworks))
                {
                    foreach (var f in cFrameworks)
                        frameworks.Add(f);
                }
            }
        }

        // Determine from sender bank
        var senderCountry = ExtractCountryFromBic(transaction.SenderBankBic);
        if (!string.IsNullOrEmpty(senderCountry) && CorridorFrameworks.TryGetValue(senderCountry, out var sFrameworks))
        {
            foreach (var f in sFrameworks)
                frameworks.Add(f);
        }

        // Determine from receiver bank
        var receiverCountry = ExtractCountryFromBic(transaction.ReceiverBankBic);
        if (!string.IsNullOrEmpty(receiverCountry) && CorridorFrameworks.TryGetValue(receiverCountry, out var rFrameworks))
        {
            foreach (var f in rFrameworks)
                frameworks.Add(f);
        }

        // Default: at least IFRS
        if (frameworks.Count == 0)
            frameworks.Add(RegulatoryFramework.IFRS);

        return frameworks.ToList();
    }

    private RegulatoryComplianceResult CheckDualLedgerSeparation(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        // Core rule: Recognition != Settlement
        if (transaction.LedgerAssignment == LedgerType.SETTLEMENT
            && transaction.PromotionDecision != PromotionDecision.PROMOTED)
        {
            violations.Add("Transaction in Settlement Ledger without PROMOTED status");
        }

        if (transaction.LedgerAssignment == LedgerType.RECOGNITION
            && transaction.CurrentState == TransactionState.SETTLED)
        {
            violations.Add("Transaction SETTLED but still in Recognition Ledger");
        }

        if (transaction.BankStatus != BankConfirmationStatus.BANK_CONFIRMED
            && transaction.PromotionDecision == PromotionDecision.PROMOTED)
        {
            violations.Add("Transaction PROMOTED without bank confirmation");
        }

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.IFRS,
            IsCompliant = violations.Count == 0,
            RuleName = "DualLedgerSeparation",
            RuleDescription = "Recognition Ledger != Settlement Ledger (GAAP / IFRS)",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckGaapCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        if (string.IsNullOrEmpty(transaction.AuditHash))
            warnings.Add("GAAP: No audit hash present");

        if (transaction.Amount <= 0)
            violations.Add("GAAP: Transaction amount must be positive");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.GAAP,
            IsCompliant = violations.Count == 0,
            RuleName = "GAAP_GeneralCompliance",
            RuleDescription = "US Generally Accepted Accounting Principles compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckIfrsCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        if (string.IsNullOrEmpty(transaction.Currency))
            violations.Add("IFRS: Currency must be specified");

        if (transaction.Amount <= 0)
            violations.Add("IFRS: Transaction amount must be positive");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.IFRS,
            IsCompliant = violations.Count == 0,
            RuleName = "IFRS_GeneralCompliance",
            RuleDescription = "International Financial Reporting Standards compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckSarbCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        // SARB: South African Reserve Bank rules
        if (transaction.Currency == "ZAR" && transaction.Amount > 1_000_000_000m)
            warnings.Add("SARB: Large value transaction - enhanced monitoring required");

        if (string.IsNullOrEmpty(transaction.Uetr))
            warnings.Add("SARB: UETR missing for cross-border traceability");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.SARB,
            IsCompliant = violations.Count == 0,
            RuleName = "SARB_Compliance",
            RuleDescription = "South African Reserve Bank regulatory compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckFscaCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        if (string.IsNullOrEmpty(transaction.KoreId))
            violations.Add("FSCA: KoreID is required for all financial transactions");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.FSCA,
            IsCompliant = violations.Count == 0,
            RuleName = "FSCA_Compliance",
            RuleDescription = "Financial Sector Conduct Authority compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckOccCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        if (transaction.Currency == "USD" && transaction.Amount > 10_000m && string.IsNullOrEmpty(transaction.Uetr))
            warnings.Add("OCC: CTR filing may be required for USD transactions > $10,000");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.OCC,
            IsCompliant = violations.Count == 0,
            RuleName = "OCC_Compliance",
            RuleDescription = "Office of the Comptroller of the Currency compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckFedCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        if (transaction.Currency == "USD" && transaction.Amount > 50_000_000m)
            warnings.Add("FED: Large value payment - enhanced due diligence required");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.FED,
            IsCompliant = violations.Count == 0,
            RuleName = "FED_Compliance",
            RuleDescription = "Federal Reserve regulatory compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckBafinCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        if (transaction.Currency == "EUR" && transaction.Amount > 15_000m && string.IsNullOrEmpty(transaction.ReceiverAccountName))
            warnings.Add("BaFin: Beneficiary identification required for EUR transactions > 15,000");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.BaFin,
            IsCompliant = violations.Count == 0,
            RuleName = "BaFin_Compliance",
            RuleDescription = "Federal Financial Supervisory Authority compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckFcaCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        if (string.IsNullOrEmpty(transaction.AuditHash))
            warnings.Add("FCA: Audit trail must be maintained for all transactions");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.FCA,
            IsCompliant = violations.Count == 0,
            RuleName = "FCA_Compliance",
            RuleDescription = "Financial Conduct Authority compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private RegulatoryComplianceResult CheckMasCompliance(GbccTransaction transaction)
    {
        var violations = new List<string>();
        var warnings = new List<string>();

        if (transaction.Currency == "SGD" && transaction.Amount > 20_000m)
            warnings.Add("MAS: Enhanced due diligence for SGD transactions > 20,000");

        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = RegulatoryFramework.MAS,
            IsCompliant = violations.Count == 0,
            RuleName = "MAS_Compliance",
            RuleDescription = "Monetary Authority of Singapore compliance",
            Violations = violations,
            Warnings = warnings,
            CheckedAt = DateTime.UtcNow
        };
    }

    private static RegulatoryComplianceResult CreateDefaultResult(GbccTransaction transaction, RegulatoryFramework framework)
    {
        return new RegulatoryComplianceResult
        {
            CheckId = GenerateId("CHK"),
            TransactionId = transaction.TransactionId,
            Framework = framework,
            IsCompliant = true,
            RuleName = $"{framework}_Default",
            RuleDescription = $"Default {framework} compliance check",
            CheckedAt = DateTime.UtcNow
        };
    }

    private static string ExtractCountryFromBic(string bic)
    {
        if (string.IsNullOrEmpty(bic) || bic.Length < 6)
            return "";
        var countryCode = bic[4..6].ToUpper();
        return countryCode switch
        {
            "ZA" => "ZA",
            "US" => "US",
            "DE" => "DE",
            "GB" => "GB",
            "NL" => "NL",
            "SG" => "SG",
            "HK" => "SG", // Default to MAS for HK
            _ => ""
        };
    }

    private static string GenerateId(string prefix)
    {
        var bytes = RandomNumberGenerator.GetBytes(6);
        return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Convert.ToHexString(bytes).ToUpper()}";
    }
}
