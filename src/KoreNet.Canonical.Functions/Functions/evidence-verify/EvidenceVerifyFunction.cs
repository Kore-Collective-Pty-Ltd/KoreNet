using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Evidence;

/// <summary>
/// Recomputes an evidence record's digest against supplied content (or the stored content when
/// none is supplied). A mismatch refuses loudly - drift in a sealed record is a finding, not
/// a pass.
/// </summary>
public sealed class EvidenceVerifyFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "evidence-verify";

    [Function("evidence-verify")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/evidence-verify")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var evidenceId = Require(body, "evidenceId");
            var record = await Store.GetAsync(EvidenceCreateFunction.Kind, evidenceId, ct)
                ?? throw new CanonicalRefusalException("EVIDENCE_NOT_FOUND");

            var content = Str(body, "content") ?? record["content"]!.GetValue<string>();
            var actual = EvidenceCreateFunction.Digest(content);
            var expected = record["digest"]!.GetValue<string>();
            if (!string.Equals(actual, expected, StringComparison.Ordinal))
            {
                return CanonicalOutcome.Refuse("EVIDENCE_MISMATCH",
                    new { evidenceId, expected, actual, isSealed = record["sealed"]!.GetValue<bool>() });
            }

            return CanonicalOutcome.Ok("EVIDENCE_VERIFIED", new
            {
                evidenceId,
                digest = expected,
                isSealed = record["sealed"]!.GetValue<bool>(),
                // Internal consistency only - the digest proves the record is unchanged, not
                // that the underlying claim is true.
                externallyVerified = false,
            });
        }, ct);
}
