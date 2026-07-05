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

    public IngestPipeline(ILogger<IngestPipeline> logger) => _logger = logger;

    public MessageEnvelope Process(string rawPayload, string schemaType, string? correlationId = null)
    {
        // Step 1: Validate schema
        if (!KnownSchemas.All.ContainsKey(schemaType))
            throw new InvalidOperationException($"Unknown schema type: {schemaType}. Fail closed.");

        // Step 2: Canonicalize
        var canonical = Canonicalize(rawPayload);
        var hash = ComputeHash(canonical);

        // Step 3: Create envelope (LICK signing done externally)
        var envelope = new MessageEnvelope
        {
            EnvelopeId = Guid.NewGuid().ToString("N"),
            MessageType = schemaType,
            SchemaType = schemaType,
            SchemaVersion = KnownSchemas.All[schemaType].Version,
            RawPayload = rawPayload,
            CanonicalPayload = canonical,
            CanonicalHash = hash,
            CorrelationId = correlationId,
            Status = "Validated"
        };

        _logger.LogInformation("Message ingested: {EnvelopeId}, schema: {Schema}", envelope.EnvelopeId, schemaType);
        return envelope;
    }

    private static string Canonicalize(string json)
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
