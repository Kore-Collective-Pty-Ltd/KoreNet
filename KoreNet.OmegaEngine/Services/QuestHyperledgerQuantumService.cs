using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.OmegaEngine.Services;

/// <summary>
/// QUEST Hyperledger Quantum — spec-backed sovereign registry (v3.0.0).
/// </summary>
/// <remarks>
/// Loads <c>config/quest/quest-hyperledger-quantum-001.json</c> and exposes the
/// declared liquidity pools, payment rails, insurance wrap, KoreChain
/// integration, compliance policy, smart-contract profile, dashboard contract
/// and deployment registry. Registry reads are declared spec values — never
/// live balances — and every claim is labelled as such.
///
/// Governance posture (machine law — fail-closed, visible, auditable):
/// the spec fails closed when missing, unreadable or structurally invalid;
/// the multi-asset converter requires a declared FX feed
/// (<c>QUEST_FX_RATES_JSON</c>/<c>QUEST_FX_RATES_PATH</c>) and reports
/// RATE_FEED_UNAVAILABLE rather than inventing prices; settlement slips are
/// sealed evidence artifacts recording intent only — money movement remains
/// runbook-gated.
/// </remarks>
public sealed class QuestHyperledgerQuantumService
{
    public const string SpecConfigurationId = "QUEST-HYPERLEDGER-QUANTUM-001";

    private static readonly string[] RequiredSections =
    [
        "system", "liquidityArchitecture", "insurance", "koreIntegration",
        "compliance", "smartContracts", "dashboard", "deployment",
    ];

    private static readonly string[] RequiredCoverageKeys =
        ["transactionFailure", "cyberRisk", "custodialBreach", "regulatoryDispute"];

    private static readonly string[] PoolGroups = ["crypto", "fiat", "commodities", "bonds"];
    private static readonly string[] RailGroups = ["traditional", "digital", "blockchain"];

    public sealed record CheckResult(string Check, bool Passed, string Detail, string? RecommendedAction);

    public sealed record DiagnosticsReport(
        string SpecId,
        string Overall,
        int FailureCount,
        IReadOnlyList<CheckResult> Checks,
        string TimestampUtc)
    {
        public static DiagnosticsReport FailClosed(string reason, IReadOnlyList<CheckResult> checks) =>
            new(SpecConfigurationId, "FAIL", Math.Max(1, checks.Count(c => !c.Passed)),
                checks.Count == 0
                    ? [new CheckResult("spec_load", false, reason, "Restore config/quest/quest-hyperledger-quantum-001.json")]
                    : checks,
                DateTimeOffset.UtcNow.ToString("O"));
    }

    public sealed record ConversionQuote(
        string Status,
        string From,
        string To,
        decimal Amount,
        decimal? Rate,
        decimal? Converted,
        string CorrelationId,
        string TimestampUtc,
        string? Reason = null);

    public sealed record SettlementSlip(
        string SlipId,
        string Reference,
        string CorrelationId,
        string IssuedUtc,
        string Originator,
        string Beneficiary,
        decimal Amount,
        string Currency,
        string Rail,
        string SovereignSeal,
        string Status);

