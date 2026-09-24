using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.ApplicationInsights;
using Microsoft.ApplicationInsights.DataContracts;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Observability
{
    public class AppInsightsAlertSink : IAlertSink
    {
        private readonly TelemetryClient _telemetryClient;
        private readonly ILogger<AppInsightsAlertSink> _logger;

        public string SinkType => "AppInsights";

        public AppInsightsAlertSink(
            TelemetryClient telemetryClient,
            ILogger<AppInsightsAlertSink> logger)
        {
            _telemetryClient = telemetryClient ?? throw new ArgumentNullException(nameof(telemetryClient)); // Production: null guard
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
        }

        public Task SendAlertAsync(AlertEvent alert, CancellationToken cancellationToken = default)
        {
            var eventTelemetry = new EventTelemetry($"RetroOps.Alert.{alert.AlertType}")
            {
                Timestamp = alert.Timestamp
            };

            eventTelemetry.Properties["AlertId"] = alert.AlertId;
            eventTelemetry.Properties["RunId"] = alert.RunId;
            eventTelemetry.Properties["Severity"] = alert.Severity.ToString();
            eventTelemetry.Properties["Title"] = alert.Title;
            eventTelemetry.Properties["Message"] = alert.Message;

            foreach (var tag in alert.Tags)
            {
                eventTelemetry.Properties[tag.Key] = tag.Value;
            }

            var severityLevel = alert.Severity switch
            {
                AlertSeverity.Info => SeverityLevel.Information,
                AlertSeverity.Warning => SeverityLevel.Warning,
                AlertSeverity.Error => SeverityLevel.Error,
                AlertSeverity.Critical => SeverityLevel.Critical,
                _ => SeverityLevel.Information
            };

            _telemetryClient.TrackEvent(eventTelemetry);

            if (alert.Severity >= AlertSeverity.Error)
            {
                _telemetryClient.TrackTrace(
                    $"[{alert.Severity}] {alert.Title}: {alert.Message}",
                    severityLevel);
            }

            _logger.LogDebug("Alert sent to Application Insights: {AlertId}", alert.AlertId);
            return Task.CompletedTask;
        }
    }

    public class TeamsAlertSink : IAlertSink
    {
        private readonly HttpClient _httpClient;
        private readonly string _webhookUrl;
        private readonly ILogger<TeamsAlertSink> _logger;

        public string SinkType => "Teams";

        public TeamsAlertSink(
            HttpClient httpClient,
            string webhookUrl,
            ILogger<TeamsAlertSink> logger)
        {
            _httpClient = httpClient ?? throw new ArgumentNullException(nameof(httpClient)); // Production: null guard
            _webhookUrl = webhookUrl ?? throw new ArgumentNullException(nameof(webhookUrl)); // Production: null guard
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
        }

        public async Task SendAlertAsync(AlertEvent alert, CancellationToken cancellationToken = default)
        {
            var color = alert.Severity switch
            {
                AlertSeverity.Info => "0078D7",
                AlertSeverity.Warning => "FFC107",
                AlertSeverity.Error => "DC3545",
                AlertSeverity.Critical => "6F42C1",
                _ => "6C757D"
            };

            var card = new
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
                                    text = $"[{alert.Severity}] {alert.Title}",
                                    color = alert.Severity >= AlertSeverity.Error ? "Attention" : "Default"
                                },
                                new
                                {
                                    type = "TextBlock",
                                    text = alert.Message,
                                    wrap = true
                                },
                                new
                                {
                                    type = "FactSet",
                                    facts = new[]
                                    {
                                        new { title = "Run ID", value = alert.RunId },
                                        new { title = "Alert ID", value = alert.AlertId },
                                        new { title = "Timestamp", value = alert.Timestamp.ToString("O") }
                                    }
                                }
                            },
                            schema = "http://adaptivecards.io/schemas/adaptive-card.json",
                            version = "1.4"
                        }
                    }
                }
            };

            var json = JsonSerializer.Serialize(card);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            try
            {
                var response = await _httpClient.PostAsync(_webhookUrl, content, cancellationToken);
                response.EnsureSuccessStatusCode();
                _logger.LogDebug("Alert sent to Teams: {AlertId}", alert.AlertId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send alert to Teams: {AlertId}", alert.AlertId);
                throw;
            }
        }
    }

    public class ConsoleAlertSink : IAlertSink
    {
        private readonly ILogger<ConsoleAlertSink> _logger;

        public string SinkType => "Console";

        public ConsoleAlertSink(ILogger<ConsoleAlertSink> logger)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
        }

        public Task SendAlertAsync(AlertEvent alert, CancellationToken cancellationToken = default)
        {
            var logLevel = alert.Severity switch
            {
                AlertSeverity.Info => LogLevel.Information,
                AlertSeverity.Warning => LogLevel.Warning,
                AlertSeverity.Error => LogLevel.Error,
                AlertSeverity.Critical => LogLevel.Critical,
                _ => LogLevel.Information
            };

            _logger.Log(
                logLevel,
                "[ALERT:{AlertType}] {Title} - {Message} (RunId={RunId}, AlertId={AlertId})",
                alert.AlertType,
                alert.Title,
                alert.Message,
                alert.RunId,
                alert.AlertId);

            return Task.CompletedTask;
        }
    }
}
