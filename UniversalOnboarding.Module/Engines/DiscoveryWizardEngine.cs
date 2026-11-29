using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Template Discovery Wizard scoring engine (§14) — pure, deterministic
/// functions over the seeded catalogue. Maps wizard answers to a 0–100 score
/// per template:
///   kind/entity-kind match .......... 40
///   jurisdiction hint match ......... 15
///   capability coverage ............. 30
///   security tier ................... 10
///   topology suitability ............  5
/// Also owns the §14 question schema (<see cref="QuestionsFor"/>).
/// </summary>
public class DiscoveryWizardEngine
{
    /// <summary>Outcome of scoring one template against the wizard answers.</summary>
    public record ScoreResult(
        double Score,
        List<string> Reasons,
        List<string> RequestedCapabilities,
        List<string> CoveredCapabilities,
        List<string> MissingCapabilities);

    /// <summary>One question in the §14 discovery schema.</summary>
    public record WizardQuestion(
        string Key,
        string Prompt,
        /// <summary>choice | boolean | string | list | number</summary>
        string Type,
        List<string> Options,
        bool Required,
        /// <summary>Onboarding kinds the question applies to; empty = all kinds.</summary>
        List<string> AppliesToKinds);

    private static readonly StringComparer CI = StringComparer.OrdinalIgnoreCase;
    private static readonly List<string> NoOptions = new();
    private static readonly List<string> AllKinds = new();

    private static readonly Dictionary<string, int> TierRank = new(CI)
    {
        ["standard"] = 1,
        ["high"] = 2,
        ["sovereign"] = 3
    };

    /// <summary>Score a resolved template against the wizard answers (0–100).</summary>
    public ScoreResult ScoreTemplate(
        JsonObject answers, TemplateEntity template, TemplateResolver.ResolvedTemplate resolved)
    {
        var reasons = new List<string>();
        double score = 0;

        // ---- kind / entity-kind match (40) ----
        var kind = Str(answers, "kind", "entityKind", "entity_kind")?.ToUpperInvariant();
        var subtype = Str(answers, "subtype", "entitySubtype", "entity_subtype");
        var kinds = resolved.Chain
            .SelectMany(t => TemplateResolver.ParseStringList(t.EntityKindsJson))
            .ToHashSet(CI);
        if (kind is null)
        {
            score += 20;
            reasons.Add("kind: not specified — neutral 20/40");
        }
        else if (kinds.Contains(kind))
        {
            score += 30;
            reasons.Add($"kind: {kind} supported by template (+30)");
            if (subtype is null)
            {
                score += 10;
                reasons.Add("subtype: not specified — full kind credit (+10)");
            }
            else if (template.TemplateKey.Contains(subtype, StringComparison.OrdinalIgnoreCase)
                     || template.Name.Contains(subtype, StringComparison.OrdinalIgnoreCase))
            {
                score += 10;
                reasons.Add($"subtype: '{subtype}' matches '{template.TemplateKey}' (+10)");
            }
            else
            {
                reasons.Add($"subtype: '{subtype}' does not match '{template.TemplateKey}' (+0)");
            }
        }
        else
        {
            reasons.Add($"kind: {kind} not in template entity kinds [{string.Join(", ", kinds)}] (+0)");
        }

        // ---- jurisdiction hint match (15) ----
        var jurisdiction = Str(answers, "jurisdiction");
        if (jurisdiction is null)
        {
            score += 8;
            reasons.Add("jurisdiction: not specified — neutral 8/15");
        }
        else if (template.JurisdictionKey is not null
                 && string.Equals(template.JurisdictionKey, jurisdiction, StringComparison.OrdinalIgnoreCase))
        {
            score += 15;
            reasons.Add($"jurisdiction: {jurisdiction} matches template hint (+15)");
        }
        else if (template.JurisdictionKey is null)
        {
            score += 10;
            reasons.Add("jurisdiction: template is jurisdiction-agnostic (+10)");
        }
        else
        {
            reasons.Add($"jurisdiction: {jurisdiction} conflicts with template hint '{template.JurisdictionKey}' (+0)");
        }

        // ---- capability coverage (30) ----
        var requested = RequestedCapabilities(answers);
        var covered = requested.Where(c => resolved.Capabilities.Contains(c, CI)).ToList();
        var missing = requested.Where(c => !resolved.Capabilities.Contains(c, CI)).ToList();
        if (requested.Count == 0)
        {
            score += 15;
            reasons.Add("capabilities: none requested — neutral 15/30");
        }
        else
        {
            var pts = Math.Round(30.0 * covered.Count / requested.Count, 2);
            score += pts;
            reasons.Add($"capabilities: {covered.Count}/{requested.Count} requested covered (+{pts})");
            foreach (var m in missing)
                reasons.Add($"capabilities: '{m}' requested but not covered (+0)");
        }

        // ---- security tier (10) ----
        var wantTier = Str(answers, "securityTier", "security_tier");
        if (wantTier is null)
        {
            score += 6;
            reasons.Add("securityTier: not specified — neutral 6/10");
        }
        else
        {
            var have = TierRank.GetValueOrDefault(resolved.SecurityTier, 1);
            var want = TierRank.GetValueOrDefault(wantTier, 1);
            if (have >= want)
            {
                score += 10;
                reasons.Add($"securityTier: '{resolved.SecurityTier}' meets requested '{wantTier}' (+10)");
            }
            else
            {
                var pts = Math.Round(10.0 * have / want, 2);
                score += pts;
                reasons.Add($"securityTier: '{resolved.SecurityTier}' below requested '{wantTier}' (+{pts})");
            }
        }

        // ---- topology suitability (5) ----
        var residency = Str(answers, "dataResidency", "data_residency");
        var needsDedicated =
            Bool(answers, "holdsCustomerFunds", "customerFunds", "customer_funds", "sovereignty", "sovereign")
            || string.Equals(residency, "sovereign", StringComparison.OrdinalIgnoreCase)
            || string.Equals(residency, "in-country", StringComparison.OrdinalIgnoreCase);
        if (needsDedicated)
        {
            var (pts, note) = resolved.DatabaseTopology switch
            {
                "dedicated" or "database_per_tenant" => (5.0, "dedicated-capable topology — preferred"),
                "tenant_schema" => (3.0, "schema isolation — partial fit for customer-funds/sovereign workloads"),
                _ => (0.0, "shared topology — unsuitable for customer-funds/sovereign workloads")
            };
            score += pts;
            reasons.Add($"topology: '{resolved.DatabaseTopology}' {note} (+{pts})");
        }
        else
        {
            score += 5;
            reasons.Add($"topology: '{resolved.DatabaseTopology}' — no dedicated-isolation requirement (+5)");
        }

        return new ScoreResult(Math.Round(score, 2), reasons, requested, covered, missing);
    }

