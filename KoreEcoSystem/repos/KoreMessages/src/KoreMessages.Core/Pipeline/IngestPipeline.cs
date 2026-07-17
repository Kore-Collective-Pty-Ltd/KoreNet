using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using KoreMessages.Core.Models;
using KoreMessages.Core.SchemaRegistry;
using Microsoft.Extensions.Logging;

namespace KoreMessages.Core.Pipeline;

public sealed class IngestPipeline
{
    private readonly ILogger<IngestPipeline> _logger;
    private readonly CanonicalSchemaRegistry _registry;

    public IngestPipeline(ILogger<IngestPipeline> logger, CanonicalSchemaRegistry? registry = null)
    {
        _logger = logger;
        _registry = registry ?? KnownSchemas.Registry;
    }

    public MessageEnvelope Process(string rawPayload, string schemaType, string? correlationId = null, string? schemaVersion = null)
    {
        // Step 1: Validate schema
        var schema = _registry.Resolve(schemaType, schemaVersion);

        // Step 2: Canonicalize
        var canonical = CanonicalizePayload(rawPayload);
        var payload = JsonNode.Parse(canonical) as JsonObject
            ?? throw new ArgumentException("Message payload must be a JSON object", nameof(rawPayload));
        var missingFields = schema.RequiredFields.Where(field => !payload.ContainsKey(field)).ToArray();
        if (missingFields.Length > 0)
            throw new InvalidOperationException($"Schema validation failed; missing required fields: {string.Join(",", missingFields)}");
        ValidateFieldConstraints(payload, schema.FieldConstraints);
        var hash = ComputeHash(canonical);

        // Step 3: Create envelope (LICK signing done externally)
        var envelope = new MessageEnvelope
        {
            EnvelopeId = Guid.NewGuid().ToString("N"),
            MessageType = schemaType,
            SchemaType = schemaType,
            SchemaVersion = schema.Version,
            RawPayload = rawPayload,
            CanonicalPayload = canonical,
            CanonicalHash = hash,
            CorrelationId = correlationId,
            Status = "Validated"
        };

        _logger.LogInformation("Message ingested: {EnvelopeId}, schema: {Schema}", envelope.EnvelopeId, schemaType);
        return envelope;
    }

    public string CanonicalizePayload(string json)
    {
        var node = JsonNode.Parse(json) ?? throw new ArgumentException("Invalid JSON");
        var sorted = SortNode(node);
        return sorted.ToJsonString(new JsonSerializerOptions
        {
            WriteIndented = false,
            Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
        });
    }

    private static string ComputeHash(string canonical)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(canonical));
        return Convert.ToHexStringLower(hash);
    }

    private static void ValidateFieldConstraints(JsonObject payload, IReadOnlyList<SchemaFieldConstraint> constraints)
    {
        foreach (var constraint in constraints)
        {
            JsonNode? current = payload;
            foreach (var segment in constraint.JsonPath.Split('.', StringSplitOptions.RemoveEmptyEntries))
            {
                current = current is JsonObject currentObject && currentObject.TryGetPropertyValue(segment, out var child)
                    ? child
                    : null;
                if (current is null) break;
            }

            if (current is null)
            {
                if (constraint.Required)
                    throw new InvalidOperationException($"Schema validation failed; missing required path: {constraint.JsonPath}");
                continue;
            }

            var actualKind = JsonSerializer.SerializeToElement(current).ValueKind;
            if (actualKind != constraint.ExpectedKind)
                throw new InvalidOperationException(
                    $"Schema validation failed; path {constraint.JsonPath} expected {constraint.ExpectedKind} but was {actualKind}");
        }
    }

    private static JsonNode SortNode(JsonNode node)
    {
        if (node is JsonObject obj)
        {
            var sorted = new JsonObject();
            foreach (var kvp in obj.OrderBy(k => k.Key, StringComparer.Ordinal))
                sorted[kvp.Key] = kvp.Value is null ? null : SortNode(kvp.Value.DeepClone());
            return sorted;
        }
        if (node is JsonArray arr)
        {
            var sortedArr = new JsonArray();
            foreach (var item in arr)
                sortedArr.Add(item is null ? null : SortNode(item.DeepClone()));
            return sortedArr;
        }
        return node.DeepClone();
    }
}
