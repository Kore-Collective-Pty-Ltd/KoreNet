using System.Security.Cryptography;
using System.Text;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Errors;

/// <summary>
/// Normalizes a raw error report into the canonical shape: source, severity, fingerprint.
/// The fingerprint dedupes downstream - identical source+code+normalized message is one error.
/// </summary>
public sealed class ErrorNormalizeFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "error-normalize";

    internal const string Kind = "error";

    private static readonly string[] Severities = ["info", "low", "medium", "high", "critical"];

    internal static string Fingerprint(string source, string code, string message)
    {
        var normalized = string.Concat(
            message.ToLowerInvariant().Select(c => char.IsLetterOrDigit(c) ? c : ' '));
        normalized = string.Join(' ', normalized.Split(' ', StringSplitOptions.RemoveEmptyEntries));
        return Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes($"{source}|{code}|{normalized}")))[..16]
            .ToLowerInvariant();
    }

    [Function("error-normalize")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/error-normalize")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var source = Require(body, "source");
            var message = Require(body, "message");
            var code = Str(body, "code") ?? "unclassified";
            var severity = (Str(body, "severity") ?? "medium").ToLowerInvariant();
            if (!Severities.Contains(severity))
            {
                return Task.FromResult(CanonicalOutcome.Refuse("UNKNOWN_SEVERITY",
                    new { severity, declared = Severities }));
            }

            return Task.FromResult(CanonicalOutcome.Ok("ERROR_NORMALIZED", new
            {
                source,
                code,
                severity,
                fingerprint = Fingerprint(source, code, message),
                correlationId = ctx.CorrelationId,
            }));
        }, ct);
}
