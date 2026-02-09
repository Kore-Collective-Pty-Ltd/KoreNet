using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Twilio;
using Twilio.Rest.Api.V2010.Account;
using Twilio.Types;
using FirebaseAdmin;
using FirebaseAdmin.Messaging;
using SendGrid;
using SendGrid.Helpers.Mail;
using Google.Apis.Auth.OAuth2;
using System.Collections.Concurrent;

namespace CardCorrespondence.Module.Services.Production;

public class NotificationOptions
{
    public TwilioOptions Twilio { get; set; } = new();
    public FirebaseOptions Firebase { get; set; } = new();
    public SendGridOptions SendGrid { get; set; } = new();
}

public class TwilioOptions
{
    public string AccountSid { get; set; } = string.Empty;
    public string AuthToken { get; set; } = string.Empty;
    public string FromNumber { get; set; } = string.Empty;
}

public class FirebaseOptions
{
    public string ProjectId { get; set; } = string.Empty;
    public string CredentialsPath { get; set; } = string.Empty;
}

public class SendGridOptions
{
    public string ApiKey { get; set; } = string.Empty;
    public string FromEmail { get; set; } = string.Empty;
    public string FromName { get; set; } = string.Empty;
}

public class EnterpriseNotificationService
{
    private readonly ILogger<EnterpriseNotificationService> _logger;
    private readonly NotificationOptions _options;
    private readonly ISendGridClient _sendGridClient;
    private readonly FirebaseApp? _firebaseApp;
    private readonly ConcurrentDictionary<string, NotificationStatus> _notificationStatus;