    /// <summary>
    /// Map answer flags to capability registry keys. Explicit
    /// answers["capabilities"] / ["requiredCapabilities"] entries pass through.
    /// </summary>
    public List<string> RequestedCapabilities(JsonObject answers)
    {
        var requested = new HashSet<string>(CI);
        if (Bool(answers, "payments")) requested.Add("payments");
        if (Bool(answers, "settlement")) requested.Add("settlement");
        if (Bool(answers, "treasury")) requested.Add("treasury");
        if (Bool(answers, "custody")) requested.Add("custody");
        if (Bool(answers, "digitalAssets", "digital_assets")) requested.Add("digital-assets");
        if (Bool(answers, "rtgs")) requested.Add("rtgs-connectivity");
        if (Bool(answers, "swift")) requested.Add("swift-messaging");
        if (Bool(answers, "iso20022", "iso_20022")) requested.Add("iso20022");
        if (Bool(answers, "regulatoryReporting", "regulatory_reporting")) requested.Add("regulatory-reporting");
        // Holding customer funds implies segregated ledger + beneficiary management.
        if (Bool(answers, "holdsCustomerFunds", "customerFunds", "customer_funds"))
        {
            requested.Add("ledger-management");
            requested.Add("beneficiary-management");
        }
        foreach (var cap in StrList(answers, "capabilities", "requiredCapabilities", "required_capabilities"))
            requested.Add(cap);
        return requested.ToList();
    }

    /// <summary>The §14 question schema, optionally filtered to a kind.</summary>
    public List<WizardQuestion> QuestionsFor(string? kind)
    {
        var k = kind?.Trim().ToUpperInvariant();
        return AllQuestions
            .Where(q => q.AppliesToKinds.Count == 0 || k is null || q.AppliesToKinds.Contains(k))
            .ToList();
    }

    private static readonly List<string> Kinds = new()
    {
        "USER", "TENANT", "KINGDOM", "COUNTRY", "BANK", "VENDOR",
        "ENTITY", "BENEFICIARY", "REGULATOR", "KORENATION_ENTITY", "USETTL"
    };

