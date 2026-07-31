namespace KoreNet.Platform.Contracts;

/// <summary>
/// Immutable, self-describing metadata for a single tool capability. This is the
/// canonical contract every tool (ASP.NET Core, FastAPI, MCP-native, external, or
/// containerized) publishes to the Tool Hub. It is API-first and versioned; nothing
/// about a tool is hardcoded in the platform.
/// </summary>
public sealed class ToolMetadata
{
    /// <summary>Machine name, dotted namespace form, e.g. <c>invoice.search</c>.</summary>
    public required string Tool { get; init; }

    /// <summary>Human-friendly display name.</summary>
    public required string Name { get; init; }

    /// <summary>What the tool does (surfaced to agents and MCP clients).</summary>
    public string Description { get; init; } = string.Empty;

    /// <summary>Semantic version of this tool revision, e.g. <c>1.2.0</c>.</summary>
    public required string Version { get; init; }

    /// <summary>Capability category used for discovery/grouping, e.g. <c>finance</c>.</summary>
    public string Category { get; init; } = "general";

    /// <summary>Permissions a caller must hold to execute the tool (RBAC/ABAC input).</summary>
    public IReadOnlyList<string> Permissions { get; init; } = Array.Empty<string>();

    /// <summary>Relative execution cost used by governance cost limits and orchestration optimisation.</summary>
    public decimal Cost { get; init; }

    /// <summary>Hard execution timeout in seconds.</summary>
    public int TimeoutSeconds { get; init; } = 30;

    /// <summary>Whether the orchestrator may include this tool in a plan.</summary>
    public bool Orchestratable { get; init; } = true;

    /// <summary>Whether execution requires an approval gate.</summary>
    public bool RequiresApproval { get; init; }

    /// <summary>Whether the tool accepts batched inputs.</summary>
    public bool SupportsBatch { get; init; }

    /// <summary>Whether the tool can stream results.</summary>
    public bool SupportsStreaming { get; init; }

    /// <summary>Whether the tool is advertised through the generated MCP catalog.</summary>
    public bool McpEnabled { get; init; } = true;

    /// <summary>Absolute URL of the unified execute endpoint (<c>POST .../execute</c>).</summary>
    public required Uri Endpoint { get; init; }

    /// <summary>Health probe path exposed by the tool service.</summary>
    public string HealthEndpoint { get; init; } = "/health";

    /// <summary>Schema probe path exposed by the tool service.</summary>
    public string SchemaEndpoint { get; init; } = "/schema";

    /// <summary>Raw JSON Schema (draft 2020-12) describing the tool parameters; used to build MCP <c>inputSchema</c>.</summary>
    public string? InputSchemaJson { get; init; }

    /// <summary>Free-form discovery tags.</summary>
    public IReadOnlyList<string> Tags { get; init; } = Array.Empty<string>();

    /// <summary>ABAC attribute constraints the governance engine evaluates against the caller.</summary>
    public IReadOnlyDictionary<string, string> Attributes { get; init; } =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

    /// <summary>Other tool ids this tool depends on (dependency tracking / digital twin).</summary>
    public IReadOnlyList<string> DependsOn { get; init; } = Array.Empty<string>();

    /// <summary>Validates the required invariants, returning the list of problems (empty = valid).</summary>
    public IReadOnlyList<string> Validate()
    {
        var problems = new List<string>();
        if (string.IsNullOrWhiteSpace(Tool))
            problems.Add("tool is required");
        else if (!System.Text.RegularExpressions.Regex.IsMatch(Tool, "^[a-z0-9]+([._-][a-z0-9]+)*$"))
            problems.Add("tool must be a lowercase dotted identifier (e.g. invoice.search)");
        if (string.IsNullOrWhiteSpace(Name)) problems.Add("name is required");
        if (string.IsNullOrWhiteSpace(Version)) problems.Add("version is required");
        else if (SemanticVersion.TryParse(Version, out _) is false)
            problems.Add($"version '{Version}' is not a valid semantic version");
        if (Cost < 0) problems.Add("cost cannot be negative");
        if (TimeoutSeconds is <= 0 or > 3600) problems.Add("timeoutSeconds must be between 1 and 3600");
        if (!Endpoint.IsAbsoluteUri) problems.Add("endpoint must be an absolute URI");
        return problems;
    }
}
