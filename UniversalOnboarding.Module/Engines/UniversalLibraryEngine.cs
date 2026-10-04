using System.Text.Json;
using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Universal Library engine — pure, deterministic logic over the canonical
/// library catalogue: KORE:// canonical identities, truth-state transitions,
/// party-type onboarding assembly (§52 bounded recommendation), gap detection
/// (§59) and universal search (§50). No I/O; identical inputs ⇒ identical plan.
/// </summary>
public class UniversalLibraryEngine
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);
    private static readonly StringComparer CI = StringComparer.OrdinalIgnoreCase;

    // ---------- object types ----------

    public static class T
    {
        public const string Product = "PRODUCT";
        public const string Module = "MODULE";
        public const string Feature = "FEATURE";
        public const string Addon = "ADDON";
        public const string PartyType = "PARTY_TYPE";
        public const string Template = "TEMPLATE";
        public const string Role = "ROLE";
        public const string Course = "COURSE";
        public const string Specialty = "SPECIALTY";
        public const string Certification = "CERTIFICATION";
        public const string Exam = "EXAM";
        public const string Connector = "CONNECTOR";
        public const string Workflow = "WORKFLOW";
        public const string Runbook = "RUNBOOK";
        public const string Playbook = "PLAYBOOK";
        public const string Policy = "POLICY";
        public const string Control = "CONTROL";
        public const string Dashboard = "DASHBOARD";
        public const string DataObject = "DATA_OBJECT";
        public const string SupportDoc = "SUPPORT_DOC";
        public const string CountryPack = "COUNTRY_PACK";
        public const string RegulatoryPack = "REGULATORY_PACK";
        public const string Question = "QUESTION";
        public const string TechnicalComponent = "TECHNICAL_COMPONENT";

        public static readonly string[] All =
        {
            Product, Module, Feature, Addon, PartyType, Template, Role, Course,
            Specialty, Certification, Exam, Connector, Workflow, Runbook, Playbook,
            Policy, Control, Dashboard, DataObject, SupportDoc, CountryPack,
            RegulatoryPack, Question, TechnicalComponent
        };
    }

    /// <summary>OmegaFinal orchestration classes (§47) — not everything executes.</summary>
    public static class Omega
    {
        public const string RuntimeOrchestrated = "RUNTIME_ORCHESTRATED";
        public const string EventDriven = "EVENT_DRIVEN";
        public const string HumanWorkflow = "HUMAN_WORKFLOW";
        public const string ReferenceOnly = "REFERENCE_ONLY";
        public const string Analytics = "ANALYTICS";
        public const string Policy = "POLICY";
        public const string Configuration = "CONFIGURATION";
        public const string ExternalIntegration = "EXTERNAL_INTEGRATION";

        public static readonly string[] All =
        {
            RuntimeOrchestrated, EventDriven, HumanWorkflow, ReferenceOnly,
            Analytics, Policy, Configuration, ExternalIntegration
        };

        /// <summary>Classes that do operational work and therefore need runbook coverage (§59).</summary>
        public static readonly string[] Operational =
            { RuntimeOrchestrated, EventDriven, ExternalIntegration };
    }

    /// <summary>Relationship edge types (§51).</summary>
    public static class Rel
    {
        public const string DependsOn = "DEPENDS_ON";
        public const string Recommends = "RECOMMENDS";
        public const string ConflictsWith = "CONFLICTS_WITH";
        public const string MapsTo = "MAPS_TO";
        public const string Requires = "REQUIRES";
        public const string Governs = "GOVERNS";
        public const string Trains = "TRAINS";
        public const string Certifies = "CERTIFIES";
        public const string Integrates = "INTEGRATES";
        public const string Overlays = "OVERLAYS";
        public const string Extends = "EXTENDS";
        public const string Assigns = "ASSIGNS";
        public const string Supports = "SUPPORTS";
    }

    // ---------- canonical URIs (§57) ----------

    private static readonly IReadOnlyDictionary<string, string> UriSegment =
        new Dictionary<string, string>(CI)
        {
            [T.Product] = "PRODUCT", [T.Module] = "MODULE", [T.Feature] = "FEATURE",
            [T.Addon] = "ADDON", [T.PartyType] = "PARTY", [T.Template] = "TEMPLATE",
            [T.Role] = "ROLE", [T.Course] = "COURSE", [T.Specialty] = "SPECIALTY",
            [T.Certification] = "CERT", [T.Exam] = "EXAM", [T.Connector] = "CONNECTOR",
            [T.Workflow] = "WORKFLOW", [T.Runbook] = "RUNBOOK", [T.Playbook] = "PLAYBOOK",
            [T.Policy] = "POLICY", [T.Control] = "CONTROL", [T.Dashboard] = "DASHBOARD",
            [T.DataObject] = "DATA", [T.SupportDoc] = "DOC", [T.CountryPack] = "COUNTRY",
            [T.RegulatoryPack] = "REGPACK", [T.Question] = "QUESTION",
            [T.TechnicalComponent] = "TECH"
        };

    /// <summary>Normalise a code segment: uppercase, non-alphanumeric → '-'.</summary>
    public static string Norm(string code)
    {
        var chars = code.Trim().ToUpperInvariant()
            .Select(c => char.IsLetterOrDigit(c) ? c : '-').ToArray();
        var collapsed = new string(chars);
        while (collapsed.Contains("--", StringComparison.Ordinal))
            collapsed = collapsed.Replace("--", "-", StringComparison.Ordinal);
        return collapsed.Trim('-');
    }

    /// <summary>Build a canonical id, e.g. Uri("MODULE", "NPS", "RTGS") → KORE://MODULE/NPS/RTGS.</summary>
    public static string Uri(string objectType, params string[] segments)
        => $"KORE://{UriSegment[objectType]}/{string.Join("/", segments.Select(Norm))}";

    /// <summary>Split a canonical id into (uriTypeSegment, segments). Fails closed on malformed ids.</summary>
    public static (string TypeSegment, string[] Segments) Parse(string canonicalId)
    {
        if (string.IsNullOrWhiteSpace(canonicalId) || !canonicalId.StartsWith("KORE://", StringComparison.Ordinal))
            throw new ArgumentException($"Malformed canonical id '{canonicalId}' — expected KORE://TYPE/SEGMENT…");
        var rest = canonicalId["KORE://".Length..];
        var parts = rest.Split('/', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length < 2)
            throw new ArgumentException($"Malformed canonical id '{canonicalId}' — needs a type and at least one segment.");
        return (parts[0], parts.Skip(1).ToArray());
    }

    /// <summary>Resolve an object type from a canonical id. Null when the segment is unknown.</summary>
    public static string? ObjectTypeOf(string canonicalId)
    {
        var (seg, _) = Parse(canonicalId);
        return UriSegment.FirstOrDefault(kv => string.Equals(kv.Value, seg, StringComparison.OrdinalIgnoreCase)).Key;
    }

    // ---------- truth states (§47–§49) ----------

    public static class St
    {
        public const string Selected = "SELECTED";
        public const string Configured = "CONFIGURED";
        public const string Deploying = "DEPLOYING";
        public const string Deployed = "DEPLOYED";
        public const string Connected = "CONNECTED";
        public const string Active = "ACTIVE";
        public const string Degraded = "DEGRADED";
        public const string Blocked = "BLOCKED";
        public const string Retired = "RETIRED";

        public static readonly string[] All =
            { Selected, Configured, Deploying, Deployed, Connected, Active, Degraded, Blocked, Retired };
    }

    private static readonly IReadOnlyDictionary<string, string[]> Transitions =
        new Dictionary<string, string[]>(CI)
        {
            [St.Selected] = new[] { St.Configured, St.Deploying, St.Blocked, St.Retired },
            [St.Configured] = new[] { St.Deploying, St.Blocked, St.Retired },
            [St.Deploying] = new[] { St.Deployed, St.Blocked, St.Retired },
            [St.Deployed] = new[] { St.Connected, St.Degraded, St.Blocked, St.Retired },
            [St.Connected] = new[] { St.Active, St.Degraded, St.Blocked, St.Retired },
            [St.Active] = new[] { St.Degraded, St.Blocked, St.Retired },
            [St.Degraded] = new[] { St.Active, St.Deployed, St.Blocked, St.Retired },
            [St.Blocked] = new[] { St.Selected, St.Retired },
            [St.Retired] = Array.Empty<string>()
        };

    /// <summary>States that may never be asserted without an evidence reference (§49, §62).</summary>
    public static readonly HashSet<string> EvidenceRequired = new(CI)
        { St.Deployed, St.Connected, St.Active };

    /// <summary>Is from → to a legal tenant-capability transition?</summary>
    public static bool CanTransition(string from, string to)
        => Transitions.TryGetValue(from, out var next) && next.Contains(to, CI);

    // ---------- detail readers ----------

    public static JsonObject Detail(LibraryObjectEntity o)
        => JsonNode.Parse(o.DetailJson) as JsonObject ?? new JsonObject();

    public static List<string> List(string json)
    {
        if (string.IsNullOrWhiteSpace(json)) return new();
        try
        {
            return (JsonNode.Parse(json) as JsonArray)?
                .Select(n => n?.GetValue<string>() ?? string.Empty)
                .Where(s => !string.IsNullOrWhiteSpace(s)).ToList() ?? new();
        }
        catch (JsonException) { return new(); }
    }

    public static List<string> DetailList(LibraryObjectEntity o, string key)
    {
        if (Detail(o)[key] is JsonArray arr)
            return arr.Select(n => n?.GetValue<string>() ?? string.Empty)
                .Where(s => !string.IsNullOrWhiteSpace(s)).ToList();
        return new();
    }

    public static bool DetailBool(LibraryObjectEntity o, string key)
        => Detail(o)[key] is JsonValue v && v.TryGetValue<bool>(out var b) && b;

    /// <summary>Canonical ids in mappings_json[key] (templateMappings, roleMappings, academyMappings …).</summary>
    public static List<string> MappingList(LibraryObjectEntity o, string key)
    {
        var m = JsonNode.Parse(o.MappingsJson) as JsonObject;
        if (m?[key] is JsonArray arr)
            return arr.Select(n => n?.GetValue<string>() ?? string.Empty)
                .Where(s => !string.IsNullOrWhiteSpace(s)).ToList();
        return new();
    }

    /// <summary>Every canonical id an object references (parent, deps, conflicts, mappings, detail refs).</summary>
    public static IEnumerable<string> AllReferences(LibraryObjectEntity o)
    {
        if (!string.IsNullOrWhiteSpace(o.ParentCanonicalId)) yield return o.ParentCanonicalId;
        foreach (var r in List(o.DependenciesJson)) yield return r;
        foreach (var r in List(o.RecommendedDependenciesJson)) yield return r;
        foreach (var r in List(o.ConflictsJson)) yield return r;
        if (JsonNode.Parse(o.MappingsJson) is JsonObject m)
            foreach (var kv in m)
                if (kv.Value is JsonArray arr)
                    foreach (var n in arr)
                        if (n?.GetValue<string>() is string s && s.StartsWith("KORE://", StringComparison.Ordinal))
                            yield return s;
        var d = Detail(o);
        foreach (var key in new[] { "inherits", "specialty" })
            if (d[key]?.GetValue<string>() is string s2 && s2.StartsWith("KORE://", StringComparison.Ordinal))
                yield return s2;
        foreach (var key in new[] { "products", "activates", "recommends", "requiredAddons",
                                    "courses", "exams", "controls", "connectors", "roles", "runbooks" })
            if (d[key] is JsonArray arr2)
                foreach (var n in arr2)
                    if (n?.GetValue<string>() is string s3 && s3.StartsWith("KORE://", StringComparison.Ordinal))
                        yield return s3;
    }

    // ---------- onboarding assembly (§27–§28, §52) ----------

    public record AssemblyPlan(
        string PartyType,
        string? Template,
        List<LibraryObjectEntity> Products,
        List<LibraryObjectEntity> Modules,
        List<LibraryObjectEntity> Features,
        List<LibraryObjectEntity> AddonsRequired,
        List<LibraryObjectEntity> AddonsRecommended,
        List<LibraryObjectEntity> AddonsExcluded,
        List<LibraryObjectEntity> Roles,
        List<LibraryObjectEntity> Courses,
        List<LibraryObjectEntity> Specialties,
        List<LibraryObjectEntity> Certifications,
        List<LibraryObjectEntity> Policies,
        List<LibraryObjectEntity> Controls,
        List<LibraryObjectEntity> Integrations,
        List<LibraryObjectEntity> Dashboards,
        List<LibraryObjectEntity> Workflows,
        List<LibraryObjectEntity> Runbooks,
        List<LibraryObjectEntity> Playbooks,
        List<string> Warnings,
        JsonObject DesiredState);

    /// <summary>
    /// Resolve a party type (+ optional template + questionnaire answers) into a
    /// full capability plan. Bounded recommendation: nothing is deployed here —
    /// the plan feeds review, then the existing DSM/approval pipeline.
    /// </summary>
    public AssemblyPlan Assemble(
        string partyTypeKey,
        string? templateKey,
        JsonObject? answers,
        IReadOnlyDictionary<string, LibraryObjectEntity> objects,
        IReadOnlyList<LibraryRelationshipEntity> relationships)
    {
        answers ??= new JsonObject();
        var warnings = new List<string>();

        // --- party type ---
        var party = ResolveByKey(objects, T.PartyType, partyTypeKey)
            ?? throw new KeyNotFoundException($"Unknown party type '{partyTypeKey}'.");

        // --- template chain (KORE://TEMPLATE/… inherits) ---
        var template = templateKey is not null
            ? ResolveByKey(objects, T.Template, templateKey)
                ?? throw new KeyNotFoundException($"Unknown template '{templateKey}'.")
            : ResolveByKey(objects, T.Template,
                Detail(party)["defaultTemplate"]?.GetValue<string>()
                ?? Detail(party)["defaultTemplateKey"]?.GetValue<string>() ?? string.Empty);

        var chain = new List<LibraryObjectEntity>();
        var seen = new HashSet<string>(CI);
        for (var t = template; t is not null;)
        {
            if (!seen.Add(t.CanonicalId))
            {
                warnings.Add($"Template inheritance cycle at {t.CanonicalId} — chain truncated.");
                break;
            }
            chain.Add(t);
            var parent = Detail(t)["inherits"]?.GetValue<string>();
            t = parent is not null && objects.TryGetValue(parent, out var p) ? p : null;
            if (parent is not null && t is null)
                warnings.Add($"Template {chain.Last().CanonicalId} inherits missing template '{parent}'.");
        }

        // --- selected object set ---
        var selected = new HashSet<string>(CI);
        void Select(string canonicalId)
        {
            if (!objects.ContainsKey(canonicalId))
                warnings.Add($"Reference '{canonicalId}' is not in the library — skipped.");
            else selected.Add(canonicalId);
        }

        foreach (var t in chain)
            foreach (var p in DetailList(t, "products"))
                Select(p);
        foreach (var p in StrList(answers, "products", "additionalProducts"))
            Select(p.StartsWith("KORE://", StringComparison.Ordinal) ? p : Uri(T.Product, p));

        // Question-driven activation (§27): answers flip products/modules/addons on.
        var recommendedIds = StrList(answers, "recommendedAddons").ToHashSet(CI);
        foreach (var q in QuestionsFor(PartyCode(party), objects.Values))
        {
            var key = Detail(q)["key"]?.GetValue<string>() ?? q.Code;
            if (Bool(answers, key))
            {
                foreach (var a in DetailList(q, "activates"))
                    Select(a);
                foreach (var a in DetailList(q, "recommends"))
                    recommendedIds.Add(a);
            }
        }
        foreach (var a in StrList(answers, "addons", "addOns"))
            Select(a.StartsWith("KORE://", StringComparison.Ordinal) ? a : a);

        // --- expand products → modules → features ---
        var children = objects.Values
            .Where(o => o.ParentCanonicalId is not null)
            .GroupBy(o => o.ParentCanonicalId!, CI)
            .ToDictionary(g => g.Key, g => g.ToList(), CI);

        var products = new List<LibraryObjectEntity>();
        var modules = new List<LibraryObjectEntity>();
        var features = new List<LibraryObjectEntity>();

        void ExpandProduct(string canonicalId)
        {
            if (!objects.TryGetValue(canonicalId, out var obj)) return;
            if (obj.ObjectType == T.Module)
            {
                if (!modules.Any(m => m.CanonicalId == obj.CanonicalId)) modules.Add(obj);
                ExpandChildren(obj, modules, features, children);
                return;
            }
            if (obj.ObjectType != T.Product) return;
            if (!products.Any(p => p.CanonicalId == obj.CanonicalId)) products.Add(obj);
            ExpandChildren(obj, modules, features, children);
        }

        foreach (var id in selected.ToList())
        {
            var obj = objects[id];
            if (obj.ObjectType == T.Product || obj.ObjectType == T.Module) ExpandProduct(id);
        }

        var capabilitySet = new HashSet<string>(CI);
        foreach (var p in products) capabilitySet.Add(p.CanonicalId);
        foreach (var m in modules) capabilitySet.Add(m.CanonicalId);
        foreach (var f in features) capabilitySet.Add(f.CanonicalId);

        // --- add-ons ---
        var addonCandidates = objects.Values
            .Where(o => o.ObjectType == T.Addon && Ancestry(o, objects).Any(capabilitySet.Contains))
            .ToList();

        var disabled = StrList(answers, "disabledAddons").ToHashSet(CI);
        var requested = StrList(answers, "addons", "addOns").ToHashSet(CI);
        var requiredAddons = new List<LibraryObjectEntity>();
        var recommendedAddons = new List<LibraryObjectEntity>();
        var excluded = new List<LibraryObjectEntity>();

        foreach (var addon in addonCandidates)
        {
            var id = addon.CanonicalId;
            if (disabled.Contains(id) || disabled.Contains(addon.Code))
            {
                excluded.Add(addon);
                continue;
            }
            var explicitlyChosen = selected.Contains(id)
                                   || requested.Contains(id) || requested.Contains(addon.Code)
                                   || DetailList(addon, "activationKeys").Any(k => Bool(answers, k));
            var autoInclude = DetailBool(addon, "defaultEnabled") || DetailBool(addon, "required");
            if (explicitlyChosen || autoInclude)
                requiredAddons.Add(addon);
            else if (DetailBool(addon, "recommended") || recommendedIds.Contains(id))
                recommendedAddons.Add(addon);
        }

        // Conflict resolution — a conflicting addon loses to an already-selected one.
        var chosen = requiredAddons.Concat(recommendedAddons).Select(a => a.CanonicalId).ToHashSet(CI);
        var conflictSet = requiredAddons.Concat(recommendedAddons)
            .SelectMany(a => List(a.ConflictsJson)).ToHashSet(CI);
        foreach (var addon in requiredAddons.Concat(recommendedAddons).ToList())
            if (conflictSet.Contains(addon.CanonicalId))
            {
                requiredAddons.Remove(addon);
                recommendedAddons.Remove(addon);
                if (!excluded.Any(e => e.CanonicalId == addon.CanonicalId)) excluded.Add(addon);
                warnings.Add($"Add-on {addon.CanonicalId} excluded — conflicts with a selected add-on.");
            }

        // Dependency closure over the whole selected set.
        foreach (var dep in products.Concat(modules).Concat(requiredAddons).Concat(recommendedAddons)
                     .SelectMany(o => List(o.DependenciesJson)).ToList())
        {
            if (!objects.TryGetValue(dep, out var depObj))
            {
                warnings.Add($"Dependency '{dep}' is not in the library — remediation needed.");
                continue;
            }
            if (depObj.ObjectType == T.Addon && !chosen.Contains(dep))
            {
                requiredAddons.Add(depObj);
                chosen.Add(dep);
            }
            else ExpandProduct(dep);
        }

        // --- mapped collections (roles / courses / certs / controls / integrations …) ---
        var scope = products.Concat(modules).Concat(features)
            .Concat(requiredAddons).Concat(recommendedAddons).Concat(chain).Append(party).ToList();

        List<LibraryObjectEntity> Collect(string mappingKey, string objectType, string? relType = null)
        {
            var ids = new HashSet<string>(CI);
            foreach (var o in scope)
                foreach (var id in MappingList(o, mappingKey))
                    ids.Add(id);
            if (relType is not null)
            {
                var scopeIds = scope.Select(s => s.CanonicalId).ToHashSet(CI);
                foreach (var r in relationships.Where(r => r.RelationshipType == relType))
                {
                    if (scopeIds.Contains(r.FromCanonicalId)) ids.Add(r.ToCanonicalId);
                    if (scopeIds.Contains(r.ToCanonicalId)) ids.Add(r.FromCanonicalId);
                }
            }
            return ids.Where(objects.ContainsKey)
                .Select(id => objects[id])
                .Where(o => o.ObjectType == objectType)
                .OrderBy(o => o.CanonicalId).ToList();
        }

        var roles = Collect("roleMappings", T.Role);
        var courses = Collect("academyMappings", T.Course, Rel.Trains);
        var certifications = Collect("certificationMappings", T.Certification, Rel.Certifies);
        var specialties = Collect("specialtyMappings", T.Specialty);
        // Certifications imply their specialty even without an explicit mapping.
        foreach (var cert in certifications)
            if (Detail(cert)["specialty"]?.GetValue<string>() is string sp
                && objects.TryGetValue(sp, out var spo) && spo.ObjectType == T.Specialty
                && !specialties.Any(s => s.CanonicalId == sp))
                specialties.Add(spo);
        specialties = specialties.OrderBy(s => s.CanonicalId).ToList();
        var controls = Collect("controlMappings", T.Control, Rel.Governs);
        var integrations = Collect("integrationMappings", T.Connector, Rel.Integrates);
        var policies = Collect("policyMappings", T.Policy, Rel.Governs);
        var dashboards = Collect("dashboardMappings", T.Dashboard);
        var workflows = Collect("workflowMappings", T.Workflow);
        var runbooks = Collect("runbookMappings", T.Runbook, Rel.Supports);
        var playbooks = Collect("playbookMappings", T.Playbook, Rel.Supports);

        var desired = new JsonObject
        {
            ["party"] = new JsonObject
            {
                ["type"] = PartyCode(party),
                ["template"] = template?.Code
            },
            ["products"] = new JsonArray(products.Select(p => (JsonNode)p.Code).ToArray()),
            ["modules"] = new JsonArray(modules.Select(m => (JsonNode)$"{ParentCode(m)}/{m.Code}").ToArray()),
            ["features"] = new JsonArray(features.Select(f => (JsonNode)f.CanonicalId).ToArray()),
            ["addons"] = new JsonArray(requiredAddons.Concat(recommendedAddons)
                .Select(a => (JsonNode)a.Code).ToArray()),
            ["roles"] = new JsonArray(roles.Select(r => (JsonNode)r.Code).ToArray()),
            ["integrations"] = new JsonArray(integrations.Select(i => (JsonNode)i.Code).ToArray()),
            ["controls"] = new JsonArray(controls.Select(c => (JsonNode)c.Code).ToArray()),
            ["academy"] = new JsonObject
            {
                ["specialties"] = new JsonArray(specialties.Select(s => (JsonNode)s.Code).ToArray()),
                ["courses"] = new JsonArray(courses.Select(c => (JsonNode)c.Code).ToArray()),
                ["certifications"] = new JsonArray(certifications.Select(c => (JsonNode)c.Code).ToArray())
            },
            ["omega"] = new JsonObject
            {
                ["omegaFull"] = true,
                ["omegaFinal"] = "governed"
            }
        };

        return new AssemblyPlan(
            PartyCode(party), template?.CanonicalId,
            products.OrderBy(p => p.Code).ToList(),
            modules.OrderBy(m => m.CanonicalId).ToList(),
            features.OrderBy(f => f.CanonicalId).ToList(),
            requiredAddons.OrderBy(a => a.Code).ToList(),
            recommendedAddons.OrderBy(a => a.Code).ToList(),
            excluded.OrderBy(e => e.Code).ToList(),
            roles, courses, specialties, certifications, policies, controls,
            integrations, dashboards, workflows, runbooks, playbooks,
            warnings, desired);
    }

    private static void ExpandChildren(
        LibraryObjectEntity parent,
        List<LibraryObjectEntity> modules,
        List<LibraryObjectEntity> features,
        IReadOnlyDictionary<string, List<LibraryObjectEntity>> children)
    {
        if (!children.TryGetValue(parent.CanonicalId, out var kids)) return;
        foreach (var kid in kids)
        {
            if (kid.ObjectType == T.Module && !modules.Any(m => m.CanonicalId == kid.CanonicalId))
            {
                modules.Add(kid);
                ExpandChildren(kid, modules, features, children);
            }
            else if (kid.ObjectType == T.Feature && !features.Any(f => f.CanonicalId == kid.CanonicalId))
            {
                features.Add(kid);
            }
        }
    }

    private static IEnumerable<string> Ancestry(
        LibraryObjectEntity o, IReadOnlyDictionary<string, LibraryObjectEntity> objects)
    {
        for (var cur = o.ParentCanonicalId; cur is not null;)
        {
            yield return cur;
            cur = objects.TryGetValue(cur, out var p) ? p.ParentCanonicalId : null;
        }
    }

    // ---------- questions (§27) ----------

    /// <summary>Dynamic capability questions applicable to a party type code (e.g. CENTRAL_BANK).</summary>
    public List<LibraryObjectEntity> QuestionsFor(string? partyTypeCode, IEnumerable<LibraryObjectEntity> objects)
        => objects
            .Where(o => o.ObjectType == T.Question
                        && (List(o.PartyTypesJson).Count == 0
                            || partyTypeCode is null
                            || List(o.PartyTypesJson).Contains(partyTypeCode, CI)))
            .OrderBy(o => o.CanonicalId)
            .ToList();

    // ---------- gap detection (§59) ----------

    public record GapItem(string Rule, string Severity, string CanonicalId, string Message, string Remediation);

    public List<GapItem> DetectGaps(
        IReadOnlyDictionary<string, LibraryObjectEntity> objects,
        IReadOnlyList<LibraryRelationshipEntity> relationships)
    {
        var gaps = new List<GapItem>();
        var children = objects.Values
            .Where(o => o.ParentCanonicalId is not null)
            .GroupBy(o => o.ParentCanonicalId!, CI)
            .ToDictionary(g => g.Key, g => g.ToList(), CI);

        foreach (var o in objects.Values)
        {
            switch (o.ObjectType)
            {
                case T.Product when !children.TryGetValue(o.CanonicalId, out var kids)
                                   || !kids.Any(k => k.ObjectType == T.Module):
                    gaps.Add(new("product-without-modules", "high", o.CanonicalId,
                        $"Product '{o.Name}' has no modules.", "Add business modules or mark the product PREVIEW."));
                    break;
                case T.Module when !children.TryGetValue(o.CanonicalId, out var kids2)
                                   || !kids2.Any(k => k.ObjectType == T.Feature):
                    gaps.Add(new("module-without-features", "medium", o.CanonicalId,
                        $"Module '{o.Name}' has no features.", "Enumerate module features or merge into the parent."));
                    break;
                case T.Addon when o.ParentCanonicalId is null:
                    gaps.Add(new("addon-without-parent", "high", o.CanonicalId,
                        $"Add-on '{o.Name}' has no parent.", "Attach the add-on to a product, module or feature."));
                    break;
            }

            foreach (var reference in AllReferences(o))
                if (!objects.ContainsKey(reference))
                    gaps.Add(new("unresolved-reference", "high", o.CanonicalId,
                        $"'{o.Name}' references '{reference}' which is not in the library.",
                        "Create the referenced object or fix the reference."));
        }

        var inboundTrains = relationships.Where(r => r.RelationshipType == Rel.Trains)
            .Select(r => r.ToCanonicalId).ToHashSet(CI);
        var inboundRunbook = relationships.Where(r => r.RelationshipType == Rel.Supports)
            .Select(r => r.ToCanonicalId).ToHashSet(CI);
        var inboundCertifies = relationships.Where(r => r.RelationshipType == Rel.Certifies)
            .Select(r => r.ToCanonicalId).ToHashSet(CI);

        foreach (var o in objects.Values)
        {
            var hasAcademy = MappingList(o, "academyMappings").Count > 0
                             || DetailList(o, "courses").Count > 0
                             || inboundTrains.Contains(o.CanonicalId);
            if (o.ObjectType is T.Product or T.Module && !hasAcademy)
                gaps.Add(new("capability-without-academy", "medium", o.CanonicalId,
                    $"'{o.Name}' has no Academy coverage.", "Map or author a course for this capability."));

            if (Omega.Operational.Contains(o.OmegaFinalClass, CI) && !inboundRunbook.Contains(o.CanonicalId)
                && DetailList(o, "runbooks").Count == 0 && MappingList(o, "runbookMappings").Count == 0)
                gaps.Add(new("operational-without-runbook", "medium", o.CanonicalId,
                    $"Operational capability '{o.Name}' has no runbook.", "Attach a runbook via runbookMappings/SUPPORTS."));

            if (o.ObjectType == T.Specialty && !inboundCertifies.Contains(o.CanonicalId)
                && DetailList(o, "certifications").Count == 0)
                gaps.Add(new("specialty-without-certification", "low", o.CanonicalId,
                    $"Specialty '{o.Name}' has no certification path.", "Create a certification for this specialty."));

            if (o.ObjectType == T.Certification && DetailList(o, "exams").Count == 0
                && !relationships.Any(r => r.FromCanonicalId == o.CanonicalId
                    && objects.TryGetValue(r.ToCanonicalId, out var x) && x.ObjectType == T.Exam))
                gaps.Add(new("certification-without-exam", "medium", o.CanonicalId,
                    $"Certification '{o.Name}' has no exam.", "Author blueprint + mock exams + practical lab."));

            if (o.ObjectType == T.Role && MappingList(o, "academyMappings").Count == 0
                && DetailList(o, "courses").Count == 0)
                gaps.Add(new("role-without-competence", "low", o.CanonicalId,
                    $"Role '{o.Name}' has no competence requirements.", "Map courses/certifications to this role."));
        }

        // Duplicate codes inside the same (type, parent) namespace.
        var dupes = objects.Values
            .GroupBy(o => (o.ObjectType,
                Parent: (o.ParentCanonicalId ?? string.Empty).ToUpperInvariant(),
                Code: o.Code.ToUpperInvariant()))
            .Where(g => g.Count() > 1);
        foreach (var d in dupes)
            gaps.Add(new("duplicate-capability", "high", d.First().CanonicalId,
                $"Duplicate {d.Key.ObjectType} code '{d.Key.Code}' under '{d.Key.Parent}'.",
                "Merge or rename the conflicting objects."));

        return gaps.OrderBy(g => g.Severity).ThenBy(g => g.Rule).ToList();
    }

    // ---------- universal search (§50) ----------

    public record SearchHit(LibraryObjectEntity Object, double Score, bool Related, string MatchOn);

    /// <summary>
    /// One search across every library. Text hits are scored; first-degree
    /// graph neighbours of hits are returned as related so searching "RTGS"
    /// surfaces the module, its add-ons, roles, courses, certs, runbooks,
    /// controls and connectors together.
    /// </summary>
    public List<SearchHit> Search(
        string query,
        IEnumerable<LibraryObjectEntity> objects,
        IEnumerable<LibraryRelationshipEntity> relationships,
        int limit = 100)
    {
        var q = (query ?? string.Empty).Trim();
        if (q.Length == 0) return new();
        var hits = new List<SearchHit>();

        foreach (var o in objects)
        {
            double score = 0;
            var matchOn = string.Empty;
            if (string.Equals(o.Code, q, StringComparison.OrdinalIgnoreCase)) { score = 100; matchOn = "code"; }
            else if (o.CanonicalId.Contains(q, StringComparison.OrdinalIgnoreCase)) { score = 80; matchOn = "canonicalId"; }
            else if (o.Name.Contains(q, StringComparison.OrdinalIgnoreCase)) { score = 60; matchOn = "name"; }
            else if (List(o.TagsJson).Any(t => t.Contains(q, StringComparison.OrdinalIgnoreCase))) { score = 45; matchOn = "tag"; }
            else if (o.Description.Contains(q, StringComparison.OrdinalIgnoreCase)) { score = 25; matchOn = "description"; }
            if (score > 0) hits.Add(new(o, score, false, matchOn));
        }

        // Neighbour expansion — surfaces the cross-type cluster around a hit.
        var hitIds = hits.Select(h => h.Object.CanonicalId).ToHashSet(CI);
        var neighborIds = new HashSet<string>(CI);
        foreach (var r in relationships)
        {
            if (hitIds.Contains(r.FromCanonicalId) && !hitIds.Contains(r.ToCanonicalId))
                neighborIds.Add(r.ToCanonicalId);
            if (hitIds.Contains(r.ToCanonicalId) && !hitIds.Contains(r.FromCanonicalId))
                neighborIds.Add(r.FromCanonicalId);
        }
        var objectMap = objects.ToDictionary(o => o.CanonicalId, CI);
        // Containment neighbours too.
        foreach (var o in objects)
            if (o.ParentCanonicalId is not null && hitIds.Contains(o.ParentCanonicalId))
                neighborIds.Add(o.CanonicalId);
        foreach (var id in neighborIds)
            if (objectMap.TryGetValue(id, out var n) && !hitIds.Contains(id))
                hits.Add(new(n, 15, true, "graph"));

        return hits.OrderByDescending(h => h.Score)
            .ThenBy(h => h.Object.ObjectType).Take(limit).ToList();
    }

    // ---------- helpers ----------

    /// <summary>Resolve an object by full canonical id, by type+code (KORE://TYPE/CODE), or by bare code.</summary>
    public static LibraryObjectEntity? ResolveByKey(
        IReadOnlyDictionary<string, LibraryObjectEntity> objects, string objectType, string key)
    {
        if (string.IsNullOrWhiteSpace(key)) return null;
        if (objects.TryGetValue(key, out var direct)) return direct;
        var canonical = key.StartsWith("KORE://", StringComparison.Ordinal)
            ? key
            : $"KORE://{UriSegment[objectType]}/{string.Join('/', key.Split('/').Select(Norm))}";
        if (objects.TryGetValue(canonical, out var hit)) return hit;
        return objects.Values.FirstOrDefault(o =>
            o.ObjectType == objectType && string.Equals(o.Code, key, StringComparison.OrdinalIgnoreCase));
    }

    public static string PartyCode(LibraryObjectEntity party) => party.Code;
    public static string ParentCode(LibraryObjectEntity o)
        => o.ParentCanonicalId is null ? string.Empty : Parse(o.ParentCanonicalId).Segments.First();

    public static List<string> StrList(JsonObject answers, params string[] keys)
        => DiscoveryWizardEngine.StrList(answers, keys);

    public static bool Bool(JsonObject answers, params string[] keys)
        => DiscoveryWizardEngine.Bool(answers, keys);
}
