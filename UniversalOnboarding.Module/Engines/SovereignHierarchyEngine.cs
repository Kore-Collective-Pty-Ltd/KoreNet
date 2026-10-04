using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Sovereign hierarchy engine (§16–§17) — pure, deterministic, no I/O.
/// Defines the declared child-institution slots for COUNTRY and KINGDOM roots,
/// validates sovereign payloads against the required-field map, and builds
/// nested hierarchy trees from <c>parent_onboarding_id</c> links.
///
/// Topology: sovereign roots always run on dedicated MSSQL. The service stamps
/// <c>payload.databaseTopologyHint = "dedicated"</c>; DsmService additionally
/// auto-upgrades COUNTRY/KINGDOM/REGULATOR kinds (and central-bank subtypes)
/// to dedicated topology before dsm-phase policy evaluation.
///
/// COUNTRY → {CENTRAL_BANK, TREASURY, REGULATORS, MINISTRIES, BANKS,
///            STATE_ENTITIES, MUNICIPALITIES, PROGRAMMES}
/// KINGDOM → {ROYAL_HOUSE, SOVEREIGN_TREASURY, GOVERNMENT, CENTRAL_BANK,
///            REGULATORS, SOVEREIGN_FUNDS, FOUNDATIONS, PROJECTS}
/// </summary>
public static class SovereignHierarchyEngine
{
    public const string Country = "COUNTRY";
    public const string Kingdom = "KINGDOM";

    public const string SlotCentralBank = "CENTRAL_BANK";
    public const string SlotTreasury = "TREASURY";
    public const string SlotRegulators = "REGULATORS";
    public const string SlotMinistries = "MINISTRIES";
    public const string SlotBanks = "BANKS";
    public const string SlotStateEntities = "STATE_ENTITIES";
    public const string SlotMunicipalities = "MUNICIPALITIES";
    public const string SlotProgrammes = "PROGRAMMES";
    public const string SlotRoyalHouse = "ROYAL_HOUSE";
    public const string SlotSovereignTreasury = "SOVEREIGN_TREASURY";
    public const string SlotGovernment = "GOVERNMENT";
    public const string SlotSovereignFunds = "SOVEREIGN_FUNDS";
    public const string SlotFoundations = "FOUNDATIONS";
    public const string SlotProjects = "PROJECTS";

    /// <summary>One payload source that materialises child applications for a slot.</summary>
    public sealed record ChildSource(
        string Path, string ChildKind, string ChildSubtype,
        IReadOnlyList<string>? AlternatePaths = null);

    /// <summary>A hierarchy slot and every payload path that fills it.</summary>
    public sealed record SlotSpec(string Slot, IReadOnlyList<ChildSource> Sources);

    /// <summary>
    /// Required-field entry (§16–§17). <paramref name="Path"/> is resolved at the
    /// payload root first, then under <c>institutions</c>; dotted segments are
    /// supported. <paramref name="Alternates"/> satisfies presence-only.
    /// </summary>
    public sealed record RequiredField(
        string Path, string ExpectedType, bool Required,
        IReadOnlyList<string>? Alternates = null);

    /// <summary>A single declared institution inside the payload.</summary>
    public sealed record DeclaredChild(
        string Slot, string Path, int Index, JsonNode Item,
        string ChildKind, string ChildSubtype);

    /// <summary>Sovereign validation outcome — errors block, missing slots advise.</summary>
    public sealed record SovereignValidationResult(
        bool Ok, IReadOnlyList<string> Errors, IReadOnlyList<string> MissingRecommendedSlots);

