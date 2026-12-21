using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

public sealed record KrptVersionDeployedReceipt(
    string Status, int? ExitCode, string StdoutTail, string StderrTail);

public sealed record KrptVersionDeployedObservation(
    string RunbookId, string CorrelationId, string Namespace, string Deployment,
    string Container, string TargetImage, string ReplacedSpecImage, string RollbackImage);

public static class KrptVersionDeployedReceiptAdapter
{
    public const string RunbookId = "RB-DEFAULT-KORENET-API-ROLLOUT-001";
    public const int MaximumReceiptCharacters = 16384;
    private static readonly Regex ImagePattern = new(
        @"\Akorenetsacr\.azurecr\.io/korenet-api@sha256:[a-f0-9]{64}\z",
        RegexOptions.CultureInvariant | RegexOptions.NonBacktracking);

    public static KrptVersionDeployedObservation? Observe(
        KrptVersionDeployedReceipt receipt, string correlationId)
    {
        ArgumentNullException.ThrowIfNull(receipt);
        if (receipt.Status != "COMPLETED" || receipt.ExitCode != 0 ||
            receipt.StderrTail != "" || receipt.StdoutTail is not { Length: > 0 and <= MaximumReceiptCharacters } ||
            string.IsNullOrWhiteSpace(correlationId))
            return null;

        var lines = receipt.StdoutTail.Replace("\r\n", "\n", StringComparison.Ordinal).Split('\n');
        if (lines.Length < 4 || !lines[1].StartsWith("liveImage=", StringComparison.Ordinal) ||
            !lines[2].StartsWith("serviceHealth=", StringComparison.Ordinal) ||
            !lines.Skip(3).Any(line => line.StartsWith("publicHealth=", StringComparison.Ordinal)))
            return null;

        try
        {
            using var document = JsonDocument.Parse(lines[0], new JsonDocumentOptions { MaxDepth = 4 });
            var plan = document.RootElement;
            if (plan.ValueKind != JsonValueKind.Object) return null;
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in plan.EnumerateObject())
                if (!names.Add(property.Name) || property.Value.ValueKind != JsonValueKind.String)
                    return null;
            if (!names.SetEquals(new[] { "runbookId", "correlationId", "namespace", "deployment",
                    "container", "targetImage", "replacedSpecImage", "rollbackImage" }))
                return null;

            var observation = new KrptVersionDeployedObservation(
                plan.GetProperty("runbookId").GetString()!, plan.GetProperty("correlationId").GetString()!,
                plan.GetProperty("namespace").GetString()!, plan.GetProperty("deployment").GetString()!,
                plan.GetProperty("container").GetString()!, plan.GetProperty("targetImage").GetString()!,
                plan.GetProperty("replacedSpecImage").GetString()!, plan.GetProperty("rollbackImage").GetString()!);
            return observation.RunbookId == RunbookId && observation.CorrelationId == correlationId &&
                observation.Namespace == "default" && observation.Deployment == "korenet-korenet-api" &&
                observation.Container == "korenet-korenet-api" && ImagePattern.IsMatch(observation.TargetImage) &&
                ImagePattern.IsMatch(observation.RollbackImage) &&
                observation.ReplacedSpecImage is { Length: > 0 and <= 512 } &&
                !observation.ReplacedSpecImage.Any(char.IsControl) &&
                lines[1] == "liveImage=" + observation.TargetImage
                    ? observation : null;
        }
        catch (JsonException)
        {
            return null;
        }
    }
}