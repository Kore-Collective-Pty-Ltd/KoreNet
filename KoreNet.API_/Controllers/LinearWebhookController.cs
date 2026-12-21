using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using global::Common.Fabric.Tickets;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using MSTeamsNotification.Module.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Receives Linear webhook callbacks and forwards lifecycle updates to
    /// the originating Teams thread so the channel remains the single pane
    /// of glass for the NCD issuance flow.
    ///
    /// Linear is configured to sign each callback with
    /// <c>Linear-Signature</c>. The shared secret resolves from
    /// <c>LINEAR_WEBHOOK_SIGNING_SECRET</c>, then <c>Linear:WebhookSigningSecret</c>,
    /// then Key Vault <c>LINEAR-WEBHOOK-SIGNING-SECRET</c>; if unset the
    /// controller refuses callbacks (fail closed).
    /// </summary>
    [ApiController]
    [Route("api/v1/webhooks/linear")]
    [AllowAnonymous]
    public class LinearWebhookController : ControllerBase
    {
        private const string SignatureHeader = "Linear-Signature";
        private const string SigningSecretEnvVar = "LINEAR_WEBHOOK_SIGNING_SECRET";

        private readonly ILinearTicketService _linearTicketService;
        private readonly ITeamsNotificationService _teamsNotificationService;
        private readonly ILogger<LinearWebhookController> _logger;
        private readonly IConfiguration _configuration;

        public LinearWebhookController(
            ILinearTicketService linearTicketService,
            ITeamsNotificationService teamsNotificationService,
            ILogger<LinearWebhookController> logger,
            IConfiguration configuration)
        {
            _linearTicketService = linearTicketService;
            _teamsNotificationService = teamsNotificationService;
            _logger = logger;
            _configuration = configuration;
        }
        /// <summary>
        /// Handle a Linear webhook callback (Issue / Comment events).
        /// </summary>
        [HttpPost]
        public async Task<IActionResult> Handle(CancellationToken cancellationToken)
        {
            var signingSecret = await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
                SigningSecretEnvVar,
                "Linear:WebhookSigningSecret",
                "LINEAR-WEBHOOK-SIGNING-SECRET",
                _configuration,
                _logger,
                cancellationToken).ConfigureAwait(false);
            if (string.IsNullOrWhiteSpace(signingSecret))
            {
                _logger.LogError(
                    "Linear webhook rejected: {Env} not configured", SigningSecretEnvVar);
                return StatusCode(StatusCodes.Status503ServiceUnavailable,
                    new { error = $"{SigningSecretEnvVar} not configured" });
            }

            Request.EnableBuffering();
            using var reader = new StreamReader(
                Request.Body, Encoding.UTF8, leaveOpen: true);
            var body = await reader.ReadToEndAsync(cancellationToken).ConfigureAwait(false);
            Request.Body.Position = 0;

            if (!Request.Headers.TryGetValue(SignatureHeader, out var signatureValues)
                || !VerifySignature(body, signatureValues.ToString(), signingSecret))
            {
                _logger.LogWarning("Linear webhook rejected: invalid signature");
                return Unauthorized(new { error = "Invalid signature" });
            }

            LinearWebhookPayload? payload;
            try
            {
                payload = JsonSerializer.Deserialize<LinearWebhookPayload>(body);
            }
            catch (JsonException ex)
            {
                _logger.LogError(ex, "Linear webhook payload did not parse");
                return BadRequest(new { error = "invalid json" });
            }

            if (payload is null || string.IsNullOrWhiteSpace(payload.Type))
            {
                return BadRequest(new { error = "missing payload type" });
            }

            await ForwardToTeamsAsync(payload, cancellationToken).ConfigureAwait(false);
            return Ok(new { accepted = true });
        }

        private async Task ForwardToTeamsAsync(
            LinearWebhookPayload payload, CancellationToken cancellationToken)
        {
            // For Comment events, data.id is the comment id — the parent issue
            // id lives in data.issue.id. For Issue events, data.id is the issue id.
            var issueId = string.Equals(payload.Type, "Comment", StringComparison.OrdinalIgnoreCase)
                ? payload.Data?.Issue?.Id
                : payload.Data?.Id;
            if (string.IsNullOrWhiteSpace(issueId))
            {
                return;
            }

            var thread = await _linearTicketService
                .GetTeamsThreadForIssueAsync(issueId, cancellationToken)
                .ConfigureAwait(false);
            if (thread is null)
            {
                _logger.LogDebug(
                    "Linear webhook for issue {IssueId} has no Teams thread mapping — dropping",
                    issueId);
                return;
            }

            var summary = BuildSummary(payload);
            var alert = new TeamsAlert(
                ChannelId: thread.ChannelId,
                AlertType: "ncd-issuance-ticket-update",
                Severity: "Info",
                Title: $"Linear update: {payload.Data?.Identifier ?? issueId}",
                Description: summary,
                Source: "linear",
                Timestamp: DateTime.UtcNow,
                AdditionalInfo: new Dictionary<string, string>
                {
                    ["issueId"] = issueId,
                    ["rootMessageId"] = thread.RootMessageId,
                    ["teamId"] = thread.TeamId,
                    ["linearType"] = payload.Type ?? string.Empty,
                    ["linearAction"] = payload.Action ?? string.Empty,
                });

            await _teamsNotificationService.SendAlertAsync(alert).ConfigureAwait(false);
        }

        private static string BuildSummary(LinearWebhookPayload payload)
        {
            var action = payload.Action ?? "updated";
            if (string.Equals(payload.Type, "Comment", StringComparison.OrdinalIgnoreCase))
            {
                return $"New comment: {payload.Data?.Body ?? "(no body)"}";
            }
            if (payload.Data?.State?.Name is { } stateName)
            {
                return $"Issue {action}: status now {stateName}";
            }
            return $"Issue {action}";
        }

        private static bool VerifySignature(string body, string signatureHeader, string secret)
        {
            if (string.IsNullOrWhiteSpace(signatureHeader))
            {
                return false;
            }

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var computed = Convert.ToHexString(
                hmac.ComputeHash(Encoding.UTF8.GetBytes(body))).ToLowerInvariant();

            return CryptographicOperations.FixedTimeEquals(
                Encoding.UTF8.GetBytes(computed),
                Encoding.UTF8.GetBytes(signatureHeader.Trim().ToLowerInvariant()));
        }

        private sealed record LinearWebhookPayload(
            [property: JsonPropertyName("action")] string? Action,
            [property: JsonPropertyName("type")] string? Type,
            [property: JsonPropertyName("data")] LinearWebhookData? Data);

        private sealed record LinearWebhookData(
            [property: JsonPropertyName("id")] string? Id,
            [property: JsonPropertyName("identifier")] string? Identifier,
            [property: JsonPropertyName("url")] string? Url,
            [property: JsonPropertyName("body")] string? Body,
            [property: JsonPropertyName("state")] LinearWebhookState? State,
            [property: JsonPropertyName("issue")] LinearWebhookIssueRef? Issue);

        private sealed record LinearWebhookIssueRef(
            [property: JsonPropertyName("id")] string? Id);

        private sealed record LinearWebhookState(
            [property: JsonPropertyName("name")] string? Name);
    }
}