    /// <summary>COUNTRY hierarchy: sovereign authority → state apparatus (§16).</summary>
    public static readonly IReadOnlyList<SlotSpec> CountrySlots = new List<SlotSpec>
    {
        new(SlotCentralBank, new ChildSource[]
        {
            new("centralBank", "BANK", "central_bank")
        }),
        new(SlotTreasury, new ChildSource[]
        {
            new("treasury", "ENTITY", "treasury", new[] { "nationalTreasury", "treasuries" })
        }),
        new(SlotRegulators, new ChildSource[]
        {
            new("regulators", "REGULATOR", "regulator")
        }),
        new(SlotMinistries, new ChildSource[]
        {
            new("ministries", "ENTITY", "ministry")
        }),
        new(SlotBanks, new ChildSource[]
        {
            new("banks", "BANK", "commercial_bank")
        }),
        new(SlotStateEntities, new ChildSource[]
        {
            new("stateEntities", "ENTITY", "state_entity", new[] { "stateOwnedEntities", "parastatals" })
        }),
        new(SlotMunicipalities, new ChildSource[]
        {
            new("municipalities", "ENTITY", "municipality")
        }),
        new(SlotProgrammes, new ChildSource[]
        {
            new("programmes", "ENTITY", "programme", new[] { "programs", "nationalProgrammes" })
        }),
    };

    /// <summary>KINGDOM hierarchy: crown → royal house, treasury, government (§17).</summary>
    public static readonly IReadOnlyList<SlotSpec> KingdomSlots = new List<SlotSpec>
    {
        new(SlotRoyalHouse, new ChildSource[]
        {
            new("royalHouse", "ENTITY", "royal_house")
        }),
        new(SlotSovereignTreasury, new ChildSource[]
        {
            new("royalTreasury", "ENTITY", "sovereign_treasury", new[] { "sovereignTreasury" })
        }),
        new(SlotGovernment, new ChildSource[]
        {
            new("government", "ENTITY", "government"),
            new("royalCouncil", "ENTITY", "royal_council"),
            new("ministries", "ENTITY", "ministry"),
            new("authorities", "ENTITY", "authority"),
            new("delegatedAuthorities", "ENTITY", "delegated_authority")
        }),
        new(SlotCentralBank, new ChildSource[]
        {
            new("centralBank", "BANK", "central_bank")
        }),
        new(SlotRegulators, new ChildSource[]
        {
            new("regulators", "REGULATOR", "regulator")
        }),
        new(SlotSovereignFunds, new ChildSource[]
        {
            new("sovereignFunds", "ENTITY", "sovereign_fund")
        }),
        new(SlotFoundations, new ChildSource[]
        {
            new("foundations", "ENTITY", "foundation")
        }),
        new(SlotProjects, new ChildSource[]
        {
            new("projects", "ENTITY", "project", new[] { "royalProjects" }),
            new("developmentEntities", "ENTITY", "development_entity")
        }),
    };

    private static readonly IReadOnlyDictionary<string, RequiredField> CountryRequiredFields =
        new Dictionary<string, RequiredField>(StringComparer.OrdinalIgnoreCase)
        {
            ["sovereignAuthority"] = new("sovereignAuthority", "object", Required: true),
            ["currencies"] = new("currencies", "array", Required: true),
            ["centralBank"] = new("centralBank", "object", Required: false),   // recommended
            ["dataSovereignty"] = new("dataSovereignty", "object", Required: true),
        };

    private static readonly IReadOnlyDictionary<string, RequiredField> KingdomRequiredFields =
        new Dictionary<string, RequiredField>(StringComparer.OrdinalIgnoreCase)
        {
            ["monarch"] = new("monarch", "object", Required: true,
                Alternates: new[] { "houseName", "royalHouse.houseName", "royalHouse.name" }),
            ["royalTreasury"] = new("royalTreasury", "object", Required: false), // recommended
            ["sovereignFunds"] = new("sovereignFunds", "array", Required: true),
        };

    public static IReadOnlyList<SlotSpec> SlotsFor(string kind) => NormalizeKind(kind) switch
    {
        Country => CountrySlots,
        Kingdom => KingdomSlots,
        _ => Array.Empty<SlotSpec>()
    };

    /// <summary>Required-field map per §16–§17 (optional entries are recommended slots).</summary>
    public static IReadOnlyDictionary<string, RequiredField> SovereignRequiredFields(string kind)
        => NormalizeKind(kind) switch
        {
            Country => CountryRequiredFields,
            Kingdom => KingdomRequiredFields,
            _ => new Dictionary<string, RequiredField>()
        };

