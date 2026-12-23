using System.Text.Json.Nodes;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Beneficiary onboarding domain rules (§22) — pure, deterministic, unit-testable.
///
/// Payload contract (camelCase JsonObject):
///   name           — beneficiary legal/display name (required)
///   type           — individual | entity | wallet (subtype)
///   jurisdiction   — ISO-3166 alpha-2 of the beneficiary
///   bank           — { name, bic, jurisdiction|country }
///   branch         — { code, routingNumber, jurisdiction|country }
///   accountNumber  — local account number (requires bic/swift when no iban)
///   iban           — international bank account number
///   bic | swift    — bank identifier code
///   routingNumber  — ACH/routing transit number (also accepted under branch)
///   wallet         — string address OR { address, network }
///   currency       — ISO-4217 settlement currency (required)
///   purpose        — payment purpose (required)
///   relationship   — payer ↔ beneficiary relationship
///   limits         — { perTransaction, daily, monthly, currency }
///   sanctions      — { hits, result, screenedAt, screenedBy } (written by screening)
///
/// Domain lifecycle maps onto the universal FSM (§9):
///   DRAFT→DRAFT, PENDING_VERIFICATION→VERIFYING, VERIFIED→AWAITING_APPROVAL,
///   APPROVED→APPROVED, ACTIVE→ACTIVE, RESTRICTED/SUSPENDED→same,
///   BLOCKED→RESTRICTED(reason=blocked), ARCHIVED→ARCHIVED.
/// </summary>
public static class BeneficiaryRulesEngine
{
    /// <summary>
    /// Jurisdictions under comprehensive sanctions programmes (§22).
    /// Any beneficiary or beneficiary-bank exposure here is CRITICAL.
    /// </summary>
    public static readonly IReadOnlySet<string> SanctionedJurisdictions =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "KP", "IR", "CU", "SY" };

    /// <summary>Purpose keywords that elevate risk to at least MEDIUM.</summary>
    private static readonly string[] HighRiskPurposeKeywords =
        { "cash", "crypto-mixing", "crypto mixing", "mixing", "tumbler" };

    /// <summary>Jurisdiction-bearing paths screened against the sanctioned set.</summary>
    private static readonly string[] JurisdictionPaths =
        { "jurisdiction", "bank.jurisdiction", "bank.country", "branch.jurisdiction", "branch.country" };

    /// <summary>
    /// Validate a beneficiary payload (§22). Fails closed: returns every breach
    /// so callers can surface the full error set.
    /// </summary>
    public static IReadOnlyList<string> ValidatePayload(JsonObject payload)
    {
        var errors = new List<string>();

        if (Str(payload, "name") is null)
            errors.Add("name is required");

        var hasIban = Str(payload, "iban") is not null || Str(payload, "bank.iban") is not null;
        var hasAccount = Str(payload, "accountNumber") is not null || Str(payload, "bank.accountNumber") is not null;
        var codes = BankCodes(payload);
        var hasBic = codes.Length > 0;
        if (codes.Length > 1)
            errors.Add("conflicting bank identifier codes");
        if (Str(payload, "swiftCode") is { } legacyCode &&
            !System.Text.RegularExpressions.Regex.IsMatch(legacyCode, @"\A[a-zA-Z]{6}[a-zA-Z0-9]{2}([a-zA-Z0-9]{3})?\z"))
            errors.Add("swiftCode must be an 8 or 11 character BIC");
        var hasWallet = WalletAddress(payload) is not null;
        if (!hasIban && !(hasAccount && hasBic) && !hasWallet)
            errors.Add("payment instrument required: provide iban, accountNumber+bic, or wallet");

        if (Str(payload, "currency") is null)
            errors.Add("currency is required");

        if (Str(payload, "purpose") is null)
            errors.Add("purpose is required");

        return errors;
    }

    /// <summary>
    /// Normalised beneficiary fingerprint (§22 duplicate detection):
    /// SHA-256 of lower(trim(iban|accountNumber)) + "|" + lower(trim(bic)) + "|" + lower(trim(wallet)).
    /// Case- and whitespace-insensitive so formatting variants collide.
    /// </summary>
    public static string Fingerprint(JsonObject payload)
    {
        var account = Str(payload, "iban") ?? Str(payload, "bank.iban")
                      ?? Str(payload, "accountNumber") ?? Str(payload, "bank.accountNumber") ?? string.Empty;
        var bic = BankCodes(payload).FirstOrDefault() ?? string.Empty;
        var wallet = WalletAddress(payload) ?? string.Empty;
        var material = $"{account}|{bic}|{wallet}".ToLowerInvariant();
        return DsmHasher.HashCanonical(material);
    }

    /// <summary>
    /// Beneficiary risk tier (§22). Precedence: CRITICAL &gt; HIGH &gt; MEDIUM &gt; LOW.
    ///   CRITICAL — sanctions hits &gt; 0, or beneficiary/bank/branch in a sanctioned jurisdiction.
    ///   HIGH     — duplicate fingerprint already exists in-flight or active.
    ///   MEDIUM   — high-risk purpose keywords (cash, crypto-mixing…) or missing relationship.
    ///   LOW      — otherwise.
    /// </summary>
    public static string RiskScore(JsonObject payload, bool duplicateExists, int sanctionsHits)
    {
        var sanctioned = JurisdictionPaths.Any(p =>
            Str(payload, p) is { } j && SanctionedJurisdictions.Contains(j));
        if (sanctionsHits > 0 || sanctioned) return "CRITICAL";
        if (duplicateExists) return "HIGH";

        var purpose = Str(payload, "purpose") ?? string.Empty;
        if (HighRiskPurposeKeywords.Any(k => purpose.Contains(k, StringComparison.OrdinalIgnoreCase))
            || Str(payload, "relationship") is null)
            return "MEDIUM";

        return "LOW";
    }

    // The v1 intake calls this field swiftCode. Use the same aliases during
    // validation and duplicate detection. A routing number is not a BIC.
    private static string[] BankCodes(JsonObject payload) =>
        new[] { "bic", "swift", "bank.bic", "swiftCode" }
            .Select(key => Str(payload, key)).OfType<string>()
            .Select(code => code.Length == 11 && code.EndsWith("XXX", StringComparison.OrdinalIgnoreCase)
                ? code[..8] : code)
            .Distinct(StringComparer.OrdinalIgnoreCase).ToArray();

    /// <summary>Extract a non-empty trimmed string at a dotted path, else null.</summary>
    private static string? Str(JsonObject node, string path)
    {
        JsonNode? cur = node;
        foreach (var seg in path.Split('.'))
        {
            if (cur is not JsonObject o) return null;
            cur = o[seg];
        }
        return cur is JsonValue v && v.TryGetValue<string>(out var s) && !string.IsNullOrWhiteSpace(s)
            ? s.Trim()
            : null;
    }

    /// <summary>Wallet address as a plain string or wallet.address / walletAddress.</summary>
    private static string? WalletAddress(JsonObject payload)
        => Str(payload, "wallet")
           ?? Str(payload, "wallet.address")
           ?? Str(payload, "walletAddress");
}
