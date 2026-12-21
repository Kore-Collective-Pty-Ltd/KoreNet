using System.Text.Json.Nodes;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Vendor onboarding assessment engine (§19) — pure, deterministic, unit-testable.
/// Validates vendor payloads, classifies the vendor tier
/// (Strategic | Critical | High | Medium | Low) from spend, data-access and
/// criticality signals, derives the required review battery (KYV, sanctions,
/// compliance, security review, third-party risk, privacy review) and scores
/// payload completeness for the onboarding wizard.
/// </summary>
public sealed class VendorAssessmentEngine
{
    /// <summary>Vendor criticality tiers, ordered least → most severe.</summary>
    public enum VendorTier { Low = 0, Medium = 1, High = 2, Critical = 3, Strategic = 4 }

    public const string ReviewKyv = "kyv";
    public const string ReviewSanctions = "sanctions";
    public const string ReviewCompliance = "compliance";
    public const string ReviewSecurity = "security_review";
    public const string ReviewThirdPartyRisk = "third_party_risk";
    public const string ReviewPrivacy = "privacy_review";

    /// <summary>Closed set of review types the vendor domain recognises.</summary>
    public static readonly IReadOnlyList<string> AllReviewTypes = new[]
    {
        ReviewKyv, ReviewSanctions, ReviewCompliance,
        ReviewSecurity, ReviewThirdPartyRisk, ReviewPrivacy
    };

    /// <summary>
    /// Deterministic tier → required-review mapping. Strategic and Critical
    /// vendors get the full battery; privacy_review is conditional on the data
    /// access profile for every tier below Critical (see <see cref="RequiredReviews"/>).
    /// </summary>
    private static readonly IReadOnlyDictionary<VendorTier, string[]> BaseReviews =
        new Dictionary<VendorTier, string[]>
        {
            [VendorTier.Strategic] = new[]
            {
                ReviewKyv, ReviewSanctions, ReviewCompliance,
                ReviewSecurity, ReviewThirdPartyRisk, ReviewPrivacy
            },
            [VendorTier.Critical] = new[]
            {
                ReviewKyv, ReviewSanctions, ReviewCompliance,
                ReviewSecurity, ReviewThirdPartyRisk, ReviewPrivacy
            },
            [VendorTier.High] = new[]
            {
                ReviewKyv, ReviewSanctions, ReviewCompliance,
                ReviewSecurity, ReviewThirdPartyRisk
            },
            [VendorTier.Medium] = new[]
            {
                ReviewKyv, ReviewSanctions, ReviewCompliance, ReviewThirdPartyRisk
            },
            [VendorTier.Low] = new[] { ReviewKyv, ReviewSanctions }
        };

    // ---------- payload access helpers ----------

    private static JsonNode? Node(JsonObject payload, string path)
    {
        JsonNode? node = payload;
        foreach (var part in path.Split('.'))
        {
            if (node is not JsonObject obj || !obj.TryGetPropertyValue(part, out node))
                return null;
        }
        return node;
    }

    private static string Str(JsonObject payload, params string[] paths)
    {
        foreach (var path in paths)
            if (Node(payload, path) is JsonValue v && v.TryGetValue<string>(out var s)
                && !string.IsNullOrWhiteSpace(s))
                return s;
        return string.Empty;
    }

    private static bool Flag(JsonObject payload, params string[] paths)
    {
        foreach (var path in paths)
            if (Node(payload, path) is JsonValue v && v.TryGetValue<bool>(out var b) && b)
                return true;
        return false;
    }

    private static decimal Money(JsonObject payload, params string[] paths)
    {
        foreach (var path in paths)
        {
            if (Node(payload, path) is not JsonValue v) continue;
            if (v.TryGetValue<decimal>(out var d)) return d;
            if (v.TryGetValue<double>(out var dbl)) return (decimal)dbl;
            if (v.TryGetValue<int>(out var i)) return i;
            if (v.TryGetValue<long>(out var l)) return l;
        }
        return 0m;
    }

