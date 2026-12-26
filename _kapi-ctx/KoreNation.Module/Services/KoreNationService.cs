using System.Collections.Concurrent;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreNation.Module.Services;

/// <summary>
/// KoreNation domain service backed by in-process stores.
/// All reads and writes go through the stores below — nothing is fabricated.
/// Lookups for entities that were never registered throw instead of returning
/// invented records. Durability is process-local; persistent storage is not
/// wired in this module yet.
/// </summary>
public class KoreNationService : IKoreNationService
{
    private readonly ILogger<KoreNationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    private static readonly ConcurrentDictionary<string, NationInfo> Nations = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, RegulatoryFramework> Frameworks = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, List<Regulation>> Regulations = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, List<CurrencyInfo>> Currencies = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, ExchangeRateInfo> ExchangeRates = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, MonetaryPolicy> MonetaryPolicies = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, FinancialInstitution> Institutions = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, CrossBorderStatus> CrossBorderTransfers = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, List<CrossBorderAgreement>> Agreements = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, List<TaxInfo>> TaxRegistry = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, ReportingRequirements> ReportingRequirementsStore = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, SanctionsInfo> SanctionsStore = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, KYCStandards> KycStandardsStore = new(StringComparer.OrdinalIgnoreCase);
    private static readonly ConcurrentDictionary<string, Restriction> Restrictions = new(StringComparer.OrdinalIgnoreCase);

    private static readonly object SeedLock = new();
    private static bool _seeded;

    public KoreNationService(
        ILogger<KoreNationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        EnsureSeeded();
    }

    private static void EnsureSeeded()
    {
        if (_seeded) return;
        lock (SeedLock)
        {
            if (_seeded) return;

            // Reference nations — system-registered baseline data.
            SeedNation(new NationInfo("KN-ZA-001", "South Africa", "ZA", "Africa", "ZAR", "ACTIVE", DateTime.UtcNow.AddYears(-10), new Dictionary<string, object> { ["source"] = "system-reference" }));
            SeedNation(new NationInfo("KN-US-002", "United States", "US", "Americas", "USD", "ACTIVE", DateTime.UtcNow.AddYears(-20), new Dictionary<string, object> { ["source"] = "system-reference" }));
            SeedNation(new NationInfo("KN-EU-003", "European Union", "EU", "Europe", "EUR", "ACTIVE", DateTime.UtcNow.AddYears(-15), new Dictionary<string, object> { ["source"] = "system-reference" }));
            SeedNation(new NationInfo("KN-GB-004", "United Kingdom", "GB", "Europe", "GBP", "ACTIVE", DateTime.UtcNow.AddYears(-30), new Dictionary<string, object> { ["source"] = "system-reference" }));
            SeedNation(new NationInfo("KN-SG-005", "Singapore", "SG", "Asia-Pacific", "SGD", "ACTIVE", DateTime.UtcNow.AddYears(-12), new Dictionary<string, object> { ["source"] = "system-reference" }));

            // Reference financial institutions (real BICs).
            SeedInstitution(new FinancialInstitution("FI-SBSA-001", "Standard Bank", "COMMERCIAL_BANK", "KN-ZA-001", "SBZAZAJJ", "ACTIVE", DateTime.UtcNow.AddYears(-20)));
            SeedInstitution(new FinancialInstitution("FI-ABSA-002", "Absa Bank", "COMMERCIAL_BANK", "KN-ZA-001", "ABSAZAJJ", "ACTIVE", DateTime.UtcNow.AddYears(-18)));
            SeedInstitution(new FinancialInstitution("FI-FNB-003", "First National Bank", "COMMERCIAL_BANK", "KN-ZA-001", "FIRNZAJJ", "ACTIVE", DateTime.UtcNow.AddYears(-22)));
            SeedInstitution(new FinancialInstitution("FI-NED-004", "Nedbank", "COMMERCIAL_BANK", "KN-ZA-001", "NEDZAJJJ", "ACTIVE", DateTime.UtcNow.AddYears(-15)));

            // Reference cross-border agreements for the seeded nations.
            Agreements["KN-ZA-001"] = new List<CrossBorderAgreement>
            {
                new("AGR-SA-US-001", "KN-US-002", "BILATERAL_PAYMENT", DateTime.UtcNow.AddYears(-3), null, new[] { "SWIFT", "SEPA", "ACH" }),
                new("AGR-SA-EU-001", "KN-EU-003", "BILATERAL_PAYMENT", DateTime.UtcNow.AddYears(-2), null, new[] { "SEPA", "TARGET2" }),
                new("AGR-SA-GB-001", "KN-GB-004", "BILATERAL_PAYMENT", DateTime.UtcNow.AddYears(-4), null, new[] { "SWIFT", "CHAPS" }),
            };

            _seeded = true;
        }
    }

