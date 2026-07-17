using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class SovereignAwarenessService : ISovereignAwarenessService
{
    private readonly ILogger<SovereignAwarenessService> _logger;
    private readonly IAuditTrail _auditTrail;

    private static readonly Dictionary<string, SovereignContext> JurisdictionContexts = new()
    {
        ["ZA"] = new SovereignContext
        {
            Platform = "KoreNet",
            Jurisdiction = "ZA",
            NationPolicies = new List<string> { "SARB-EXCHANGE-CONTROL", "FICA-COMPLIANCE", "NPS-ACT" },
            SovereignRestrictions = new List<string> { "ZAR-OUTFLOW-LIMIT-10M", "CRYPTO-REPORTING-REQUIRED" },
            CrossBorderLimitations = new List<string> { "SARB-APPROVAL-OVER-1M-ZAR", "FATF-TRAVEL-RULE" },
            IsKoreNet = true,
            IsKoreNation = true
        },
        ["US"] = new SovereignContext
        {
            Platform = "KoreNet",
            Jurisdiction = "US",
            NationPolicies = new List<string> { "BSA-AML", "OFAC-COMPLIANCE", "DODD-FRANK", "SEC-REGULATION" },
            SovereignRestrictions = new List<string> { "SANCTIONS-LIST-CHECK", "CTR-OVER-10K-USD" },
            CrossBorderLimitations = new List<string> { "OFAC-SCREENING", "FATF-TRAVEL-RULE", "FBAR-REPORTING" },
            IsKoreNet = true,
            IsKoreNation = false
        },
        ["GB"] = new SovereignContext
        {
            Platform = "KoreNet",
            Jurisdiction = "GB",
            NationPolicies = new List<string> { "FCA-REGULATION", "MLR-2017", "PSR-COMPLIANCE" },
            SovereignRestrictions = new List<string> { "UK-SANCTIONS-LIST", "FCA-CRYPTO-REGISTRATION" },
            CrossBorderLimitations = new List<string> { "UK-SANCTIONS-SCREENING", "FATF-TRAVEL-RULE" },
            IsKoreNet = true,
            IsKoreNation = false
        },
        ["AE"] = new SovereignContext
        {
            Platform = "KoreNet",
            Jurisdiction = "AE",
            NationPolicies = new List<string> { "CBUAE-REGULATION", "DIFC-COMPLIANCE", "ADGM-FRAMEWORK" },
            SovereignRestrictions = new List<string> { "UAE-AML-COMPLIANCE", "VARA-CRYPTO-RULES" },
            CrossBorderLimitations = new List<string> { "FATF-TRAVEL-RULE", "CBUAE-CROSS-BORDER-LIMITS" },
            IsKoreNet = true,
            IsKoreNation = false
        },
        ["SG"] = new SovereignContext
        {
            Platform = "KoreNet",
            Jurisdiction = "SG",
            NationPolicies = new List<string> { "MAS-REGULATION", "PSA-2019", "CDSA-COMPLIANCE" },
            SovereignRestrictions = new List<string> { "MAS-LICENSING", "DIGITAL-TOKEN-RULES" },
            CrossBorderLimitations = new List<string> { "FATF-TRAVEL-RULE", "MAS-CROSS-BORDER-RULES" },
            IsKoreNet = true,
            IsKoreNation = false
        },
        ["KE"] = new SovereignContext
        {
            Platform = "KoreNet",
            Jurisdiction = "KE",
            NationPolicies = new List<string> { "CBK-REGULATION", "POCAMLA-COMPLIANCE", "NPS-ACT-2011" },
            SovereignRestrictions = new List<string> { "CBK-FOREX-LIMITS", "CRYPTO-TAX-REPORTING" },
            CrossBorderLimitations = new List<string> { "CBK-APPROVAL-REQUIRED", "FATF-TRAVEL-RULE" },
            IsKoreNet = true,
            IsKoreNation = true
        }
    };

    private static readonly HashSet<string> SanctionedJurisdictions = new()
    {
        "KP", "IR", "SY", "CU", "VE"
    };

    public SovereignAwarenessService(
        ILogger<SovereignAwarenessService> logger,
        IAuditTrail auditTrail)
    {
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task<SovereignContext> GetContextAsync(string jurisdiction, CancellationToken ct = default)
    {
        var context = JurisdictionContexts.GetValueOrDefault(jurisdiction.ToUpperInvariant())
            ?? new SovereignContext
            {
                Platform = "KoreNet",
                Jurisdiction = jurisdiction,
                NationPolicies = new List<string> { "DEFAULT-AML-POLICY" },
                SovereignRestrictions = new List<string>(),
                CrossBorderLimitations = new List<string> { "FATF-TRAVEL-RULE" },
                IsKoreNet = true,
                IsKoreNation = false
            };

        await _auditTrail.LogAsync("ALIE.SovereignContextRetrieved", new
        {
            jurisdiction,
            policyCount = context.NationPolicies.Count,
            restrictionCount = context.SovereignRestrictions.Count,
            isKoreNation = context.IsKoreNation
        });

        return context;
    }

    public async Task<bool> ValidateRoutingComplianceAsync(
        string sourceJurisdiction, string targetJurisdiction, string assetId, decimal amount,
        CancellationToken ct = default)
    {
        var srcNorm = sourceJurisdiction.ToUpperInvariant();
        var tgtNorm = targetJurisdiction.ToUpperInvariant();

        if (SanctionedJurisdictions.Contains(srcNorm) || SanctionedJurisdictions.Contains(tgtNorm))
        {
            _logger.LogWarning("Routing BLOCKED: sanctioned jurisdiction involved ({Source} -> {Target})",
                srcNorm, tgtNorm);

            await _auditTrail.LogAsync("ALIE.RoutingBlocked.Sanctions", new
            {
                sourceJurisdiction = srcNorm,
                targetJurisdiction = tgtNorm,
                assetId,
                amount,
                reason = "Sanctioned jurisdiction"
            });

            return false;
        }

        var crossBorderAllowed = await IsCrossBorderAllowedAsync(srcNorm, tgtNorm, "default", ct);
        if (!crossBorderAllowed)
        {
            _logger.LogWarning("Cross-border routing not allowed: {Source} -> {Target}", srcNorm, tgtNorm);
            return false;
        }

        await _auditTrail.LogAsync("ALIE.RoutingComplianceValidated", new
        {
            sourceJurisdiction = srcNorm,
            targetJurisdiction = tgtNorm,
            assetId,
            amount,
            compliant = true
        });

        return true;
    }

    public async Task<IReadOnlyList<string>> GetRestrictionsAsync(string jurisdiction, CancellationToken ct = default)
    {
        var context = await GetContextAsync(jurisdiction, ct);
        var restrictions = new List<string>();
        restrictions.AddRange(context.SovereignRestrictions);
        restrictions.AddRange(context.CrossBorderLimitations);
        return restrictions;
    }

    public Task<bool> IsCrossBorderAllowedAsync(
        string sourceJurisdiction, string targetJurisdiction, string assetType, CancellationToken ct = default)
    {
        var srcNorm = sourceJurisdiction.ToUpperInvariant();
        var tgtNorm = targetJurisdiction.ToUpperInvariant();

        if (SanctionedJurisdictions.Contains(srcNorm) || SanctionedJurisdictions.Contains(tgtNorm))
            return Task.FromResult(false);

        if (srcNorm == tgtNorm)
            return Task.FromResult(true);

        return Task.FromResult(true);
    }
}