    /// <summary>True when the node is any JSON numeric (int/long/double/decimal-backed).</summary>
    private static bool HasNum(JsonNode? node)
        => node is JsonValue v && (v.TryGetValue<decimal>(out _) || v.TryGetValue<double>(out _)
            || v.TryGetValue<int>(out _) || v.TryGetValue<long>(out _) || v.TryGetValue<float>(out _));

    private static JsonArray Arr(JsonObject payload, params string[] paths)
    {
        foreach (var path in paths)
            if (Node(payload, path) is JsonArray arr)
                return arr;
        return new JsonArray();
    }

    private static bool DataAccessIs(JsonObject payload, params string[] levels)
    {
        var da = Str(payload, "dataAccess", "criticality.dataAccess", "privacy.dataAccess");
        return levels.Any(l => string.Equals(l, da, StringComparison.OrdinalIgnoreCase));
    }

    /// <summary>Owners may live under ownership.owners[] or top-level owners[].</summary>
    private static JsonArray Owners(JsonObject payload)
        => Arr(payload, "ownership.owners", "owners");

    // ---------- validation ----------

    /// <summary>
    /// Payload validation (§19). Returns a list of human-readable errors;
    /// an empty list means the payload is valid. Fail closed — anything
    /// missing or malformed is an error, never a default.
    /// </summary>
    public List<string> ValidatePayload(JsonObject payload)
    {
        var errors = new List<string>();
        if (payload is null) { errors.Add("payload is required"); return errors; }

        if (string.IsNullOrWhiteSpace(Str(payload, "legalName", "identity.legalName")))
            errors.Add("legalName is required");

        var jurisdictions = Arr(payload, "jurisdictions");
        if (jurisdictions.Count == 0
            || jurisdictions.Any(j => j is not JsonValue v || !v.TryGetValue<string>(out var s) || string.IsNullOrWhiteSpace(s)))
            errors.Add("jurisdictions must be a non-empty array of jurisdiction codes");

        var services = Arr(payload, "services");
        if (services.Count == 0
            || services.Any(s => s is not JsonValue v || !v.TryGetValue<string>(out var str) || string.IsNullOrWhiteSpace(str)))
            errors.Add("services must be a non-empty array");

        var owners = Owners(payload);
        if (owners.Count == 0)
        {
            errors.Add("ownership must list at least one owner (ownership.owners[] or owners[])");
        }
        else
        {
            for (var i = 0; i < owners.Count; i++)
            {
                if (owners[i] is not JsonObject owner
                    || string.IsNullOrWhiteSpace(Str(owner, "name")))
                    errors.Add($"owners[{i}].name is required");
            }
        }

        if (Flag(payload, "paymentRelevant"))
        {
            var banking = Node(payload, "banking") as JsonObject;
            if (banking is null)
            {
                errors.Add("banking info is required when paymentRelevant=true");
            }
            else
            {
                if (string.IsNullOrWhiteSpace(Str(banking, "bankName")))
                    errors.Add("banking.bankName is required when paymentRelevant=true");
                if (string.IsNullOrWhiteSpace(Str(banking, "accountHolder")))
                    errors.Add("banking.accountHolder is required when paymentRelevant=true");
                if (string.IsNullOrWhiteSpace(Str(banking, "iban"))
                    && string.IsNullOrWhiteSpace(Str(banking, "accountNumber")))
                    errors.Add("banking.iban or banking.accountNumber is required when paymentRelevant=true");
            }
        }

        return errors;
    }

    // ---------- tier classification ----------