    public EnterpriseNotificationService(
        ILogger<EnterpriseNotificationService> logger,
        IOptions<NotificationOptions> options)
    {
        _logger = logger;
        _options = options.Value;
        _notificationStatus = new ConcurrentDictionary<string, NotificationStatus>();

        if (!string.IsNullOrEmpty(_options.Twilio.AccountSid) && !string.IsNullOrEmpty(_options.Twilio.AuthToken))
        {
            TwilioClient.Init(_options.Twilio.AccountSid, _options.Twilio.AuthToken);
            _logger.LogInformation("Twilio SMS service initialized");
        }

        if (string.IsNullOrEmpty(_options.SendGrid.ApiKey))
        {
            throw new InvalidOperationException("SendGrid:ApiKey must be configured. No dummy keys allowed in production."); // Production: operation guard
        }
        
        if (_options.SendGrid.ApiKey.Contains("dummy", StringComparison.OrdinalIgnoreCase) ||
            _options.SendGrid.ApiKey.Contains("test", StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException("Test or dummy API keys are not allowed. Configure a valid SendGrid API key."); // Production: operation guard
        }
        
        _sendGridClient = new SendGridClient(_options.SendGrid.ApiKey);
        _logger.LogInformation("SendGrid email service initialized");

        if (!string.IsNullOrEmpty(_options.Firebase.CredentialsPath) && File.Exists(_options.Firebase.CredentialsPath))
        {
            try
            {
                _firebaseApp = FirebaseApp.Create(new AppOptions
                {
                    Credential = GoogleCredential.FromFile(_options.Firebase.CredentialsPath),
                    ProjectId = _options.Firebase.ProjectId
                });
                _logger.LogInformation("Firebase Cloud Messaging initialized for project {ProjectId}", _options.Firebase.ProjectId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize Firebase Cloud Messaging");
            }
        }
    }

    public async Task<NotificationResult> SendSmsAsync(string toPhoneNumber, string message, string? notificationId = null)
    {
        notificationId ??= $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
        
        try
        {
            _logger.LogInformation("Sending SMS to {PhoneNumber} with notification ID {NotificationId}", 
                MaskPhoneNumber(toPhoneNumber), notificationId);

            var messageResource = await MessageResource.CreateAsync(
                body: message,
                from: new PhoneNumber(_options.Twilio.FromNumber),
                to: new PhoneNumber(toPhoneNumber)
            );

            var result = new NotificationResult
            {
                NotificationId = notificationId,
                Channel = "SMS",
                Success = messageResource.Status != MessageResource.StatusEnum.Failed,
                MessageId = messageResource.Sid,
                Status = messageResource.Status.ToString(),
                SentAt = DateTime.UtcNow,
                Recipient = MaskPhoneNumber(toPhoneNumber)
            };

            _notificationStatus[notificationId] = new NotificationStatus
            {
                NotificationId = notificationId,
                Channel = "SMS",
                Status = result.Status,
                MessageId = messageResource.Sid,
                CreatedAt = DateTime.UtcNow
            };

            _logger.LogInformation("SMS sent successfully with SID {MessageSid} to {PhoneNumber}", 
                messageResource.Sid, MaskPhoneNumber(toPhoneNumber));

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to send SMS to {PhoneNumber}", MaskPhoneNumber(toPhoneNumber));
            return new NotificationResult
            {
                NotificationId = notificationId,
                Channel = "SMS",
                Success = false,
                Status = "FAILED",
                ErrorMessage = ex.Message,
                SentAt = DateTime.UtcNow,
                Recipient = MaskPhoneNumber(toPhoneNumber)
            };
        }
    }

    public async Task<NotificationResult> SendPushNotificationAsync(
        string deviceToken, 
        string title, 
        string body, 
        Dictionary<string, string>? data = null,
        string? notificationId = null)
    {
        notificationId ??= $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";

        try
        {
            if (_firebaseApp == null)
            {
                throw new InvalidOperationException("Firebase Cloud Messaging not initialized"); // Production: operation guard
            }

            _logger.LogInformation("Sending push notification with ID {NotificationId}", notificationId);

            var message = new Message
            {
                Token = deviceToken,
                Notification = new Notification
                {
                    Title = title,
                    Body = body
                },
                Data = data ?? new Dictionary<string, string>(),
                Android = new AndroidConfig
                {
                    Priority = Priority.High,
                    Notification = new AndroidNotification
                    {
                        ClickAction = "FLUTTER_NOTIFICATION_CLICK",
                        Sound = "default"
                    }
                },
                Apns = new ApnsConfig
                {
                    Aps = new Aps
                    {
                        Sound = "default",
                        Badge = 1
                    }
                }
            };

            var messaging = FirebaseMessaging.GetMessaging(_firebaseApp);
            var messageId = await messaging.SendAsync(message);

            var result = new NotificationResult
            {
                NotificationId = notificationId,
                Channel = "PUSH",
                Success = true,
                MessageId = messageId,
                Status = "SENT",
                SentAt = DateTime.UtcNow,
                Recipient = MaskDeviceToken(deviceToken)
            };

            _notificationStatus[notificationId] = new NotificationStatus
            {
                NotificationId = notificationId,
                Channel = "PUSH",
                Status = "SENT",
                MessageId = messageId,
                CreatedAt = DateTime.UtcNow
            };

            _logger.LogInformation("Push notification sent successfully with message ID {MessageId}", messageId);

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to send push notification");
            return new NotificationResult
            {
                NotificationId = notificationId,
                Channel = "PUSH",
                Success = false,
                Status = "FAILED",
                ErrorMessage = ex.Message,
                SentAt = DateTime.UtcNow,
                Recipient = MaskDeviceToken(deviceToken)
            };
        }
    }

    public async Task<NotificationResult> SendEmailAsync(
        string toEmail, 
        string subject, 
        string htmlContent, 
        string? plainTextContent = null,
        string? notificationId = null)
    {
        notificationId ??= $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";

        try
        {
            _logger.LogInformation("Sending email to {Email} with notification ID {NotificationId}", 
                MaskEmail(toEmail), notificationId);

            var from = new EmailAddress(_options.SendGrid.FromEmail, _options.SendGrid.FromName);
            var to = new EmailAddress(toEmail);
            var msg = MailHelper.CreateSingleEmail(from, to, subject, plainTextContent ?? htmlContent, htmlContent);

            var response = await _sendGridClient.SendEmailAsync(msg);

            var result = new NotificationResult
            {
                NotificationId = notificationId,
                Channel = "EMAIL",
                Success = response.IsSuccessStatusCode,
                MessageId = response.Headers.GetValues("X-Message-Id").FirstOrDefault() ?? string.Empty,
                Status = response.StatusCode.ToString(),
                SentAt = DateTime.UtcNow,
                Recipient = MaskEmail(toEmail)
            };

            _notificationStatus[notificationId] = new NotificationStatus
            {
                NotificationId = notificationId,
                Channel = "EMAIL",
                Status = result.Status,
                MessageId = result.MessageId,
                CreatedAt = DateTime.UtcNow
            };

            _logger.LogInformation("Email sent successfully to {Email} with status {Status}", 
                MaskEmail(toEmail), response.StatusCode);

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to send email to {Email}", MaskEmail(toEmail));
            return new NotificationResult
            {
                NotificationId = notificationId,
                Channel = "EMAIL",
                Success = false,
                Status = "FAILED",
                ErrorMessage = ex.Message,
                SentAt = DateTime.UtcNow,
                Recipient = MaskEmail(toEmail)
            };
        }
    }

    public async Task<MultiChannelNotificationResult> SendMultiChannelAsync(
        string? phoneNumber,
        string? deviceToken,
        string? email,
        string title,
        string message,
        string? htmlContent = null)
    {
        // PRODUCTION: Generate cryptographically secure notification ID
        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var notificationId = $"mcn-{Convert.ToHexString(idBytes).ToLowerInvariant()}";
        
        var results = new List<NotificationResult>();

        _logger.LogInformation("Sending multi-channel notification {NotificationId}", notificationId);

        if (!string.IsNullOrEmpty(phoneNumber))
        {
            var smsResult = await SendSmsAsync(phoneNumber, message, notificationId);
            results.Add(smsResult);
        }

        if (!string.IsNullOrEmpty(deviceToken))
        {
            var pushResult = await SendPushNotificationAsync(deviceToken, title, message, null, notificationId);
            results.Add(pushResult);
        }

        if (!string.IsNullOrEmpty(email))
        {
            var emailResult = await SendEmailAsync(email, title, htmlContent ?? message, message, notificationId);
            results.Add(emailResult);
        }

        return new MultiChannelNotificationResult
        {
            NotificationId = notificationId,
            Results = results,
            OverallSuccess = results.Any() && results.All(r => r.Success),
            SentAt = DateTime.UtcNow
        };
    }

    public NotificationStatus? GetNotificationStatus(string notificationId)
    {
        _notificationStatus.TryGetValue(notificationId, out var status);
        return status;
    }

    private string MaskPhoneNumber(string phoneNumber)
    {
        if (phoneNumber.Length <= 4) return "****";
        return $"****{phoneNumber.Substring(phoneNumber.Length - 4)}";
    }

    private string MaskEmail(string email)
    {
        var parts = email.Split('@');
        if (parts.Length != 2) return "****@****";
        var localPart = parts[0];
        if (localPart.Length <= 2) return $"**@{parts[1]}";
        return $"{localPart.Substring(0, 2)}****@{parts[1]}";
    }

    private string MaskDeviceToken(string token)
    {
        if (token.Length <= 8) return "****";
        return $"{token.Substring(0, 4)}****{token.Substring(token.Length - 4)}";
    }
}

public class NotificationResult
{
    public string NotificationId { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string MessageId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
    public DateTime SentAt { get; set; }
    public string Recipient { get; set; } = string.Empty;
}

public class MultiChannelNotificationResult
{
    public string NotificationId { get; set; } = string.Empty;
    public List<NotificationResult> Results { get; set; } = new();
    public bool OverallSuccess { get; set; }
    public DateTime SentAt { get; set; }
}

public class NotificationStatus
{
    public string NotificationId { get; set; } = string.Empty;
    public string Channel { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string MessageId { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public DateTime? DeliveredAt { get; set; }
}