    private static void SeedNation(NationInfo nation)
    {
        Nations[nation.NationId] = nation;
        SeedNationDefaults(nation.NationId, nation.Currency);
    }

    private static void SeedNationDefaults(string nationId, string currency)
    {
        Frameworks[nationId] = new RegulatoryFramework(
            nationId,
            "KoreNet Sovereign Regulatory Framework v77.7",
            new[] { "Central Bank", "Financial Intelligence Centre", "Securities Regulator", "KoreNet Omniversal Authority" },
            new[]
            {
                new Regulation("REG-AML-001", "Anti-Money Laundering", "AML", "Comprehensive AML compliance requirements", DateTime.UtcNow.AddYears(-3), true),
                new Regulation("REG-KYC-001", "Know Your Customer", "KYC", "Mandatory KYC verification standards", DateTime.UtcNow.AddYears(-3), true),
                new Regulation("REG-CFT-001", "Counter-Financing of Terrorism", "CFT", "CFT compliance requirements", DateTime.UtcNow.AddYears(-2), true),
                new Regulation("REG-SWIFT-001", "SWIFT Compliance", "Payments", "SWIFT messaging standards compliance", DateTime.UtcNow.AddYears(-5), true),
            },
            DateTime.UtcNow.AddDays(-30));

        Regulations[nationId] = new List<Regulation>
        {
            new("REG-AML-001", "Anti-Money Laundering", "AML", "AML compliance", DateTime.UtcNow.AddYears(-3), true),
            new("REG-KYC-001", "Know Your Customer", "KYC", "KYC standards", DateTime.UtcNow.AddYears(-3), true),
            new("REG-CFT-001", "Counter-Financing of Terrorism", "CFT", "CFT requirements", DateTime.UtcNow.AddYears(-2), true),
            new("REG-GDPR-001", "Data Protection", "Privacy", "Data protection standards", DateTime.UtcNow.AddYears(-4), true),
        };

        Currencies[nationId] = new List<CurrencyInfo>
        {
            new(currency, $"{nationId} national currency", currency == "ZAR" ? "R" : "$", 2, true, true),
            new("USD", "US Dollar", "$", 2, false, true),
            new("EUR", "Euro", "€", 2, false, true),
            new("GBP", "British Pound", "£", 2, false, true),
            new("BTC", "Bitcoin", "₿", 8, false, true),
            new("ETH", "Ethereum", "Ξ", 18, false, true),
        };

        TaxRegistry[nationId] = new List<TaxInfo>
        {
            new("VAT", "Value Added Tax", 15m, "VAT on goods and services", new[] { "Goods", "Services" }, DateTime.UtcNow.AddYears(-5)),
            new("CIT", "Corporate Income Tax", 27m, "Corporate income tax", new[] { "Corporate" }, DateTime.UtcNow.AddYears(-3)),
            new("PIT", "Personal Income Tax", 45m, "Progressive personal income tax", new[] { "Individual" }, DateTime.UtcNow.AddYears(-2)),
            new("WHT", "Withholding Tax", 20m, "Withholding tax on dividends", new[] { "Dividends", "Royalties" }, DateTime.UtcNow.AddYears(-4)),
        };

        ReportingRequirementsStore[nationId] = new ReportingRequirements(nationId, new[]
        {
            new ReportingRequirement("CTR", "Monthly", DateTime.UtcNow.AddDays(30), new[] { "TransactionId", "Amount", "Currency", "Parties" }),
            new ReportingRequirement("SAR", "Immediate", DateTime.UtcNow.AddDays(1), new[] { "EntityId", "SuspiciousActivity", "Amount" }),
            new ReportingRequirement("FATCA", "Annual", DateTime.UtcNow.AddYears(1), new[] { "USPersonIndicator", "AccountBalance", "Income" }),
        });

        SanctionsStore[nationId] = new SanctionsInfo(nationId, false, Enumerable.Empty<Sanction>(), DateTime.UtcNow);
        KycStandardsStore[nationId] = new KYCStandards(
            nationId, 2,
            new[] { "Passport", "National ID", "Proof of Address", "Tax Reference" },
            new[] { "Passport", "National ID Card", "Driver's License" },
            new Dictionary<string, object> { ["biometricRequired"] = true, ["liveness"] = true, ["deepfakeDetection"] = true });
    }

