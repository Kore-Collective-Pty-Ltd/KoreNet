using System.Text.Json.Nodes;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.ToolHub;

namespace KoreNet.Platform.Mcp;

/// <summary>An MCP tool entry as advertised on <c>GET /mcp</c>.</summary>
public sealed class McpTool
{
    public required string Name { get; init; }
    public required string Description { get; init; }

    /// <summary>JSON Schema for the tool inputs (MCP <c>inputSchema</c>).</summary>
    public required JsonObject InputSchema { get; init; }

    /// <summary>KoreNet governance/versioning metadata attached under an <c>_meta</c> extension.</summary>
    public required JsonObject Meta { get; init; }
}

/// <summary>The generated MCP catalog.</summary>
public sealed class McpCatalog
{
    public required string ProtocolVersion { get; init; }
    public required JsonObject ServerInfo { get; init; }
    public required IReadOnlyList<McpTool> Tools { get; init; }
    public DateTimeOffset GeneratedUtc { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Generates MCP definitions automatically from Tool Hub metadata. There is no hardcoded
/// MCP catalog — when a tool registers, the Tool Hub updates and the catalog regenerates on
/// the next read, so agents discover the tool with no restart. Generation honors tenant,
/// agent, permission, channel, approval, and MCP-enabled filtering.
/// </summary>
public interface IMcpCatalogGenerator
{
    McpCatalog Generate(ToolQuery query, string serverName = "korenet-platform", string serverVersion = "1.0.0");
}

/// <summary>Default MCP catalog generator projecting the active servable tools.</summary>
public sealed class McpCatalogGenerator : IMcpCatalogGenerator
{
    private const string McpProtocolVersion = "2025-06-18";

    private readonly IToolRegistry _registry;

    public McpCatalogGenerator(IToolRegistry registry) => _registry = registry;

    /// <inheritdoc />
    public McpCatalog Generate(ToolQuery query, string serverName = "korenet-platform", string serverVersion = "1.0.0")
    {
        ArgumentNullException.ThrowIfNull(query);

        // MCP catalog only ever advertises MCP-enabled, servable tools.
        var effectiveQuery = new ToolQuery
        {
            TenantId = query.TenantId,
            AgentId = query.AgentId,
            Category = query.Category,
            Channel = query.Channel,
            McpOnly = true,
            OrchestratableOnly = query.OrchestratableOnly,
            IncludeDisabled = false,
        };

        var tools = _registry.Discover(effectiveQuery)
            .Select(ToMcpTool)
            .ToList();

        return new McpCatalog
        {
            ProtocolVersion = McpProtocolVersion,
            ServerInfo = new JsonObject
            {
                ["name"] = serverName,
                ["version"] = serverVersion,
            },
            Tools = tools,
        };
    }

    private static McpTool ToMcpTool(ToolDescriptor d)
    {
        var schema = ParseSchema(d.Metadata.InputSchemaJson);

        var meta = new JsonObject
        {
            ["tool"] = d.Metadata.Tool,
            ["version"] = d.Metadata.Version,
            ["category"] = d.Metadata.Category,
            ["channel"] = d.Channel.ToString(),
            ["requiresApproval"] = d.Metadata.RequiresApproval,
            ["orchestratable"] = d.Metadata.Orchestratable,
            ["supportsBatch"] = d.Metadata.SupportsBatch,
            ["supportsStreaming"] = d.Metadata.SupportsStreaming,
            ["cost"] = d.Metadata.Cost,
            ["permissions"] = new JsonArray(d.Metadata.Permissions.Select(p => (JsonNode)p!).ToArray()),
        };

        return new McpTool
        {
            Name = d.Metadata.Tool,
            Description = string.IsNullOrWhiteSpace(d.Metadata.Description) ? d.Metadata.Name : d.Metadata.Description,
            InputSchema = schema,
            Meta = meta,
        };
    }

    private static JsonObject ParseSchema(string? schemaJson)
    {
        if (!string.IsNullOrWhiteSpace(schemaJson))
        {
            try
            {
                if (JsonNode.Parse(schemaJson) is JsonObject parsed)
                    return parsed;
            }
            catch (System.Text.Json.JsonException)
            {
                // Fall through to the permissive default schema on malformed metadata.
            }
        }

        return new JsonObject
        {
            ["type"] = "object",
            ["properties"] = new JsonObject(),
            ["additionalProperties"] = true,
        };
    }
}
