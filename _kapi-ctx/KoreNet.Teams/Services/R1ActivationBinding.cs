using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Teams.Services;

public sealed record R1ActivationReview(string RunbookId, string ParametersSha256, string Image,
    string ExpectedDeploymentUid, string ExpectedResourceVersion, string BindingSha256,
    string CredentialProjectionSha256, bool Execute, bool BootstrapMissing);

public static class R1ActivationBinding
{
    public const string RunbookId = "RB-FNB-R1-ACTIVATION-001";
    public const string ActionName = "ACTIVATE_FNB_R1_CONFIGURATION";
    private static readonly JsonSerializerOptions JsonOptions = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };

    public static R1ActivationReview Validate(JsonElement parameters)
    {
        RequireObject(parameters, ["image", "expectedDeploymentUid", "expectedResourceVersion", "bindingSha256",
            "credentialProjectionSha256", "execute", "bootstrapMissing", "executionIntentObject"], ["preparedBindingJson"]);
        var image = Text(parameters, "image", 256);
        if (!Regex.IsMatch(image, @"\Akorenetsacr\.azurecr\.io/mcp/runbook-executor@sha256:[a-f0-9]{64}\z"))
            throw new ArgumentException("An immutable executor image is required");
        var deploymentUid = Text(parameters, "expectedDeploymentUid", 36);
        if (!Guid.TryParseExact(deploymentUid, "D", out var parsedUid) || parsedUid == Guid.Empty)
            throw new ArgumentException("Deployment UUID is required");
        var resourceVersion = Text(parameters, "expectedResourceVersion", 128);
        var bindingHash = HashField(parameters, "bindingSha256");
        var projectionHash = HashField(parameters, "credentialProjectionSha256");
        var execute = Boolean(parameters, "execute");
        var bootstrap = Boolean(parameters, "bootstrapMissing");
        var intent = parameters.GetProperty("executionIntentObject");
        RequireObject(intent, ["runbookId", "requestedAction", "financialExecution"], []);
        if (Text(intent, "runbookId", 100) != RunbookId || Text(intent, "requestedAction", 100) != ActionName
            || Boolean(intent, "financialExecution"))
            throw new ArgumentException("Only non-payment R1 configuration activation may be reviewed");
        if (parameters.TryGetProperty("preparedBindingJson", out _))
        {
            var protectedBinding = Text(parameters, "preparedBindingJson", 16384);
            if (Sha256(protectedBinding) != bindingHash)
                throw new ArgumentException("Protected binding checksum mismatch; contents withheld");
        }
        return new(RunbookId, Sha256(Canonicalize(parameters)), image, deploymentUid, resourceVersion,
            bindingHash, projectionHash, execute, bootstrap);
    }

    public static string ComputeActionHash(Guid caseId, Guid correlationId, R1ActivationReview review) =>
        Sha256($"{caseId:N}|{ActionName}|{correlationId:N}|{RunbookId}|{review.ParametersSha256}");

    private static string Sha256(string value) => Convert.ToHexString(
        SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

    private static string HashField(JsonElement value, string name)
    {
        var text = Text(value, name, 64);
        return Regex.IsMatch(text, @"\A[a-f0-9]{64}\z") ? text : throw new ArgumentException($"Invalid {name}");
    }

    private static string Text(JsonElement value, string name, int maximumLength)
    {
        var element = value.GetProperty(name);
        if (element.ValueKind != JsonValueKind.String) throw new ArgumentException($"Invalid {name}");
        var text = element.GetString()!;
        if (string.IsNullOrWhiteSpace(text) || text.Length > maximumLength || text.Any(character => character > 127))
            throw new ArgumentException($"{name} requires nonempty ASCII text within its size limit; contents withheld");
        return text;
    }

    private static bool Boolean(JsonElement value, string name) => value.GetProperty(name).ValueKind switch
    {
        JsonValueKind.True => true, JsonValueKind.False => false,
        _ => throw new ArgumentException($"Explicit boolean {name} is required")
    };

    private static void RequireObject(JsonElement value, string[] required, string[] optional)
    {
        if (value.ValueKind != JsonValueKind.Object) throw new ArgumentException("R1 parameters must be an object");
        var names = value.EnumerateObject().Select(property => property.Name).ToArray();
        if (names.Distinct(StringComparer.Ordinal).Count() != names.Length
            || required.Any(name => !names.Contains(name, StringComparer.Ordinal))
            || names.Any(name => !required.Contains(name, StringComparer.Ordinal) && !optional.Contains(name, StringComparer.Ordinal)))
            throw new ArgumentException("Missing, duplicate or unsupported R1 parameter names");
    }

    private static string Canonicalize(JsonElement value) => value.ValueKind switch
    {
        JsonValueKind.Object => "{" + string.Join(",", value.EnumerateObject().OrderBy(property => property.Name, StringComparer.Ordinal)
            .Select(property => JsonSerializer.Serialize(property.Name, JsonOptions) + ":" + Canonicalize(property.Value))) + "}",
        JsonValueKind.String => JsonSerializer.Serialize(value.GetString(), JsonOptions),
        JsonValueKind.True => "true", JsonValueKind.False => "false",
        _ => throw new ArgumentException("Unsupported R1 parameter value")
    };
}