    /// <summary>
    /// Validate a sovereign payload (§16–§17). Errors block initiation;
    /// missing recommended slots are advisory and feed the completeness score.
    /// </summary>
    public static SovereignValidationResult ValidateSovereignPayload(string kind, JsonObject? payload)
    {
        var errors = new List<string>();
        var missing = new List<string>();
        var k = NormalizeKind(kind);
        if (k is not (Country or Kingdom))
        {
            errors.Add($"kind '{kind}' is not a sovereign kind — expected COUNTRY or KINGDOM.");
            return new SovereignValidationResult(false, errors, missing);
        }

        payload ??= new JsonObject();
        if (payload["institutions"] is not null and not JsonObject)
            errors.Add("'institutions' must be an object mapping slot paths to institutions.");

        // Required-field map (§16–§17).
        foreach (var (path, spec) in SovereignRequiredFields(k))
        {
            var node = Find(payload, path);
            if (node is null)
            {
                var altSatisfied = spec.Alternates?.Any(a => Find(payload, a) is not null) == true;
                if (spec.Required && !altSatisfied)
                    errors.Add(spec.Alternates is { Count: > 0 }
                        ? $"missing required field '{path}' (or {string.Join("/", spec.Alternates)})."
                        : $"missing required field '{path}'.");
                continue;
            }
            if (!TypeMatches(node, spec.ExpectedType))
                errors.Add($"field '{path}' must be a {spec.ExpectedType}.");
            else if (spec.ExpectedType == "array" && ((JsonArray)node).Count == 0)
                errors.Add($"required field '{path}' must be a non-empty array.");
        }

        // Declared institutions must be objects carrying a name, or name strings.
        foreach (var d in EnumerateDeclaredChildren(k, payload))
        {
            if (d.Item is JsonObject o)
            {
                if (NameOf(o) is null)
                    errors.Add($"institutions.{d.Path}[{d.Index}] must declare 'name' (or entityName/institutionName/houseName).");
            }
            else if (!(d.Item is JsonValue v && v.TryGetValue<string>(out var s) && !string.IsNullOrWhiteSpace(s)))
            {
                errors.Add($"institutions.{d.Path}[{d.Index}] must be an object or a non-empty name string.");
            }
        }

        // Recommended slots: every declared slot with no institutions present.
        foreach (var slot in SlotsFor(k))
        {
            if (!EnumerateDeclaredChildren(k, payload).Any(c => c.Slot == slot.Slot))
                missing.Add(slot.Slot);
        }

        return new SovereignValidationResult(errors.Count == 0, errors, missing);
    }

    /// <summary>
    /// Enumerate every declared institution across all slots of the kind,
    /// in stable slot order then payload order.
    /// </summary>
    public static IReadOnlyList<DeclaredChild> EnumerateDeclaredChildren(string kind, JsonObject payload)
    {
        var list = new List<DeclaredChild>();
        foreach (var slot in SlotsFor(kind))
            foreach (var src in slot.Sources)
                foreach (var (item, index) in ItemsAt(payload, src))
                    list.Add(new DeclaredChild(slot.Slot, src.Path, index, item, src.ChildKind, src.ChildSubtype));
        return list;
    }

    /// <summary>
    /// Build a nested JSON tree rooted at <paramref name="root"/> from a flat
    /// descendant list linked by ParentOnboardingId. Slot is read from
    /// <c>payload.sovereignSlot</c>, falling back to a kind+subtype reverse map.
    /// </summary>
    public static JsonObject BuildHierarchyTree(
        OnboardingApplicationEntity root,
        IReadOnlyList<OnboardingApplicationEntity> descendants)
    {
        var byParent = descendants
            .Where(d => d.ParentOnboardingId is not null)
            .GroupBy(d => d.ParentOnboardingId!)
            .ToDictionary(
                g => g.Key,
                g => g.OrderBy(a => a.CreatedAt).ThenBy(a => a.EntityName).ToList(),
                StringComparer.OrdinalIgnoreCase);
        return Node(root, root.Kind, byParent);
    }

