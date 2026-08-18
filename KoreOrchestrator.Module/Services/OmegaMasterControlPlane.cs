using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreOrchestrator.Module.Models;

namespace KoreOrchestrator.Module.Services;

public interface IOmegaMasterControlPlane
{
    OmegaOperationResult Evaluate(OmegaOperationRequest request);
}

public sealed class OmegaMasterControlPlane : IOmegaMasterControlPlane
{
    private static readonly OmegaOrchestrationStage[] RequiredStages =
        Enum.GetValues<OmegaOrchestrationStage>();
    private const int Sha256HexLength = 64;

    public OmegaOperationResult Evaluate(OmegaOperationRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        ValidateMetadata(request);

        using var payload = ParseStrict(request.RawPayload);
        var payloadHash = Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(Canonicalize(payload.RootElement))))
            .ToLowerInvariant();

        var completedStages = new List<OmegaOrchestrationStage>(RequiredStages.Length);
        for (var index = 0; index < RequiredStages.Length; index++)
        {
            var requiredStage = RequiredStages[index];
            if (index >= request.StageEvidence.Count)
            {
                return Reject(request, payloadHash, requiredStage, completedStages, "required_stage_missing");
            }

            var evidence = request.StageEvidence[index];
            if (evidence.Stage != requiredStage)
            {
                return Reject(request, payloadHash, requiredStage, completedStages, "stage_order_invalid");
            }

            if (!HasValidEvidence(evidence))
            {
                return Reject(request, payloadHash, requiredStage, completedStages, "stage_evidence_invalid");
            }

            if (evidence.TimestampUtc < request.TimestampUtc)
            {
                return Reject(request, payloadHash, requiredStage, completedStages, "stage_evidence_predates_command");
            }

            if (requiredStage == OmegaOrchestrationStage.ConfirmExternally &&
                (evidence.Source != OmegaEvidenceSource.ExternalFinancialSystem || !evidence.IndependentlyVerified))
            {
                return Reject(request, payloadHash, requiredStage, completedStages, "external_confirmation_unverified");
            }

            if (requiredStage == OmegaOrchestrationStage.Reconcile &&
                (evidence.Source != OmegaEvidenceSource.ReconciliationEngine || !evidence.IndependentlyVerified))
            {
                return Reject(request, payloadHash, requiredStage, completedStages, "reconciliation_unverified");
            }

            completedStages.Add(requiredStage);
        }

        if (request.StageEvidence.Count != RequiredStages.Length)
        {
            return Reject(request, payloadHash, null, completedStages, "unexpected_stage_evidence");
        }

        var auditId = CreateAuditId(request, payloadHash, "ALLOW");
        return new OmegaOperationResult(
            true,
            "ALLOW",
            "all_required_stages_passed",
            payloadHash,
            auditId,
            request.RequestedTruthState,
            null,
            completedStages);
    }

    private static bool HasValidEvidence(OmegaStageEvidence evidence)
    {
        return evidence.Passed &&
               !string.IsNullOrWhiteSpace(evidence.EvidenceReference) &&
               !string.IsNullOrWhiteSpace(evidence.SourceAuthority) &&
               evidence.EvidenceHash.Length == Sha256HexLength &&
               evidence.EvidenceHash.All(Uri.IsHexDigit);
    }

    private static void ValidateMetadata(OmegaOperationRequest request)
    {
        var requiredValues = new Dictionary<string, string?>
        {
            [nameof(request.CommandId)] = request.CommandId,
            [nameof(request.CorrelationId)] = request.CorrelationId,
            [nameof(request.CausationId)] = request.CausationId,
            [nameof(request.ActorId)] = request.ActorId,
            [nameof(request.PolicyVersion)] = request.PolicyVersion,
            [nameof(request.AuthorizationReference)] = request.AuthorizationReference
        };

        var missing = requiredValues.FirstOrDefault(value => string.IsNullOrWhiteSpace(value.Value));
        if (missing.Key is not null)
        {
            throw new ArgumentException($"{missing.Key} is required.", nameof(request));
        }

        if (string.IsNullOrWhiteSpace(request.RawPayload))
        {
            throw new ArgumentException("RawPayload is required.", nameof(request));
        }

        if (request.StageEvidence is null)
        {
            throw new ArgumentException("StageEvidence is required.", nameof(request));
        }
    }

    private static JsonDocument ParseStrict(string rawPayload)
    {
        var reader = new Utf8JsonReader(
            Encoding.UTF8.GetBytes(rawPayload),
            new JsonReaderOptions { CommentHandling = JsonCommentHandling.Disallow, AllowTrailingCommas = false });
        var propertyScopes = new Stack<HashSet<string>>();

        while (reader.Read())
        {
            if (reader.TokenType == JsonTokenType.StartObject)
            {
                propertyScopes.Push(new HashSet<string>(StringComparer.Ordinal));
            }
            else if (reader.TokenType == JsonTokenType.PropertyName)
            {
                if (propertyScopes.Count == 0 || !propertyScopes.Peek().Add(reader.GetString()!))
                {
                    throw new JsonException($"Duplicate JSON property '{reader.GetString()}'.");
                }
            }
            else if (reader.TokenType == JsonTokenType.EndObject)
            {
                propertyScopes.Pop();
            }
        }

        return JsonDocument.Parse(rawPayload, new JsonDocumentOptions
        {
            CommentHandling = JsonCommentHandling.Disallow,
            AllowTrailingCommas = false
        });
    }

    private static string Canonicalize(JsonElement element)
    {
        using var stream = new MemoryStream();
        using (var writer = new Utf8JsonWriter(stream))
        {
            WriteCanonical(element, writer);
        }

        return Encoding.UTF8.GetString(stream.ToArray());
    }

    private static void WriteCanonical(JsonElement element, Utf8JsonWriter writer)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                writer.WriteStartObject();
                foreach (var property in element.EnumerateObject().OrderBy(property => property.Name, StringComparer.Ordinal))
                {
                    writer.WritePropertyName(property.Name);
                    WriteCanonical(property.Value, writer);
                }
                writer.WriteEndObject();
                break;
            case JsonValueKind.Array:
                writer.WriteStartArray();
                foreach (var item in element.EnumerateArray())
                {
                    WriteCanonical(item, writer);
                }
                writer.WriteEndArray();
                break;
            default:
                element.WriteTo(writer);
                break;
        }
    }

    private static OmegaOperationResult Reject(
        OmegaOperationRequest request,
        string payloadHash,
        OmegaOrchestrationStage? failedStage,
        IReadOnlyList<OmegaOrchestrationStage> completedStages,
        string reason)
    {
        return new OmegaOperationResult(
            false,
            "DENY",
            reason,
            payloadHash,
            CreateAuditId(request, payloadHash, $"DENY:{reason}"),
            OmegaSettlementTruthState.NotVisible,
            failedStage,
            completedStages.ToArray());
    }

    private static string CreateAuditId(OmegaOperationRequest request, string payloadHash, string decision)
    {
        var material = string.Join('|', request.CommandId, request.CorrelationId, request.PolicyVersion, payloadHash, decision);
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(material))).ToLowerInvariant();
        return $"omega-audit-{hash[..24]}";
    }
}