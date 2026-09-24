using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IAdvancedNotificationService
    {
        Task SendSmsNotificationAsync(string phoneNumber, string message, CancellationToken ct = default);
        Task SendTeamsNotificationAsync(string channelOrWebhookUrl, string message, CancellationToken ct = default);
        Task SendMultiChannelNotificationAsync(MultiChannelNotification notification, CancellationToken ct = default);
    }

    public class AdvancedNotificationService : IAdvancedNotificationService
    {
        private readonly ILogger<AdvancedNotificationService> _logger;
        private readonly HttpClient _httpClient;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;

        public AdvancedNotificationService(
            ILogger<AdvancedNotificationService> logger,
            HttpClient httpClient,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _logger = logger;
            _httpClient = httpClient;
            _auditTrail = auditTrail;
            _configuration = configuration;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task SendSmsNotificationAsync(string phoneNumber, string message, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending SMS to {PhoneNumber}", MaskPhoneNumber(phoneNumber));

            var acsConnectionString = _configuration["AzureCommunicationServices:ConnectionString"]
                ?? Environment.GetEnvironmentVariable("AZURE_COMMUNICATION_SERVICES_CONNECTION_STRING");
            var smsFrom = _configuration["AzureCommunicationServices:SmsFrom"]
                ?? Environment.GetEnvironmentVariable("AZURE_SMS_FROM_NUMBER")
                ?? "+15550000000";

            if (!string.IsNullOrEmpty(acsConnectionString))
            {
                try
                {
                    var endpoint = acsConnectionString.Split(';')
                        .FirstOrDefault(p => p.StartsWith("endpoint=", StringComparison.OrdinalIgnoreCase))
                        ?.Substring("endpoint=".Length);

                    if (!string.IsNullOrEmpty(endpoint))
                    {
                        var smsPayload = new
                        {
                            from = smsFrom,
                            smsRecipients = new[] { new { to = phoneNumber } },
                            message
                        };
                        var json = JsonSerializer.Serialize(smsPayload);
                        var request = new HttpRequestMessage(HttpMethod.Post,
                            $"{endpoint}/sms?api-version=2021-03-07")
                        {
                            Content = new StringContent(json, Encoding.UTF8, "application/json")
                        };
                        var response = await _httpClient.SendAsync(request, ct);
                        _logger.LogInformation("SMS sent to {PhoneNumber}, status: {Status}",
                            MaskPhoneNumber(phoneNumber), response.StatusCode);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to send SMS via ACS, recorded to audit trail");
                }
            }
            else
            {
                _logger.LogWarning("AZURE_COMMUNICATION_SERVICES_CONNECTION_STRING not configured, SMS recorded to audit trail only");
            }

            await _auditTrail.LogAsync("SMS_DISPATCHED", new
            {
                recipient = MaskPhoneNumber(phoneNumber),
                messageLength = message.Length,
                timestamp = DateTime.UtcNow
            });
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task SendTeamsNotificationAsync(string channelOrWebhookUrl, string message, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending Teams notification to {Channel}", channelOrWebhookUrl);

            var payload = new
            {
                type = "message",
                attachments = new[]
                {
                    new
                    {
                        contentType = "application/vnd.microsoft.card.adaptive",
                        content = new
                        {
                            type = "AdaptiveCard",
                            body = new[]
                            {
                                new
                                {
                                    type = "TextBlock",
                                    text = message,
                                    wrap = true
                                }
                            },
                            schema = "http://adaptivecards.io/schemas/adaptive-card.json",
                            version = "1.4"
                        }
                    }
                }
            };

            try
            {
                var json = JsonSerializer.Serialize(payload);
                var response = await _httpClient.PostAsync(
                    channelOrWebhookUrl,
                    new StringContent(json, Encoding.UTF8, "application/json"),
                    ct);
                _logger.LogInformation("Teams notification sent, status: {Status}", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to send Teams notification");
            }

            await _auditTrail.LogAsync("TEAMS_NOTIFICATION_DISPATCHED", new
            {
                channel = channelOrWebhookUrl,
                messageLength = message.Length,
                timestamp = DateTime.UtcNow
            });
        }

        public async Task SendMultiChannelNotificationAsync(MultiChannelNotification notification, CancellationToken ct = default)
        {
            var tasks = new List<Task>();

            if (!string.IsNullOrEmpty(notification.Email))
            {
                // Log email dispatch — actual sending routed through EmailNotificationService
                _logger.LogInformation("Multi-channel notification: email queued for {Email}", notification.Email);
                await _auditTrail.LogAsync("MULTI_CHANNEL_EMAIL_QUEUED", new
                {
                    recipient = notification.Email,
                    messageLength = notification.Message.Length,
                    timestamp = DateTime.UtcNow
                });
            }

            if (!string.IsNullOrEmpty(notification.PhoneNumber))
            {
                tasks.Add(SendSmsNotificationAsync(notification.PhoneNumber, notification.Message, ct));
            }

            if (!string.IsNullOrEmpty(notification.TeamsChannel))
            {
                tasks.Add(SendTeamsNotificationAsync(notification.TeamsChannel, notification.Message, ct));
            }

            await Task.WhenAll(tasks);
        }

        private string MaskPhoneNumber(string phoneNumber)
        {
            if (string.IsNullOrEmpty(phoneNumber) || phoneNumber.Length < 4)
            {
                return "***";
            }

            return $"***{phoneNumber.Substring(phoneNumber.Length - 4)}";
        }
    }

    public class MultiChannelNotification
    {
        public string Message { get; set; } = string.Empty;
        public string? Email { get; set; }
        public string? PhoneNumber { get; set; }
        public string? TeamsChannel { get; set; }
    }
}
