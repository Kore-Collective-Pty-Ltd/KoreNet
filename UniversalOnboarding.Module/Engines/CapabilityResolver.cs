using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Capability → Module resolution with dependency-graph handling (§12–§13).
/// Templates select capabilities; capabilities map to modules; the resolver
/// topologically sorts the closure, pulls in missing dependencies, rejects
/// incompatible combinations, and flags modules still in the enrichment queue.
/// </summary>
public class CapabilityResolver
{
    public class ResolutionResult
    {
        /// <summary>Modules in dependency order (dependencies first).</summary>
        public List<ModuleCatalogEntity> OrderedModules { get; set; } = new();
        /// <summary>Dependencies auto-included that were not explicitly selected.</summary>
        public List<string> ImplicitDependencies { get; set; } = new();
        /// <summary>Modules whose production_status is enrichment_queue (§13).</summary>
        public List<string> EnrichmentQueue { get; set; } = new();
        /// <summary>Module keys requested but absent from the catalogue — orphan prevention.</summary>
        public List<string> MissingModules { get; set; } = new();
        public List<string> Incompatibilities { get; set; } = new();
        public bool Ok => MissingModules.Count == 0 && Incompatibilities.Count == 0;
    }

    public ResolutionResult Resolve(
        IEnumerable<string> capabilityKeys,
        IReadOnlyDictionary<string, CapabilityEntity> capabilities,
        IReadOnlyDictionary<string, ModuleCatalogEntity> modules,
        IEnumerable<string>? explicitModuleKeys = null)
    {
        var result = new ResolutionResult();
        var selected = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        foreach (var capKey in capabilityKeys.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            if (!capabilities.TryGetValue(capKey, out var cap))
                continue; // unknown capability — surfaced by validation layer
            foreach (var mk in TemplateResolver.ParseStringList(cap.ModuleKeysJson))
                selected.Add(mk);
        }
        foreach (var mk in explicitModuleKeys ?? Enumerable.Empty<string>())
            selected.Add(mk);

        // Expand dependency closure.
        var queue = new Queue<string>(selected);
        while (queue.Count > 0)
        {
            var key = queue.Dequeue();
            if (!modules.TryGetValue(key, out var module))
            {
                result.MissingModules.Add(key);
                continue;
            }
            foreach (var dep in TemplateResolver.ParseStringList(module.DependenciesJson))
            {
                if (selected.Add(dep))
                {
                    result.ImplicitDependencies.Add(dep);
                    queue.Enqueue(dep);
                }
            }
        }

        // Incompatibility check.
        foreach (var key in selected)
        {
            if (!modules.TryGetValue(key, out var module)) continue;
            foreach (var bad in TemplateResolver.ParseStringList(module.IncompatibleModulesJson))
                if (selected.Contains(bad))
                    result.Incompatibilities.Add($"{key} ✗ {bad}");
        }

        // Topological sort (Kahn) — deterministic order, cycle-safe.
        var indegree = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        var dependents = new Dictionary<string, List<string>>(StringComparer.OrdinalIgnoreCase);
        foreach (var key in selected)
        {
            if (!modules.TryGetValue(key, out var module)) continue;
            indegree[key] = 0;
            foreach (var dep in TemplateResolver.ParseStringList(module.DependenciesJson))
            {
                if (!selected.Contains(dep)) continue;
                (dependents.TryGetValue(dep, out var list) ? list : dependents[dep] = new()).Add(key);
                indegree[key]++;
            }
        }
        var ready = new SortedSet<string>(indegree.Where(kv => kv.Value == 0).Select(kv => kv.Key),
            StringComparer.OrdinalIgnoreCase);
        var ordered = new List<string>();
        while (ready.Count > 0)
        {
            var key = ready.Min!;
            ready.Remove(key);
            ordered.Add(key);
            foreach (var dep in dependents.GetValueOrDefault(key) ?? new List<string>())
            {
                if (--indegree[dep] == 0) ready.Add(dep);
            }
        }
        // Any leftover keys are part of a dependency cycle — surface them, fail closed.
        var leftover = selected.Where(k => !ordered.Contains(k) && indegree.ContainsKey(k)).ToList();
        foreach (var cyc in leftover)
            result.Incompatibilities.Add($"dependency cycle involving {cyc}");

        foreach (var key in ordered)
        {
            var module = modules[key];
            result.OrderedModules.Add(module);
            if (module.ProductionStatus == "enrichment_queue")
                result.EnrichmentQueue.Add(key);
        }
        return result;
    }
}