    /// <summary>Resolve the spec path: env override, else walk upward for the repo config artifact.</summary>
    public static string ResolveSpecPath()
    {
        var env = Environment.GetEnvironmentVariable("QUEST_HYPERLEDGER_SPEC_PATH");
        if (!string.IsNullOrWhiteSpace(env))
            return env;

        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null)
        {
            var candidate = Path.Combine(dir.FullName, "config", "quest", "quest-hyperledger-quantum-001.json");
            if (File.Exists(candidate))
                return candidate;
            dir = dir.Parent;
        }
        return Path.Combine("config", "quest", "quest-hyperledger-quantum-001.json");
    }

    /// <summary>Load the spec document. Fails closed: throws on any unreadable/invalid input.</summary>
    public JsonDocument LoadSpec(string? path = null)
    {
        var specPath = path ?? ResolveSpecPath();
        if (!File.Exists(specPath))
            throw new FileNotFoundException(
                $"QUEST Hyperledger Quantum spec not found at {specPath}. " +
                "Set QUEST_HYPERLEDGER_SPEC_PATH or restore the config artifact.", specPath);

        JsonDocument doc;
        try
        {
            doc = JsonDocument.Parse(File.ReadAllText(specPath));
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException($"QUEST Hyperledger Quantum spec unreadable: {ex.Message}", ex);
        }

        var root = doc.RootElement;
        if (root.ValueKind != JsonValueKind.Object)
            throw new InvalidOperationException("QUEST Hyperledger Quantum spec is not a JSON object");
        if (!root.TryGetProperty("configurationId", out var cfg) ||
            cfg.GetString() != SpecConfigurationId)
            throw new InvalidOperationException(
                $"Unexpected configurationId '{cfg.GetString()}'; expected '{SpecConfigurationId}'");
        foreach (var section in RequiredSections)
        {
            if (!root.TryGetProperty(section, out var el) || el.ValueKind != JsonValueKind.Object)
                throw new InvalidOperationException($"Spec missing required section '{section}'");
        }
        return doc;
    }

    /// <summary>
    /// Spec-integrity diagnostics — PASS/FAIL per check with details and
    /// recommended actions, matching the quest-diagnostics contract.
    /// </summary>
    public DiagnosticsReport RunDiagnostics(string? path = null)
    {
        var checks = new List<CheckResult>();
        JsonDocument spec;
        try
        {
            spec = LoadSpec(path);
        }
        catch (Exception ex)
        {
            checks.Add(new CheckResult("spec_load", false, ex.Message,
                "Restore config/quest/quest-hyperledger-quantum-001.json"));
            return DiagnosticsReport.FailClosed(ex.Message, checks);
        }

        using (spec)
        {
            var root = spec.RootElement;
            var liquidity = root.GetProperty("liquidityArchitecture");
            var pools = liquidity.GetProperty("smartContractPools");
            checks.Add(new CheckResult(
                "smart_contract_pools",
                PoolGroups.All(g => pools.TryGetProperty(g, out var a) && a.ValueKind == JsonValueKind.Array && a.GetArrayLength() > 0),
                $"groups=[{string.Join(",", pools.EnumerateObject().Select(p => p.Name))}]",
                "Restore missing pool groups in the config artifact"));

            var rails = liquidity.GetProperty("paymentRails");
            checks.Add(new CheckResult(
                "payment_rails",
                RailGroups.All(g => rails.TryGetProperty(g, out var a) && a.ValueKind == JsonValueKind.Array && a.GetArrayLength() > 0),
                $"groups=[{string.Join(",", rails.EnumerateObject().Select(p => p.Name))}]",
                "Declare the missing rail group in liquidityArchitecture.paymentRails"));

            var coverage = root.GetProperty("insurance").GetProperty("coverage");
            checks.Add(new CheckResult(
                "insurance_coverage",
                RequiredCoverageKeys.All(k => coverage.TryGetProperty(k, out _)),
                $"coverageKeys=[{string.Join(",", coverage.EnumerateObject().Select(p => p.Name))}]",
                "Restore missing insurance.coverage keys"));

            var compliance = root.GetProperty("compliance");
            checks.Add(new CheckResult(
                "compliance_policy",
                compliance.TryGetProperty("preTrade", out var pre) && pre.GetArrayLength() > 0
                    && compliance.TryGetProperty("postTrade", out var post) && post.GetArrayLength() > 0
                    && compliance.TryGetProperty("reporting", out var rep) && rep.GetArrayLength() > 0,
                "preTrade/postTrade/reporting declared",
                "Declare the missing compliance control list"));

            var sc = root.GetProperty("smartContracts");
            checks.Add(new CheckResult(
                "smart_contracts",
                sc.TryGetProperty("features", out var feats) && feats.GetArrayLength() > 0
                    && sc.TryGetProperty("security", out _),
                $"type={sc.GetProperty("type").GetString()} features={feats.GetArrayLength()}",
                "Restore smartContracts features/security"));

            var dash = root.GetProperty("dashboard");
            checks.Add(new CheckResult(
                "dashboard_contract",
                dash.TryGetProperty("features", out var df) && df.GetArrayLength() > 0
                    && dash.TryGetProperty("access", out var da) && da.GetArrayLength() > 0,
                "features/access declared",
                "Restore dashboard features/access lists"));

            var dep = root.GetProperty("deployment");
            checks.Add(new CheckResult(
                "deployment_registry",
                dep.TryGetProperty("exchanges", out var ex) && ex.GetArrayLength() > 0
                    && dep.TryGetProperty("banks", out var bk) && bk.GetArrayLength() > 0
                    && dep.TryGetProperty("sovereign", out var sv) && sv.GetArrayLength() > 0,
                $"phase={dep.GetProperty("phase").GetString()}",
                "Restore deployment target lists"));
        }

        var failures = checks.Count(c => !c.Passed);
        return new DiagnosticsReport(
            SpecConfigurationId,
            failures == 0 ? "PASS" : "FAIL",
            failures,
            checks,
            DateTimeOffset.UtcNow.ToString("O"));
    }

    /// <summary>Declared FX feed — empty when unconfigured; never invented.</summary>
    public IReadOnlyDictionary<string, decimal> LoadFxRates()
    {
        var inline = Environment.GetEnvironmentVariable("QUEST_FX_RATES_JSON");
        if (!string.IsNullOrWhiteSpace(inline))
            return ParseRates(inline);
        var path = Environment.GetEnvironmentVariable("QUEST_FX_RATES_PATH");
        if (!string.IsNullOrWhiteSpace(path) && File.Exists(path))
            return ParseRates(File.ReadAllText(path));
        return new Dictionary<string, decimal>(StringComparer.Ordinal);
    }

    private static Dictionary<string, decimal> ParseRates(string json)
    {
        using var doc = JsonDocument.Parse(json);
        var rates = new Dictionary<string, decimal>(StringComparer.Ordinal);
        foreach (var p in doc.RootElement.EnumerateObject())
        {
            if (p.Value.TryGetDecimal(out var rate))
                rates[p.Name.ToUpperInvariant()] = rate;
        }
        return rates;
    }

    /// <summary>
    /// Multi-asset conversion quote against the declared FX feed. Identity for
    /// same-asset; RATE_FEED_UNAVAILABLE when the pair has no declared rate.
    /// </summary>
    public ConversionQuote Convert(decimal amount, string from, string to, string? correlationId = null)
    {
        var cid = correlationId ?? $"QHQ-{Guid.NewGuid():N}".ToUpperInvariant();
        var ts = DateTimeOffset.UtcNow.ToString("O");
        var f = from.ToUpperInvariant();
        var t = to.ToUpperInvariant();

        if (amount <= 0)
            return new ConversionQuote("REJECTED", f, t, amount, null, null, cid, ts, "amount must be positive");
        if (f == t)
            return new ConversionQuote("QUOTED", f, t, amount, 1m, amount, cid, ts);

        var rates = LoadFxRates();
        if (rates.TryGetValue($"{f}/{t}", out var rate))
            return new ConversionQuote("QUOTED", f, t, amount, rate, amount * rate, cid, ts);
        if (rates.TryGetValue($"{t}/{f}", out var inverse) && inverse != 0)
            return new ConversionQuote("QUOTED", f, t, amount, 1m / inverse, amount / inverse, cid, ts);

        return new ConversionQuote(
            "RATE_FEED_UNAVAILABLE", f, t, amount, null, null, cid, ts,
            "No declared FX rate for this pair. Configure QUEST_FX_RATES_JSON or QUEST_FX_RATES_PATH.");
    }

    /// <summary>
    /// Whether a rail is declared in the spec paymentRails registry.
    /// </summary>
    public bool RailDeclared(string rail, string? path = null)
    {
        using var spec = LoadSpec(path);
        var rails = spec.RootElement
            .GetProperty("liquidityArchitecture")
            .GetProperty("paymentRails");
        foreach (var group in RailGroups)
        {
            if (!rails.TryGetProperty(group, out var arr) || arr.ValueKind != JsonValueKind.Array)
                continue;
            foreach (var item in arr.EnumerateArray())
            {
                if (string.Equals(item.GetString(), rail, StringComparison.OrdinalIgnoreCase))
                    return true;
            }
        }
        return false;
    }

    /// <summary>
    /// Generate a sealed settlement-slip artifact recording settlement intent.
    /// Fails closed on undeclared rails or invalid input; the slip authorises
    /// nothing — money movement requires the applicable governed runbook.
    /// </summary>
    public SettlementSlip CreateSettlementSlip(
        string originator,
        string beneficiary,
        decimal amount,
        string currency,
        string rail,
        string? reference = null,
        string? correlationId = null,
        string? specPath = null)
    {
        if (string.IsNullOrWhiteSpace(originator) || string.IsNullOrWhiteSpace(beneficiary))
            throw new InvalidOperationException("originator and beneficiary are required");
        if (amount <= 0)
            throw new InvalidOperationException("amount must be positive");
        if (string.IsNullOrWhiteSpace(currency))
            throw new InvalidOperationException("currency is required");
        if (!RailDeclared(rail, specPath))
            throw new InvalidOperationException(
                $"rail '{rail}' is not declared in the spec paymentRails registry");

        var slipId = $"QSLIP-{Guid.NewGuid():N}".ToUpperInvariant();
        var issued = DateTimeOffset.UtcNow.ToString("O");
        var seal = System.Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes($"{slipId}|{originator}|{beneficiary}|{amount}|{currency}|{rail}|{issued}"))).ToLowerInvariant();

        return new SettlementSlip(
            slipId,
            reference ?? slipId,
            correlationId ?? $"QHQ-{Guid.NewGuid():N}".ToUpperInvariant(),
            issued,
            originator,
            beneficiary,
            amount,
            currency.ToUpperInvariant(),
            rail,
            seal,
            "RECORDED_INTENT");
    }
}
