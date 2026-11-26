using System.Text.Json;

namespace KoreNet.Common.Krpt;

/// <summary>
/// Registered definition of a single canonical trigger, with domain defaults already applied.
/// </summary>
public sealed record KrptTriggerSpec
{
    public required string Id { get; init; }
    public required string Domain { get; init; }
    public required KrptKind Kind { get; init; }
    public required KrptRisk Risk { get; init; }
    public required KrptAuthorization Authorization { get; init; }
    public required KrptExecutionMode Mode { get; init; }
    public required KrptBoundary Boundary { get; init; }

    public string? AuditClassification { get; init; }
    public string? DataClassification { get; init; }
    public string? RunbookId { get; init; }
    public string? ApprovalPolicyKey { get; init; }
    public IReadOnlyList<string> RbacRoles { get; init; } = [];
    public string? Notes { get; init; }

    /// <summary>A disabled catalog entry is discoverable but may never execute.</summary>
    public bool Enabled { get; init; } = true;
    public string? ProductionStatus { get; init; }

    /// <summary>True when the domain declares that an outside authority must confirm before LIVE.</summary>
    public bool RequiresExternalAuthority { get; init; }

    /// <summary>
    /// Whether this trigger may ever reach live execution without a human or an external authority.
    /// </summary>
    public bool IsGated =>
        RequiresExternalAuthority
        || Authorization is KrptAuthorization.HumanApproval
                         or KrptAuthorization.Quorum
                         or KrptAuthorization.MakerChecker
                         or KrptAuthorization.LegalAuthority
                         or KrptAuthorization.RegulatoryAuthority;
}

/// <summary>
/// Thrown when the catalog cannot be trusted. The registry never loads partially: a malformed
/// catalog must stop startup rather than leave callers resolving against an incomplete registry.
/// </summary>
public sealed class KrptRegistryException(string message) : Exception(message);

/// <summary>
/// In-memory view of config/krpt/canonical-trigger-catalog.json.
/// Registration asserts a trigger SHOULD exist; it asserts nothing about implementation state,
/// which is derived only by Scripts/krpt_discovery.py.
/// </summary>
public sealed class KrptTriggerRegistry
{
    private readonly Dictionary<string, KrptTriggerSpec> _byId;

    private KrptTriggerRegistry(Dictionary<string, KrptTriggerSpec> byId, string schemaVersion)
    {
        _byId = byId;
        SchemaVersion = schemaVersion;
    }

    public string SchemaVersion { get; }

    public int Count => _byId.Count;

    public IReadOnlyCollection<KrptTriggerSpec> All => _byId.Values;

    public bool TryGet(string triggerId, out KrptTriggerSpec spec) => _byId.TryGetValue(triggerId, out spec!);

    public KrptTriggerSpec Get(string triggerId) =>
        _byId.TryGetValue(triggerId, out var spec)
            ? spec
            : throw new KrptRegistryException($"Unregistered KRPT trigger: {triggerId}");

    public IEnumerable<KrptTriggerSpec> InDomain(string domain) =>
        _byId.Values.Where(s => string.Equals(s.Domain, domain, StringComparison.Ordinal));

    public static KrptTriggerRegistry LoadFromFile(string catalogPath)
    {
        if (!File.Exists(catalogPath))
        {
            throw new KrptRegistryException($"KRPT catalog not found: {catalogPath}");
        }

        return Load(File.ReadAllText(catalogPath));
    }