    /// <summary>
    /// Deterministic tier classification (§19). Rules are evaluated most-severe
    /// first; the first matching rule wins. reviewScores may only escalate the
    /// tier (e.g. a sanctions hit floors the tier at High) — never downgrade it.
    /// </summary>
    /// <remarks>
    ///   Strategic : strategic==true OR annualSpend ≥ 10M
    ///   Critical  : criticalService==true OR (handlesPII AND annualSpend > 1M)
    ///               OR dataAccess == "regulated" OR annualSpend ≥ 5M
    ///   High      : annualSpend > 1M OR dataAccess ∈ {confidential, pii}
    ///               OR handlesPII OR privilegedAccess
    ///   Medium    : annualSpend > 100K OR dataAccess == "internal"
    ///               OR paymentRelevant OR any integrations declared
    ///   Low       : everything else
    /// </remarks>
    public VendorTier ClassifyTier(JsonObject payload, JsonObject? reviewScores = null)
    {
        var spend = Money(payload, "annualSpend", "criticality.annualSpend", "contracts.annualSpend");
        var pii = Flag(payload, "handlesPII", "privacy.handlesPII", "dataAccess.handlesPII");

        VendorTier tier;
        if (Flag(payload, "strategic", "strategicPartnership", "criticality.strategic")
            || spend >= 10_000_000m)
            tier = VendorTier.Strategic;
        else if (Flag(payload, "criticalService", "criticality.criticalService")
            || (pii && spend > 1_000_000m)
            || DataAccessIs(payload, "regulated")
            || spend >= 5_000_000m)
            tier = VendorTier.Critical;
        else if (spend > 1_000_000m
            || DataAccessIs(payload, "confidential", "pii")
            || pii
            || Flag(payload, "privilegedAccess", "security.privilegedAccess"))
            tier = VendorTier.High;
        else if (spend > 100_000m
            || DataAccessIs(payload, "internal")
            || Flag(payload, "paymentRelevant")
            || Arr(payload, "integrations").Count > 0)
            tier = VendorTier.Medium;
        else
            tier = VendorTier.Low;

        return (VendorTier)Math.Max((int)tier, (int)ReviewFloor(reviewScores));
    }

    private static VendorTier ReviewFloor(JsonObject? reviewScores)
    {
        if (reviewScores is null) return VendorTier.Low;

        VendorTier floor = VendorTier.Low;
        if (Money(reviewScores, "sanctionsHits") > 0m)
            floor = VendorTier.High;

        var overall = Str(reviewScores, "overallRisk", "riskRating");
        var byRating = overall.ToLowerInvariant() switch
        {
            "strategic" => VendorTier.Strategic,
            "critical" => VendorTier.Critical,
            "high" => VendorTier.High,
            "medium" => VendorTier.Medium,
            _ => VendorTier.Low
        };
        return (VendorTier)Math.Max((int)floor, (int)byRating);
    }

    /// <summary>
    /// Required review battery for a tier (§19). Strategic/Critical run all six
    /// reviews. High and Medium always run their base set and additionally pull
    /// in privacy_review when the vendor touches personal/confidential data
    /// (handlesPII or dataAccess ∈ {pii, confidential, regulated}). A null
    /// payload fails closed — privacy_review is required.
    /// </summary>
    public List<string> RequiredReviews(VendorTier tier, JsonObject? payload = null)
    {
        var required = BaseReviews[tier].ToList();
        if (!required.Contains(ReviewPrivacy) && PrivacyRelevant(payload))
            required.Add(ReviewPrivacy);
        return required;
    }

    private static bool PrivacyRelevant(JsonObject? payload)
    {
        if (payload is null) return true; // fail closed
        return Flag(payload, "handlesPII", "privacy.handlesPII", "privacy.processesPersonalData")
            || DataAccessIs(payload, "pii", "confidential", "regulated");
    }

    // ---------- completeness ----------

