using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.WebhookSign;

/// <summary>
/// Webhook signature oracle for Logic Apps and other callers that cannot compute
/// HMAC-SHA256 natively. Signs the exact payload string it is given with the
/// secret held in the NAMED environment variable — the secret never leaves the
/// function, only the signature is returned.
///
/// Wire format (identical to Common.Fabric.Security.WebhookSignature /
/// HmacWebhookSignatureValidator):
///   X-Webhook-Signature: sha256=&lt;hex(hmac-sha256(secret, payload))&gt;
///
/// Contract: the caller MUST pass the exact bytes it will POST. Logic Apps
/// build the body in a variable, pass @{variables('requestBody')} as
/// "payload", then send that same variable — no reserialization in between.
///
/// Fail-closed: secretKey must be an allowlisted environment variable name
/// (WEBHOOK_SIGN_ALLOWED_KEYS, comma-separated; default GENESIS_WEBHOOK_SECRET)
/// and that variable must actually be set, or the function refuses.
/// </summary>
public sealed class WebhookSignFunction(
    ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "webhook-sign";

    [Function("webhook-sign")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/webhook-sign")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, (body, ctx) =>
        {
            var secretKey = Require(body, "secretKey");
            if (!AllowedKeys().Contains(secretKey, StringComparer.Ordinal))
            {
                return Task.FromResult(CanonicalOutcome.Refuse("SECRET_KEY_NOT_ALLOWED",
                    new { secretKey }));
            }

            var secret = Environment.GetEnvironmentVariable(secretKey);
            if (string.IsNullOrEmpty(secret))
            {
                return Task.FromResult(CanonicalOutcome.Refuse("SECRET_NOT_CONFIGURED",
                    new { secretKey }));
            }

            string payload;
            try
            {
                var node = body["payload"] ??
                    throw new CanonicalRefusalException("PAYLOAD_REQUIRED");
                // An explicitly empty payload is legitimate: GET/bodyless requests
                // sign the empty byte sequence. A missing key is not.
                payload = node is JsonValue v && v.TryGetValue<string>(out var s)
                    ? s
                    : node.ToJsonString();
            }
            catch (CanonicalRefusalException)
            {
                throw;
            }
            catch
            {
                return Task.FromResult(CanonicalOutcome.Refuse("INVALID_PAYLOAD"));
            }

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            var signature = $"sha256={Convert.ToHexString(hash).ToLowerInvariant()}";

            return Task.FromResult(CanonicalOutcome.Ok("SIGNED", new
            {
                signature,
                algorithm = "hmac-sha256",
                header = "X-Webhook-Signature",
                secretKey,
            }));
        }, ct);

    private static IReadOnlyCollection<string> AllowedKeys() =>
        (Environment.GetEnvironmentVariable("WEBHOOK_SIGN_ALLOWED_KEYS")
            ?? "GENESIS_WEBHOOK_SECRET")
        .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
}