    public static KrptTriggerRegistry Load(string catalogJson)
    {
        JsonDocument doc;
        try
        {
            doc = JsonDocument.Parse(catalogJson);
        }
        catch (JsonException ex)
        {
            throw new KrptRegistryException($"KRPT catalog is not valid JSON: {ex.Message}");
        }

        using (doc)
        {
            var root = doc.RootElement;
            var schemaVersion = root.TryGetProperty("schemaVersion", out var sv)
                ? sv.GetString() ?? "unknown"
                : throw new KrptRegistryException("KRPT catalog has no schemaVersion.");

            if (!root.TryGetProperty("domains", out var domains) || domains.ValueKind != JsonValueKind.Array)
            {
                throw new KrptRegistryException("KRPT catalog has no domains array.");
            }

            var byId = new Dictionary<string, KrptTriggerSpec>(StringComparer.Ordinal);
            var duplicates = new List<string>();

            foreach (var domain in domains.EnumerateArray())
            {
                var domainId = Req(domain, "id", "domain");
                var defaults = domain.TryGetProperty("defaults", out var dv) ? dv : default;
                if (defaults.ValueKind is not (JsonValueKind.Undefined or JsonValueKind.Object))
                    throw new KrptRegistryException($"KRPT domain '{domainId}' defaults must be an object.");
                var domainBoundary = Str(domain, "boundary");
                if (domain.TryGetProperty("requiresExternalAuthority", out var externalAuthority) &&
                    externalAuthority.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                    throw new KrptRegistryException($"KRPT domain '{domainId}' requiresExternalAuthority must be boolean.");
                var requiresExternal = domain.TryGetProperty("requiresExternalAuthority", out var re)
                                       && re.ValueKind == JsonValueKind.True;

                if (!domain.TryGetProperty("triggers", out var triggers) || triggers.ValueKind != JsonValueKind.Array)
                {
                    throw new KrptRegistryException($"KRPT domain '{domainId}' has no triggers array.");
                }

                foreach (var t in triggers.EnumerateArray())
                {
                    var id = Req(t, "id", $"trigger in domain '{domainId}'");
                    if (t.TryGetProperty("enabled", out var enabledValue) &&
                        enabledValue.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                        throw new KrptRegistryException($"KRPT trigger '{id}' enabled must be boolean.");


                    var spec = new KrptTriggerSpec
                    {
                        Id = id,
                        Domain = domainId,
                        Kind = ParseEnum<KrptKind>(Pick(t, defaults, "kind") ?? "EVENT", id, "kind"),
                        Risk = ParseEnum<KrptRisk>(Pick(t, defaults, "risk") ?? "MEDIUM", id, "risk"),
                        Authorization = ParseEnum<KrptAuthorization>(
                            Pick(t, defaults, "authorization") ?? "SERVICE", id, "authorization"),
                        // Absent mode is OBSERVE by the catalog's own executionModePolicy.
                        Mode = ParseEnum<KrptExecutionMode>(Pick(t, defaults, "mode") ?? "OBSERVE", id, "mode"),
                        Boundary = ParseEnum<KrptBoundary>(
                            Str(t, "boundary") ?? Str(defaults, "boundary") ?? domainBoundary ?? "INTERNAL_TRUTH",
                            id, "boundary"),
                        AuditClassification = Pick(t, defaults, "auditClassification"),
                        DataClassification = Pick(t, defaults, "dataClassification"),
                        RunbookId = Str(t, "runbookId"),
                        ApprovalPolicyKey = Str(t, "approvalPolicyKey"),
                        RbacRoles = StrList(t, "rbacRoles"),
                        Notes = Str(t, "notes"),
                        Enabled = !t.TryGetProperty("enabled", out var triggerEnabled) || triggerEnabled.ValueKind == JsonValueKind.True,
                        ProductionStatus = Str(t, "productionStatus"),
                        RequiresExternalAuthority = requiresExternal,
                    };

                    if (!byId.TryAdd(id, spec))
                    {
                        duplicates.Add(id);
                    }
                }
            }

            if (duplicates.Count > 0)
            {
                throw new KrptRegistryException(
                    $"KRPT catalog contains duplicate trigger ids: {string.Join(", ", duplicates.Distinct())}");
            }

            if (byId.Count == 0)
            {
                throw new KrptRegistryException("KRPT catalog registered no triggers.");
            }

            return new KrptTriggerRegistry(byId, schemaVersion);
        }
    }

    private static string Req(JsonElement el, string prop, string what) =>
        Str(el, prop) ?? throw new KrptRegistryException($"KRPT catalog: {what} is missing '{prop}'.");

    private static string? Str(JsonElement el, string prop)
    {
        if (el.ValueKind != JsonValueKind.Object || !el.TryGetProperty(prop, out var value))
            return null;
        if (value.ValueKind != JsonValueKind.String || (prop != "notes" && string.IsNullOrWhiteSpace(value.GetString())))
            throw new KrptRegistryException($"KRPT catalog field '{prop}' must be a nonempty string when present.");
        return value.GetString();
    }

    private static string? Pick(JsonElement trigger, JsonElement defaults, string prop) =>
        Str(trigger, prop) ?? Str(defaults, prop);

    private static IReadOnlyList<string> StrList(JsonElement el, string prop)
    {
        if (el.ValueKind != JsonValueKind.Object
            || !el.TryGetProperty(prop, out var v))
        {
            return [];
        }

        if (v.ValueKind != JsonValueKind.Array || v.EnumerateArray().Any(value =>
                value.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(value.GetString())))
            throw new KrptRegistryException($"KRPT catalog field '{prop}' must contain only nonempty strings.");
        var roles = v.EnumerateArray().Select(value => value.GetString()!).ToArray();
        if (roles.Distinct(StringComparer.OrdinalIgnoreCase).Count() != roles.Length)
            throw new KrptRegistryException($"KRPT catalog field '{prop}' contains duplicate roles.");
        return roles;
    }

    // Catalog uses SCREAMING_SNAKE_CASE; enums are PascalCase. An unknown value is a registry
    // defect, not something to default away.
    private static TEnum ParseEnum<TEnum>(string raw, string triggerId, string field) where TEnum : struct, Enum
    {
        var candidate = raw.Replace("_", string.Empty);
        if (Enum.GetNames<TEnum>().Any(name => string.Equals(name, candidate, StringComparison.OrdinalIgnoreCase))
            && Enum.TryParse<TEnum>(candidate, ignoreCase: true, out var parsed))
        {
            return parsed;
        }

        throw new KrptRegistryException(
            $"KRPT trigger '{triggerId}' has unrecognised {field} '{raw}'.");
    }
}