    /// <summary>
    /// Slot for a linked child: explicit <c>payload.sovereignSlot</c> wins; else
    /// reverse-maps kind+subtype within the root kind's slot list, then globally.
    /// </summary>
    public static string? SlotOf(OnboardingApplicationEntity app, string? rootKind)
    {
        if (TryParsePayload(app.PayloadJson) is { } p
            && p["sovereignSlot"] is JsonValue v && v.TryGetValue<string>(out var s)
            && !string.IsNullOrWhiteSpace(s))
            return s;

        var slots = rootKind is null ? CountrySlots.Concat(KingdomSlots) : SlotsFor(rootKind);
        foreach (var slot in slots)
            foreach (var src in slot.Sources)
                if (src.ChildKind == app.Kind
                    && string.Equals(src.ChildSubtype, app.Subtype, StringComparison.OrdinalIgnoreCase))
                    return slot.Slot;

        if (rootKind is not null)
            return SlotOf(app, null);
        return null;
    }

    /// <summary>
    /// Resolve a dotted path at the payload root, then under
    /// <c>institutions</c> (the canonical location for sovereign institutions).
    /// </summary>
    public static JsonNode? Find(JsonObject payload, string path)
    {
        var segments = path.Split('.', StringSplitOptions.RemoveEmptyEntries);
        var node = Walk(payload, segments);
        if (node is null && payload["institutions"] is JsonObject inst)
            node = Walk(inst, segments);
        return node;
    }

    /// <summary>Name of a declared institution object, or null when undeclared.</summary>
    public static string? NameOf(JsonObject o)
    {
        foreach (var key in new[] { "name", "entityName", "institutionName", "houseName", "title" })
            if (o[key] is JsonValue v && v.TryGetValue<string>(out var s) && !string.IsNullOrWhiteSpace(s))
                return s;
        return null;
    }

    private static string NormalizeKind(string? kind) => (kind ?? string.Empty).Trim().ToUpperInvariant();

    private static JsonObject? TryParsePayload(string json)
    {
        try { return JsonNode.Parse(json) as JsonObject; }
        catch { return null; }
    }

    private static JsonObject Node(
        OnboardingApplicationEntity app, string rootKind,
        Dictionary<string, List<OnboardingApplicationEntity>> byParent)
    {
        var node = new JsonObject
        {
            ["onboardingId"] = app.OnboardingId,
            ["candidateTenantId"] = app.CandidateTenantId,
            ["entityName"] = app.EntityName,
            ["kind"] = app.Kind,
            ["subtype"] = app.Subtype,
            ["state"] = app.State,
            ["jurisdiction"] = app.Jurisdiction,
            ["slot"] = SlotOf(app, rootKind),
            ["children"] = new JsonArray()
        };
        if (byParent.TryGetValue(app.OnboardingId, out var kids))
            foreach (var kid in kids)
                ((JsonArray)node["children"]!).Add(Node(kid, rootKind, byParent));
        return node;
    }

    private static IEnumerable<(JsonNode Item, int Index)> ItemsAt(JsonObject payload, ChildSource src)
    {
        var index = 0;
        foreach (var path in new[] { src.Path }.Concat(src.AlternatePaths ?? Array.Empty<string>()))
        {
            switch (Find(payload, path))
            {
                case JsonArray arr:
                    foreach (var item in arr)
                        if (item is not null) yield return (item, index++);
                    break;
                case { } single:
                    yield return (single, index++);
                    break;
            }
        }
    }

    private static JsonNode? Walk(JsonObject obj, string[] segments)
    {
        JsonNode? cur = obj;
        foreach (var seg in segments)
        {
            if (cur is not JsonObject o) return null;
            cur = o[seg];
            if (cur is null) return null;
        }
        return cur;
    }

    private static bool TypeMatches(JsonNode node, string type) => type switch
    {
        "object" => node is JsonObject,
        "array" => node is JsonArray,
        "scalar" => node is JsonValue,
        _ => true
    };
}