    /// <summary>
    /// Wizard completeness score 0–100 across the §19 sections: identity,
    /// ownership, services, jurisdictions, contacts, contracts, banking, tax,
    /// insurance, security, privacy, certifications, integrations. Sections
    /// that do not apply (e.g. banking when paymentRelevant=false) score full.
    /// </summary>
    public int CompletenessScore(JsonObject payload)
    {
        if (payload is null) return 0;
        var score = 0;

        // identity — 15
        if (!string.IsNullOrWhiteSpace(Str(payload, "legalName", "identity.legalName"))) score += 6;
        if (!string.IsNullOrWhiteSpace(Str(payload, "registrationNumber", "identity.registrationNumber"))) score += 3;
        if (!string.IsNullOrWhiteSpace(Str(payload, "country", "incorporationJurisdiction", "identity.country"))) score += 3;
        if (!string.IsNullOrWhiteSpace(Str(payload, "website", "identity.website"))) score += 3;

        // ownership — 10
        var owners = Owners(payload);
        if (owners.Count > 0) score += 6;
        if (owners.Count > 0 && owners.All(o => o is JsonObject ow
            && (HasNum(ow["ownershipPct"])
               || !string.IsNullOrWhiteSpace(Str(ow, "sharePercentage")))))
            score += 4;

        // services — 10 / jurisdictions — 8
        if (Arr(payload, "services").Count > 0) score += 10;
        if (Arr(payload, "jurisdictions").Count > 0) score += 8;

        // contacts — 5
        if (!string.IsNullOrWhiteSpace(Str(payload, "contact.email", "primaryContact.email"))) score += 3;
        if (!string.IsNullOrWhiteSpace(Str(payload, "contact.name", "primaryContact.name"))) score += 2;

        // contracts — 7
        if (Arr(payload, "contracts").Count > 0) score += 7;
        else if (Node(payload, "contract") is JsonObject c && c.Count > 0) score += 4;

        // banking — 10 (full marks when not payment-relevant)
        if (!Flag(payload, "paymentRelevant"))
        {
            score += 10;
        }
        else if (Node(payload, "banking") is JsonObject banking)
        {
            if (!string.IsNullOrWhiteSpace(Str(banking, "bankName"))) score += 3;
            if (!string.IsNullOrWhiteSpace(Str(banking, "accountHolder"))) score += 3;
            if (!string.IsNullOrWhiteSpace(Str(banking, "iban"))
                || !string.IsNullOrWhiteSpace(Str(banking, "accountNumber"))) score += 4;
        }

        // tax — 8
        if (!string.IsNullOrWhiteSpace(Str(payload, "taxId", "tax.taxId", "tax.vatNumber", "vatNumber"))) score += 8;

        // insurance — 7
        if (Node(payload, "insurance") is JsonObject ins && ins.Count > 0)
        {
            if (!string.IsNullOrWhiteSpace(Str(ins, "provider"))) score += 2;
            if (!string.IsNullOrWhiteSpace(Str(ins, "policyNumber"))) score += 3;
            if (HasNum(ins["coverageAmount"])) score += 2;
        }

        // security — 8
        if (Node(payload, "security") is JsonObject sec && sec.Count > 0)
        {
            if (Arr(sec, "certifications").Count > 0
                || !string.IsNullOrWhiteSpace(Str(sec, "certifications"))) score += 4;
            if (!string.IsNullOrWhiteSpace(Str(sec, "securityContact", "contact"))) score += 2;
            if (Flag(sec, "mfaEnforced") || !string.IsNullOrWhiteSpace(Str(sec, "soc2Report"))) score += 2;
        }

        // privacy — 6
        if (Node(payload, "privacy") is JsonObject priv && priv.Count > 0)
        {
            if (Flag(priv, "dpaSigned") || !string.IsNullOrWhiteSpace(Str(priv, "dpa"))) score += 3;
            if (!string.IsNullOrWhiteSpace(Str(priv, "privacyContact", "dpo"))) score += 3;
        }

        // certifications — 3 / integrations — 3
        if (Arr(payload, "certifications", "certificates").Count > 0) score += 3;
        if (Arr(payload, "integrations").Count > 0) score += 3;

        return Math.Clamp(score, 0, 100);
    }
}
