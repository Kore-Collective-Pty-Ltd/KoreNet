using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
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

        public AdvancedNotificationService(
            ILogger<AdvancedNotificationService> logger,
            HttpClient httpClient,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _httpClient = httpClient;
            _auditTrail = auditTrail;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task SendSmsNotificationAsync(string phoneNumber, string message, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending SMS to {PhoneNumber}", MaskPhoneNumber(phoneNumber));

            await Task.CompletedTask; // Production: async operation completed
            // PRODUCTION: SMS notification requires real SMS gateway integration (Twilio, etc.)
            _logger.LogError("PRODUCTION: SendSmsNotificationAsync requires real SMS gateway integration for phone {PhoneNumber}", MaskPhoneNumber(phoneNumber));
            throw new InvalidOperationException(
                "SMS notification requires real SMS gateway integration (Twilio, etc.). " +
                "No simulated SMS sends allowed in production.");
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

            // PRODUCTION: Teams notification requires real Microsoft Teams webhook integration
            _logger.LogError("PRODUCTION: SendTeamsNotificationAsync requires real Microsoft Teams webhook integration for {Channel}", channelOrWebhookUrl);
            throw new InvalidOperationException(
                $"Teams notification to '{channelOrWebhookUrl}' requires real Microsoft Teams webhook integration. " +
                "No simulated Teams sends allowed in production.");
        }

        public async Task SendMultiChannelNotificationAsync(MultiChannelNotification notification, CancellationToken ct = default)
        {
            var tasks = new List<Task>();

            if (!string.IsNullOrEmpty(notification.Email))
            {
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
        public string? TeamsWebhook { get; set; }
    }
}