    private static readonly List<WizardQuestion> AllQuestions = new()
    {
        new("kind", "What are you creating?", "choice", Kinds, true, AllKinds),
        new("purpose", "Why are you creating it — primary objective?", "string", NoOptions, false, AllKinds),
        new("subtype", "Entity subtype (e.g. commercial-bank, spv, central-bank)?", "string", NoOptions, false, AllKinds),
        new("jurisdiction", "Primary jurisdiction?", "choice",
            new List<string> { "ZA", "GB", "KE", "NG", "AE", "EU", "GLOBAL" }, true, AllKinds),
        new("markets", "Which markets will it operate in?", "list", NoOptions, false, AllKinds),
        new("currencies", "Which currencies must it support?", "list", NoOptions, false, AllKinds),
        new("holdsCustomerFunds", "Will it hold customer funds?", "boolean", NoOptions, false, AllKinds),
        new("payments", "Does it require payment initiation/execution rails?", "boolean", NoOptions, false, AllKinds),
        new("settlement", "Does it require multi-rail settlement orchestration?", "boolean", NoOptions, false, AllKinds),
        new("treasury", "Does it require treasury, liquidity or nostro management?", "boolean", NoOptions, false, AllKinds),
        new("custody", "Does it require custody of assets?", "boolean", NoOptions, false,
            new List<string> { "BANK", "ENTITY", "REGULATOR", "COUNTRY", "KINGDOM", "KORENATION_ENTITY" }),
        new("regulatoryReporting", "Must it produce regulator-mandated reporting?", "boolean", NoOptions, false, AllKinds),
        new("rtgs", "Does it require RTGS membership/connectivity?", "boolean", NoOptions, false,
            new List<string> { "BANK", "REGULATOR", "COUNTRY", "KINGDOM" }),
        new("swift", "Does it require SWIFT messaging?", "boolean", NoOptions, false,
            new List<string> { "BANK", "ENTITY", "REGULATOR" }),
        new("iso20022", "Does it require ISO 20022 (PACS/PAIN/CAMT) messaging?", "boolean", NoOptions, false, AllKinds),
        new("digitalAssets", "Does it require digital-asset treasury/bridge capabilities?", "boolean", NoOptions, false,
            new List<string> { "BANK", "ENTITY", "REGULATOR", "COUNTRY", "KINGDOM", "KORENATION_ENTITY" }),
        new("apis", "Which external APIs/integrations are required?", "list", NoOptions, false, AllKinds),
        new("userVolume", "Expected user volume?", "number", NoOptions, false, AllKinds),
        new("transactionVolume", "Expected transaction volume per day?", "number", NoOptions, false, AllKinds),
        new("dataResidency", "Data residency requirement?", "choice",
            new List<string> { "any", "in-country", "sovereign" }, false, AllKinds),
        new("securityTier", "Required security tier?", "choice",
            new List<string> { "standard", "high", "sovereign" }, false, AllKinds),
        new("existingInfrastructure", "Existing infrastructure to integrate with?", "list", NoOptions, false, AllKinds),
        new("capabilities", "Explicit capability keys required (optional, bypasses inference)?", "list", NoOptions, false, AllKinds),
    };

    // ---------- answer readers (tolerant of camelCase / snake_case) ----------

    public static string? Str(JsonObject answers, params string[] keys)
    {
        foreach (var k in keys)
            if (answers[k] is JsonValue v
                && v.TryGetValue<string>(out var s)
                && !string.IsNullOrWhiteSpace(s))
                return s;
        return null;
    }

    public static bool Bool(JsonObject answers, params string[] keys)
    {
        foreach (var k in keys)
        {
            if (answers[k] is not JsonValue v) continue;
            if (v.TryGetValue<bool>(out var b)) return b;
            if (v.TryGetValue<string>(out var s) && bool.TryParse(s, out var parsed)) return parsed;
        }
        return false;
    }

    public static List<string> StrList(JsonObject answers, params string[] keys)
    {
        var list = new List<string>();
        foreach (var k in keys)
        {
            if (answers[k] is JsonArray arr)
                foreach (var item in arr)
                    if (item is JsonValue v && v.TryGetValue<string>(out var s) && !string.IsNullOrWhiteSpace(s))
                        list.Add(s);
            if (answers[k] is JsonValue v2 && v2.TryGetValue<string>(out var single) && !string.IsNullOrWhiteSpace(single))
                list.Add(single);
        }
        return list;
    }
}
