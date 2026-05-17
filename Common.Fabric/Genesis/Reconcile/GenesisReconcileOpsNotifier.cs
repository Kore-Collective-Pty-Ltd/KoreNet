using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.Genesis.Reconcile
{
    /// <summary>
    /// Interface for Genesis Reconcile ops notifications.
    /// </summary>
    public interface IGenesisReconcileOpsNotifier
    {
        Task SendPreRunNotificationAsync(
            string runId,
            GenesisReconcileRequest request,
            ReconcilePlan plan,
            CancellationToken ct = default);

        Task SendPostRunNotificationAsync(
            string runId,
            GenesisReconcileRequest request,
            GenesisReconcileCompletionCertificate certificate,
            CancellationToken ct = default);

        Task SendNotificationAsync(
            OpsNotificationMessage notification,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Genesis Reconcile ops notifier implementation.
    /// Supports email, Teams, and webhook notifications.
    /// </summary>
    public class GenesisReconcileOpsNotifier : IGenesisReconcileOpsNotifier
    {
        private readonly ILogger<GenesisReconcileOpsNotifier> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly GenesisReconcileConfig _config;

        public GenesisReconcileOpsNotifier(
            ILogger<GenesisReconcileOpsNotifier> logger,
            IHttpClientFactory httpClientFactory,
            IOptions<GenesisReconcileConfig> config)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _config = config.Value;
        }

        public async Task SendPreRunNotificationAsync(
            string runId,
            GenesisReconcileRequest request,
            ReconcilePlan plan,
            CancellationToken ct = default)
        {
            var subject = $"[Genesis Reconcile] About to Execute - Run {runId}";
            var body = BuildPreRunNotificationBody(runId, request, plan);

            var notification = new OpsNotificationMessage
            {
                RunId = runId,
                NotificationType = "PRE_RUN",
                Subject = subject,
                Body = body,
                Destinations = request.OpsDestinations
            };

            await SendNotificationAsync(notification, ct);
        }

        public async Task SendPostRunNotificationAsync(
            string runId,
            GenesisReconcileRequest request,
            GenesisReconcileCompletionCertificate certificate,
            CancellationToken ct = default)
        {
            var subject = $"[Genesis Reconcile] Completed - Run {runId}";
            var body = BuildPostRunNotificationBody(runId, request, certificate);

            var notification = new OpsNotificationMessage
            {
                RunId = runId,
                NotificationType = "POST_RUN",
                Subject = subject,
                Body = body,
                Destinations = request.OpsDestinations
            };

            await SendNotificationAsync(notification, ct);
        }

        public async Task SendNotificationAsync(
            OpsNotificationMessage notification,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Sending {NotificationType} notification for run {RunId}",
                notification.NotificationType, notification.RunId);

            var tasks = new List<Task>();

            if (notification.Destinations.Emails?.Count > 0)
            {
                tasks.Add(SendEmailNotificationAsync(notification, ct));
            }

            if (!string.IsNullOrEmpty(notification.Destinations.TeamsChannel))
            {
                tasks.Add(SendTeamsNotificationAsync(notification, ct));
            }

            if (notification.Destinations.WebhookUrls?.Count > 0)
            {
                foreach (var webhookUrl in notification.Destinations.WebhookUrls)
                {
                    tasks.Add(SendWebhookNotificationAsync(notification, webhookUrl, ct));
                }
            }

            try
            {
                await Task.WhenAll(tasks);
                notification.Success = true;
                notification.SentAt = DateTime.UtcNow;

                _logger.LogInformation(
                    "Successfully sent {NotificationType} notification for run {RunId}",
                    notification.NotificationType, notification.RunId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Error sending {NotificationType} notification for run {RunId}",
                    notification.NotificationType, notification.RunId);

                notification.Success = false;
                notification.ErrorMessage = ex.Message;
            }
        }

        private async Task SendEmailNotificationAsync(
            OpsNotificationMessage notification,
            CancellationToken ct)
        {
            try
            {
                var client = _httpClientFactory.CreateClient("EmailService");

                var emailPayload = new
                {
                    to = notification.Destinations.Emails,
                    from = "acbops@korenet.cloud",
                    subject = notification.Subject,
                    body = notification.Body,
                    isHtml = true,
                    priority = "high"
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(emailPayload),
                    Encoding.UTF8,
                    "application/json");

                var emailEndpoint = Environment.GetEnvironmentVariable("OPS_EMAIL_ENDPOINT")
                    ?? "https://api.korenet.cloud/ops/email";

                var response = await client.PostAsync(emailEndpoint, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation(
                        "Email notification sent for run {RunId} to {Recipients}",
                        notification.RunId, string.Join(", ", notification.Destinations.Emails ?? new List<string>()));
                }
                else
                {
                    _logger.LogWarning(
                        "Email notification failed for run {RunId}. Status: {StatusCode}",
                        notification.RunId, response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending email notification for run {RunId}", notification.RunId);
            }
        }

        private async Task SendTeamsNotificationAsync(
            OpsNotificationMessage notification,
            CancellationToken ct)
        {
            try
            {
                var client = _httpClientFactory.CreateClient("TeamsWebhook");

                var teamsCard = new
                {
                    type = "message",
                    attachments = new[]
                    {
                        new
                        {
                            contentType = "application/vnd.microsoft.card.adaptive",
                            contentUrl = (string?)null,
                            content = new
                            {
                                type = "AdaptiveCard",
                                body = new object[]
                                {
                                    new
                                    {
                                        type = "TextBlock",
                                        size = "Medium",
                                        weight = "Bolder",
                                        text = notification.Subject
                                    },
                                    new
                                    {
                                        type = "TextBlock",
                                        text = notification.Body,
                                        wrap = true
                                    }
                                },
                                schema = "http://adaptivecards.io/schemas/adaptive-card.json",
                                version = "1.4"
                            }
                        }
                    }
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(teamsCard),
                    Encoding.UTF8,
                    "application/json");

                var response = await client.PostAsync(notification.Destinations.TeamsChannel, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation(
                        "Teams notification sent for run {RunId}",
                        notification.RunId);
                }
                else
                {
                    _logger.LogWarning(
                        "Teams notification failed for run {RunId}. Status: {StatusCode}",
                        notification.RunId, response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending Teams notification for run {RunId}", notification.RunId);
            }
        }

        private async Task SendWebhookNotificationAsync(
            OpsNotificationMessage notification,
            string webhookUrl,
            CancellationToken ct)
        {
            try
            {
                var client = _httpClientFactory.CreateClient("OpsWebhook");

                var webhookPayload = new
                {
                    notification_id = notification.NotificationId,
                    run_id = notification.RunId,
                    notification_type = notification.NotificationType,
                    subject = notification.Subject,
                    body = notification.Body,
                    timestamp = DateTime.UtcNow
                };

                var content = new StringContent(
                    JsonSerializer.Serialize(webhookPayload),
                    Encoding.UTF8,
                    "application/json");

                var response = await client.PostAsync(webhookUrl, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation(
                        "Webhook notification sent for run {RunId} to {WebhookUrl}",
                        notification.RunId, webhookUrl);
                }
                else
                {
                    _logger.LogWarning(
                        "Webhook notification failed for run {RunId} to {WebhookUrl}. Status: {StatusCode}",
                        notification.RunId, webhookUrl, response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending webhook notification for run {RunId} to {WebhookUrl}",
                    notification.RunId, webhookUrl);
            }
        }

        private string BuildPreRunNotificationBody(
            string runId,
            GenesisReconcileRequest request,
            ReconcilePlan plan)
        {
            var sb = new StringBuilder();
            sb.AppendLine("<h2>Genesis Reconcile - Pre-Execution Notification</h2>");
            sb.AppendLine();
            sb.AppendLine($"<p><strong>Run ID:</strong> {runId}</p>");
            sb.AppendLine($"<p><strong>Environment:</strong> {request.Environment}</p>");
            sb.AppendLine($"<p><strong>Scope:</strong> {request.TargetScope}</p>");
            sb.AppendLine($"<p><strong>Mode:</strong> {request.Mode}</p>");
            sb.AppendLine();
            sb.AppendLine("<h3>Summary</h3>");
            sb.AppendLine("<table border='1' cellpadding='5'>");
            sb.AppendLine("<tr><th>Metric</th><th>Count</th></tr>");
            sb.AppendLine($"<tr><td>Total Transactions</td><td>{plan.TotalTransactions}</td></tr>");
            sb.AppendLine($"<tr><td>Completed (Skipped)</td><td>{plan.CompletedCount}</td></tr>");
            sb.AppendLine($"<tr><td>Incomplete ACK</td><td>{plan.IncompleteAckCount}</td></tr>");
            sb.AppendLine($"<tr><td>Incomplete Ops Notify</td><td>{plan.IncompleteOpsNotifyCount}</td></tr>");
            sb.AppendLine($"<tr><td>Stuck Pending</td><td>{plan.StuckPendingCount}</td></tr>");
            sb.AppendLine($"<tr><td>Data Required</td><td>{plan.DataRequiredCount}</td></tr>");
            sb.AppendLine($"<tr><td><strong>Total Actions</strong></td><td><strong>{plan.Actions.Count}</strong></td></tr>");
            sb.AppendLine("</table>");
            sb.AppendLine();
            sb.AppendLine("<h3>Safety Confirmations</h3>");
            sb.AppendLine("<ul>");
            sb.AppendLine("<li>NO_RECREDIT: No new credits will be created</li>");
            sb.AppendLine("<li>INCOMPLETE_ONLY: Only incomplete workflow steps will be re-emitted</li>");
            sb.AppendLine("<li>PRESERVE_REFS: All UETR/internal refs/hashes will be preserved</li>");
            sb.AppendLine("</ul>");
            sb.AppendLine();
            sb.AppendLine($"<p><em>Execution starting at {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC</em></p>");

            return sb.ToString();
        }

        private string BuildPostRunNotificationBody(
            string runId,
            GenesisReconcileRequest request,
            GenesisReconcileCompletionCertificate certificate)
        {
            var sb = new StringBuilder();
            sb.AppendLine("<h2>Genesis Reconcile - Completion Notification</h2>");
            sb.AppendLine();
            sb.AppendLine($"<p><strong>Run ID:</strong> {runId}</p>");
            sb.AppendLine($"<p><strong>Environment:</strong> {request.Environment}</p>");
            sb.AppendLine($"<p><strong>Scope:</strong> {request.TargetScope}</p>");
            sb.AppendLine($"<p><strong>Mode:</strong> {request.Mode}</p>");
            sb.AppendLine($"<p><strong>Duration:</strong> {certificate.Duration.TotalSeconds:F2} seconds</p>");
            sb.AppendLine();
            sb.AppendLine("<h3>Results</h3>");
            sb.AppendLine("<table border='1' cellpadding='5'>");
            sb.AppendLine("<tr><th>Metric</th><th>Count</th></tr>");
            sb.AppendLine($"<tr><td>Total Transactions</td><td>{certificate.Totals.TotalTransactions}</td></tr>");
            sb.AppendLine($"<tr><td>Success</td><td>{certificate.Totals.SuccessCount}</td></tr>");
            sb.AppendLine($"<tr><td>Failed</td><td>{certificate.Totals.FailureCount}</td></tr>");
            sb.AppendLine($"<tr><td>Skipped (Completed)</td><td>{certificate.Totals.CompletedSkipped}</td></tr>");
            sb.AppendLine($"<tr><td>Skipped (Data Required)</td><td>{certificate.Totals.DataRequiredSkipped}</td></tr>");
            sb.AppendLine("</table>");
            sb.AppendLine();

            if (!string.IsNullOrEmpty(certificate.HumanAckBy))
            {
                sb.AppendLine("<h3>Human Acknowledgment</h3>");
                sb.AppendLine($"<p><strong>Acknowledged By:</strong> {certificate.HumanAckBy}</p>");
                sb.AppendLine($"<p><strong>Acknowledged At:</strong> {certificate.HumanAckAt:yyyy-MM-dd HH:mm:ss} UTC</p>");
                sb.AppendLine();
            }

            sb.AppendLine("<h3>Audit Trail</h3>");
            sb.AppendLine($"<p><strong>Audit Path:</strong> {_config.AuditStoragePath}/{runId}/</p>");
            sb.AppendLine($"<p><strong>Certificate ID:</strong> {certificate.CertificateId}</p>");
            sb.AppendLine($"<p><strong>Config Hash:</strong> {certificate.ConfigHash}</p>");
            sb.AppendLine();
            sb.AppendLine($"<p><em>Completed at {certificate.CompletedAt:yyyy-MM-dd HH:mm:ss} UTC</em></p>");

            return sb.ToString();
        }
    }
}
