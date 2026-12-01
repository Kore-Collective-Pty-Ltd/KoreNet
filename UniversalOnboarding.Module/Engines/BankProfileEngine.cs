using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Bank onboarding profile payload (§18). Flexible nested sections travel as
/// JsonNode so correspondents, nostro/vostro accounts, branches and contacts
/// keep whatever structure the bank supplies.
/// </summary>
public record BankProfilePayload
{
    public string? LegalName { get; init; }
    public string? LicenceNumber { get; init; }
    public string? Regulator { get; init; }
    public string? Bic { get; init; }
    public string? Lei { get; init; }
    public List<string>? Jurisdictions { get; init; }
    public JsonNode? ClearingIds { get; init; }
    public JsonNode? RtgsMemberships { get; init; }
    public JsonNode? Correspondents { get; init; }
    public JsonNode? NostroAccounts { get; init; }
    public JsonNode? VostroAccounts { get; init; }
    public JsonNode? Branches { get; init; }
    public List<string>? Currencies { get; init; }
    public JsonNode? Products { get; init; }
    public JsonNode? Contacts { get; init; }
}

/// <summary>
/// Pure bank-profile validation engine (§18, §59). No I/O, no state.
/// BIC → ISO 9362 shape, LEI → ISO 17442 shape, provenance → closed set.
/// </summary>
public static class BankProfileEngine
{
    /// <summary>Closed provenance set (§59) — authority is never inferred.</summary>
    public static readonly IReadOnlySet<string> ProvenanceValues =
        new HashSet<string>(StringComparer.Ordinal)
        {
            "BANK_HOSTED", "KORENET_HOSTED", "THIRD_PARTY_HOSTED",
            "TEST", "SIMULATED", "PRODUCTION"
        };

    // ISO 9362: 4-letter institution + 2-letter country + 2-alnum location
    //           + optional 3-alnum branch.
    private static readonly Regex BicPattern = new(
        "^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$",
        RegexOptions.Compiled | RegexOptions.CultureInvariant);

    // ISO 17442: 20 alphanumeric characters.
    private static readonly Regex LeiPattern = new(
        "^[A-Z0-9]{20}$",
        RegexOptions.Compiled | RegexOptions.CultureInvariant);

    /// <summary>True when the value matches the ISO 9362 BIC shape (8 or 11 chars).</summary>
    public static bool ValidateBic(string? bic)
        => !string.IsNullOrWhiteSpace(bic) && BicPattern.IsMatch(bic.Trim().ToUpperInvariant());

    /// <summary>True when the value matches the ISO 17442 LEI shape (20 alnum).</summary>
    public static bool ValidateLei(string? lei)
        => !string.IsNullOrWhiteSpace(lei) && LeiPattern.IsMatch(lei.Trim().ToUpperInvariant());

    /// <summary>True when the value is a member of the closed provenance set.</summary>
    public static bool IsProvenance(string? value)
        => !string.IsNullOrWhiteSpace(value) && ProvenanceValues.Contains(value.Trim().ToUpperInvariant());

    /// <summary>
    /// Validate a bank profile payload. Required: licence number, regulator,
    /// structurally valid BIC, at least one jurisdiction, at least one
    /// currency. LEI is optional but must match the ISO 17442 shape when given.
    /// Returns a list of human-readable errors — empty means valid.
    /// </summary>
    public static IReadOnlyList<string> ValidateProfile(BankProfilePayload? payload)
    {
        var errors = new List<string>();
        if (payload is null)
        {
            errors.Add("profile payload is required");
            return errors;
        }

        if (string.IsNullOrWhiteSpace(payload.LicenceNumber))
            errors.Add("licence_number is required");
        if (string.IsNullOrWhiteSpace(payload.Regulator))
            errors.Add("regulator is required");
        if (string.IsNullOrWhiteSpace(payload.Bic))
            errors.Add("bic is required");
        else if (!ValidateBic(payload.Bic))
            errors.Add($"bic '{payload.Bic}' is not a valid ISO 9362 BIC (8 or 11 chars)");
        if (!string.IsNullOrWhiteSpace(payload.Lei) && !ValidateLei(payload.Lei))
            errors.Add($"lei '{payload.Lei}' is not a valid ISO 17442 LEI (20 alphanumeric)");
        if (payload.Jurisdictions is null || payload.Jurisdictions.All(string.IsNullOrWhiteSpace))
            errors.Add("at least one jurisdiction is required");
        if (payload.Currencies is null || payload.Currencies.All(string.IsNullOrWhiteSpace))
            errors.Add("at least one currency is required");

        return errors;
    }
}