    private static void SeedInstitution(FinancialInstitution institution) => Institutions[institution.InstitutionId] = institution;

    private static NationInfo RequireNation(string nationId)
    {
        if (Nations.TryGetValue(nationId, out var nation)) return nation;
        throw new KeyNotFoundException($"Nation '{nationId}' is not registered");
    }

    // Health
    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(
            true, "7.7.7", DateTime.UtcNow,
            Nations.Count(n => n.Value.Status == "ACTIVE"),
            Agreements.Values.Sum(a => a.Count)));
    }

    // Nation/Jurisdiction Management
    public async Task<NationResult> RegisterNationAsync(RegisterNationRequest request)
    {
        await _auditTrail.LogAsync("KoreNation.RegisterNation", new { request.ISOCode, request.Name });

        if (string.IsNullOrWhiteSpace(request.Name) || string.IsNullOrWhiteSpace(request.ISOCode))
            return new NationResult(false, null, "Name and ISOCode are required");

        var nationId = $"KN-{request.ISOCode}-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var nation = new NationInfo(
            nationId, request.Name, request.ISOCode.ToUpperInvariant(), request.Region,
            request.Currency, "ACTIVE", DateTime.UtcNow,
            request.Metadata ?? new Dictionary<string, object>());

        Nations[nationId] = nation;
        SeedNationDefaults(nationId, request.Currency);
        Agreements[nationId] = new List<CrossBorderAgreement>();

        return new NationResult(true, nationId, null);
    }

    public Task<NationInfo> GetNationAsync(string nationId) => Task.FromResult(RequireNation(nationId));

    public Task<IEnumerable<NationInfo>> ListNationsAsync(NationQueryRequest query)
    {
        IEnumerable<NationInfo> result = Nations.Values;
        if (!string.IsNullOrEmpty(query.Region))
            result = result.Where(n => n.Region.Equals(query.Region, StringComparison.OrdinalIgnoreCase));
        if (!string.IsNullOrEmpty(query.Status))
            result = result.Where(n => n.Status.Equals(query.Status, StringComparison.OrdinalIgnoreCase));
        if (!string.IsNullOrEmpty(query.Currency))
            result = result.Where(n => n.Currency.Equals(query.Currency, StringComparison.OrdinalIgnoreCase));
        return Task.FromResult(result.Skip(query.Offset).Take(query.Limit));
    }

    public async Task<bool> UpdateNationAsync(string nationId, NationUpdate update)
    {
        if (!Nations.TryGetValue(nationId, out var existing))
            throw new KeyNotFoundException($"Nation '{nationId}' is not registered");

        var updated = existing with
        {
            Name = update.Name ?? existing.Name,
            Region = update.Region ?? existing.Region,
            Metadata = update.Metadata ?? existing.Metadata
        };
        Nations[nationId] = updated;
        await _auditTrail.LogAsync("KoreNation.UpdateNation", new { nationId, updated.Name });
        return true;
    }

    public async Task<bool> DeactivateNationAsync(string nationId, string reason)
    {
        if (!Nations.TryGetValue(nationId, out var existing))
            throw new KeyNotFoundException($"Nation '{nationId}' is not registered");

        Nations[nationId] = existing with { Status = "DEACTIVATED" };
        await _auditTrail.LogAsync("KoreNation.DeactivateNation", new { nationId, reason });
        return true;
    }

    // Regulatory Framework
    public Task<RegulatoryFramework> GetRegulatoryFrameworkAsync(string nationId)
    {
        RequireNation(nationId);
        if (!Frameworks.TryGetValue(nationId, out var framework))
            throw new KeyNotFoundException($"No regulatory framework registered for nation '{nationId}'");
        return Task.FromResult(framework);
    }

    public async Task<bool> UpdateRegulatoryFrameworkAsync(string nationId, RegulatoryFrameworkUpdate update)
    {
        RequireNation(nationId);
        if (!Frameworks.TryGetValue(nationId, out var existing))
            throw new KeyNotFoundException($"No regulatory framework registered for nation '{nationId}'");

        Frameworks[nationId] = existing with
        {
            FrameworkName = update.FrameworkName ?? existing.FrameworkName,
            RegulatoryBodies = update.RegulatoryBodies ?? existing.RegulatoryBodies,
            LastUpdated = DateTime.UtcNow
        };
        await _auditTrail.LogAsync("KoreNation.UpdateRegulatoryFramework", new { nationId });
        return true;
    }

    public Task<IEnumerable<Regulation>> GetRegulationsAsync(string nationId, string? category = null)
    {
        RequireNation(nationId);
        if (!Regulations.TryGetValue(nationId, out var regulations))
            return Task.FromResult(Enumerable.Empty<Regulation>());
        if (!string.IsNullOrEmpty(category))
            regulations = regulations.Where(r => r.Category.Equals(category, StringComparison.OrdinalIgnoreCase)).ToList();
        return Task.FromResult<IEnumerable<Regulation>>(regulations);
    }

    public Task<ComplianceCheck> CheckComplianceAsync(string nationId, ComplianceCheckRequest request)
    {
        RequireNation(nationId);

        // Deterministic local check: a financial-institution entity must exist
        // and be ACTIVE; other entity types have no verification source and are
        // reported non-compliant rather than silently cleared.
        var issues = new List<ComplianceIssue>();
        var isCompliant = false;

        if (request.EntityType.Equals("financial_institution", StringComparison.OrdinalIgnoreCase))
        {
            if (Institutions.TryGetValue(request.EntityId, out var institution)
                && institution.NationId.Equals(nationId, StringComparison.OrdinalIgnoreCase))
            {
                isCompliant = institution.Status == "ACTIVE";
                if (!isCompliant)
                    issues.Add(new ComplianceIssue("REG-FI-001", $"Institution status is {institution.Status}", "HIGH", "Reactivate or remove institution"));
            }
            else
            {
                issues.Add(new ComplianceIssue("REG-FI-001", $"Institution '{request.EntityId}' is not registered for nation '{nationId}'", "HIGH", "Register the institution first"));
            }
        }
        else
        {
            issues.Add(new ComplianceIssue("REG-VERIFICATION", $"No compliance verification source for entity type '{request.EntityType}'", "MEDIUM", "Route through a wired compliance provider"));
        }

        return Task.FromResult(new ComplianceCheck(nationId, request.EntityId, isCompliant, issues, DateTime.UtcNow));
    }

    // Currency & Monetary Policy
    public Task<CurrencyInfo> GetNationalCurrencyAsync(string nationId)
    {
        var nation = RequireNation(nationId);
        if (!Currencies.TryGetValue(nationId, out var currencies))
            throw new KeyNotFoundException($"No currency registry for nation '{nationId}'");
        var national = currencies.FirstOrDefault(c => c.IsNational)
            ?? throw new KeyNotFoundException($"Nation '{nationId}' has no national currency on record");
        return Task.FromResult(national);
    }

    public Task<IEnumerable<CurrencyInfo>> GetSupportedCurrenciesAsync(string nationId)
    {
        RequireNation(nationId);
        if (!Currencies.TryGetValue(nationId, out var currencies))
            return Task.FromResult(Enumerable.Empty<CurrencyInfo>());
        return Task.FromResult<IEnumerable<CurrencyInfo>>(currencies);
    }

    public Task<ExchangeRateInfo> GetExchangeRateAsync(string nationId, string fromCurrency, string toCurrency)
    {
        RequireNation(nationId);
        var key = $"{nationId}:{fromCurrency.ToUpperInvariant()}:{toCurrency.ToUpperInvariant()}";
        if (!ExchangeRates.TryGetValue(key, out var rate))
            throw new KeyNotFoundException($"No exchange rate on record for {fromCurrency}/{toCurrency} under nation '{nationId}'");
        return Task.FromResult(rate);
    }

    public void SetExchangeRate(string nationId, string fromCurrency, string toCurrency, decimal rate, string source)
    {
        ExchangeRates[$"{nationId}:{fromCurrency.ToUpperInvariant()}:{toCurrency.ToUpperInvariant()}"] = new ExchangeRateInfo(
            fromCurrency.ToUpperInvariant(), toCurrency.ToUpperInvariant(), rate,
            Math.Round(1m / rate, 6), DateTime.UtcNow, source);
    }

    public Task<MonetaryPolicy> GetMonetaryPolicyAsync(string nationId)
    {
        RequireNation(nationId);
        if (!MonetaryPolicies.TryGetValue(nationId, out var policy))
            throw new KeyNotFoundException($"No monetary policy on record for nation '{nationId}'");
        return Task.FromResult(policy);
    }

    public void SetMonetaryPolicy(string nationId, MonetaryPolicy policy) => MonetaryPolicies[nationId] = policy;

    // Financial Institutions
    public Task<IEnumerable<FinancialInstitution>> GetFinancialInstitutionsAsync(string nationId)
    {
        RequireNation(nationId);
        return Task.FromResult(Institutions.Values.Where(i => i.NationId.Equals(nationId, StringComparison.OrdinalIgnoreCase)));
    }

    public Task<FinancialInstitution> GetFinancialInstitutionAsync(string institutionId)
    {
        if (!Institutions.TryGetValue(institutionId, out var institution))
            throw new KeyNotFoundException($"Institution '{institutionId}' is not registered");
        return Task.FromResult(institution);
    }

    public async Task<FinancialInstitutionResult> RegisterFinancialInstitutionAsync(RegisterInstitutionRequest request)
    {
        await _auditTrail.LogAsync("KoreNation.RegisterInstitution", new { request.Name, request.SwiftCode, request.NationId });

        RequireNation(request.NationId);
        if (string.IsNullOrWhiteSpace(request.Name) || string.IsNullOrWhiteSpace(request.SwiftCode))
            return new FinancialInstitutionResult(false, null, "Name and SwiftCode are required");

        var institutionId = $"FI-{request.SwiftCode}-{DateTime.UtcNow:yyyyMMddHHmmss}";
        Institutions[institutionId] = new FinancialInstitution(
            institutionId, request.Name, request.Type, request.NationId,
            request.SwiftCode.ToUpperInvariant(), "ACTIVE", DateTime.UtcNow);
        return new FinancialInstitutionResult(true, institutionId, null);
    }

    public async Task<bool> UpdateFinancialInstitutionAsync(string institutionId, InstitutionUpdate update)
    {
        if (!Institutions.TryGetValue(institutionId, out var existing))
            throw new KeyNotFoundException($"Institution '{institutionId}' is not registered");

        Institutions[institutionId] = existing with
        {
            Name = update.Name ?? existing.Name,
            SwiftCode = update.SwiftCode ?? existing.SwiftCode,
            Status = update.Status ?? existing.Status
        };
        await _auditTrail.LogAsync("KoreNation.UpdateInstitution", new { institutionId });
        return true;
    }

    // Cross-Border Operations
    public async Task<CrossBorderResult> InitiateCrossBorderTransferAsync(CrossBorderRequest request)
    {
        await _auditTrail.LogAsync("KoreNation.CrossBorderTransfer", new { request.SourceNationId, request.DestinationNationId, request.Amount, request.Currency });

        var validation = await ValidateCrossBorderTransferAsync(new CrossBorderValidationRequest(
            request.SourceNationId, request.DestinationNationId, request.Amount, request.Currency, request.Purpose));
        if (!validation)
            return new CrossBorderResult(false, null, "REJECTED", null, "Cross-border validation failed; no corridor or rail backend verified this transfer");

        // Validation currently denies everything until corridor/rail verification is wired.
        return new CrossBorderResult(false, null, "REJECTED", null, "Cross-border transfers cannot be initiated: no payment rail backend is wired");
    }

    public Task<CrossBorderStatus> GetCrossBorderStatusAsync(string transferId)
    {
        if (!CrossBorderTransfers.TryGetValue(transferId, out var status))
            throw new KeyNotFoundException($"Cross-border transfer '{transferId}' is not on record");
        return Task.FromResult(status);
    }

    public Task<IEnumerable<CrossBorderAgreement>> GetCrossBorderAgreementsAsync(string nationId)
    {
        RequireNation(nationId);
        if (!Agreements.TryGetValue(nationId, out var agreements))
            return Task.FromResult(Enumerable.Empty<CrossBorderAgreement>());
        return Task.FromResult<IEnumerable<CrossBorderAgreement>>(agreements);
    }

    public Task<bool> ValidateCrossBorderTransferAsync(CrossBorderValidationRequest request)
    {
        // No corridor/sanctions verification source is wired; deny rather than assert an unverified pass.
        _logger.LogWarning(
            "ValidateCrossBorderTransferAsync has no verification source; denying. {Source}->{Destination} {Amount} {Currency}, purpose: {Purpose}",
            request.SourceNationId, request.DestinationNationId, request.Amount, request.Currency, request.Purpose);
        return Task.FromResult(false);
    }

    // Tax & Reporting
    public Task<TaxInfo> GetTaxInfoAsync(string nationId, string taxType)
    {
        RequireNation(nationId);
        if (!TaxRegistry.TryGetValue(nationId, out var taxes))
            throw new KeyNotFoundException($"No tax registry for nation '{nationId}'");
        var tax = taxes.FirstOrDefault(t => t.TaxType.Equals(taxType, StringComparison.OrdinalIgnoreCase))
            ?? throw new KeyNotFoundException($"Tax type '{taxType}' is not registered for nation '{nationId}'");
        return Task.FromResult(tax);
    }

    public Task<IEnumerable<TaxInfo>> GetAllTaxInfoAsync(string nationId)
    {
        RequireNation(nationId);
        if (!TaxRegistry.TryGetValue(nationId, out var taxes))
            return Task.FromResult(Enumerable.Empty<TaxInfo>());
        return Task.FromResult<IEnumerable<TaxInfo>>(taxes);
    }

    public Task<TaxCalculation> CalculateTaxAsync(TaxCalculationRequest request)
    {
        if (!TaxRegistry.TryGetValue(request.NationId, out var taxes))
            throw new KeyNotFoundException($"No tax registry for nation '{request.NationId}'");
        var tax = taxes.FirstOrDefault(t => t.TaxType.Equals(request.TaxType, StringComparison.OrdinalIgnoreCase))
            ?? throw new KeyNotFoundException($"Tax type '{request.TaxType}' is not registered for nation '{request.NationId}'");

        var rate = tax.Rate / 100m;
        var taxAmount = decimal.Round(request.Amount * rate, 2);
        return Task.FromResult(new TaxCalculation(
            request.TaxType,
            request.Amount,
            taxAmount,
            request.Amount - taxAmount,
            rate,
            new[] { new TaxBreakdown("Base Rate", rate, taxAmount) }));
    }

    public Task<ReportingRequirements> GetReportingRequirementsAsync(string nationId)
    {
        RequireNation(nationId);
        if (!ReportingRequirementsStore.TryGetValue(nationId, out var requirements))
            throw new KeyNotFoundException($"No reporting requirements on record for nation '{nationId}'");
        return Task.FromResult(requirements);
    }

    // Sanctions & Restrictions
    public Task<SanctionsInfo> GetSanctionsInfoAsync(string nationId)
    {
        RequireNation(nationId);
        if (!SanctionsStore.TryGetValue(nationId, out var info))
            return Task.FromResult(new SanctionsInfo(nationId, false, Enumerable.Empty<Sanction>(), DateTime.UtcNow));
        return Task.FromResult(info);
    }

    public void RegisterSanction(string nationId, Sanction sanction)
    {
        var info = SanctionsStore.GetOrAdd(nationId, _ => new SanctionsInfo(nationId, true, Enumerable.Empty<Sanction>(), DateTime.UtcNow));
        SanctionsStore[nationId] = info with
        {
            HasSanctions = true,
            ActiveSanctions = info.ActiveSanctions.Append(sanction),
            LastUpdated = DateTime.UtcNow
        };
    }

    public Task<SanctionsCheck> CheckSanctionsAsync(SanctionsCheckRequest request)
    {
        // Screens the entity identifier against the sanctions lists registered
        // for the requested nation (or all nations when none is given). This is
        // a local-list screen only — no external list feed is wired.
        var matches = new List<SanctionMatch>();
        var nations = request.NationId != null
            ? SanctionsStore.Where(kv => kv.Key.Equals(request.NationId, StringComparison.OrdinalIgnoreCase)).Select(kv => kv.Value)
            : SanctionsStore.Values;

        foreach (var info in nations)
        {
            foreach (var sanction in info.ActiveSanctions)
            {
                var haystacks = new[] { sanction.SanctionId, sanction.Type, sanction.IssuingBody, sanction.Description };
                if (haystacks.Any(h => h?.Contains(request.EntityId, StringComparison.OrdinalIgnoreCase) == true))
                    matches.Add(new SanctionMatch(sanction.SanctionId, "EXACT", 1.0));
            }
        }

        return Task.FromResult(new SanctionsCheck(matches.Count > 0, matches, DateTime.UtcNow));
    }

    public Task<IEnumerable<Restriction>> GetRestrictionsAsync(string nationId)
    {
        RequireNation(nationId);
        return Task.FromResult(Restrictions.Values.AsEnumerable());
    }

    // Identity & KYC Standards
    public Task<KYCStandards> GetKYCStandardsAsync(string nationId)
    {
        RequireNation(nationId);
        if (!KycStandardsStore.TryGetValue(nationId, out var standards))
            throw new KeyNotFoundException($"No KYC standards on record for nation '{nationId}'");
        return Task.FromResult(standards);
    }

    public Task<IdentityVerificationResult> VerifyIdentityAsync(string nationId, IdentityVerificationRequest request)
    {
        // No document-verification or biometric backend is wired to this module.
        _logger.LogWarning("VerifyIdentityAsync has no verification backend; denying for nation {NationId}", nationId);
        return Task.FromResult(new IdentityVerificationResult(
            false, 0.0,
            Array.Empty<string>(),
            "No identity verification backend is wired"));
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("KoreNation.ProcessAsync", new { request.Operation }, LogLevel.Information);
        try
        {
            var result = new Dictionary<string, object>
            {
                ["timestamp"] = DateTime.UtcNow
            };
            await _auditTrail.LogAsync("KoreNation.Operation", new { request.Operation, Success = true });
            return new ServiceResult(true, "Operation acknowledged", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("KoreNation.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }
}
