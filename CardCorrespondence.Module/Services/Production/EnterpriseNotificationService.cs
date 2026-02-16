using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Twilio;
using Twilio.Rest.Api.V2010.Account;
using Twilio.Types;
using FirebaseAdmin;
using FirebaseAdmin.Messaging;
using Google.Apis.Auth.OAuth2;
using System.Collections.Concurrent;

namespace CardCorrespondence.Module.Services.Production;

public class NotificationOptions
{
    public TwilioOptions Twilio { get; set; } = new();
    public FirebaseOptions Firebase { get; set; } = new();
    public MsGraphOptions MsGraph { get; set; } = new();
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

public class MsGraphOptions
{
    public string TenantId { get; set; } = string.Empty;
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    public string SenderMailbox { get; set; } = "ops@korenet.cloud";
}

public class EnterpriseNotificationService
{
    private readonly ILogger<EnterpriseNotificationService> _logger;
    private readonly NotificationOptions _options;
    private readonly IHttpClientFactory? _httpClientFactory;
    private readonly HttpClient _fallbackHttpClient = new();
    private readonly SemaphoreSlim _tokenLock = new(1, 1);
    private string? _msGraphAccessToken;
    private DateTime _msGraphTokenExpiry = DateTime.MinValue;
    private readonly FirebaseApp? _firebaseApp;
    private readonly ConcurrentDictionary<string, NotificationStatus> _notificationStatus;

    public EnterpriseNotificationService(
        ILogger<EnterpriseNotificationService> logger,
        IOptions<NotificationOptions> options,
        IHttpClientFactory? httpClientFactory = null)
    {
        _logger = logger;
        _options = options.Value;
        _notificationStatus = new ConcurrentDictionary<string, NotificationStatus>();

        if (!string.IsNullOrEmpty(_options.Twilio.AccountSid) && !string.IsNullOrEmpty(_options.Twilio.AuthToken))
        {
            TwilioClient.Init(_options.Twilio.AccountSid, _options.Twilio.AuthToken);
            _logger.LogInformation("Twilio SMS service initialized");
        }

        if (string.IsNullOrEmpty(_options.MsGraph.TenantId) || string.IsNullOrEmpty(_options.MsGraph.ClientId) || string.IsNullOrEmpty(_options.MsGraph.ClientSecret))
        {
            throw new InvalidOperationException("MsGraph:TenantId, MsGraph:ClientId, and MsGraph:ClientSecret must all be configured for Microsoft Graph email integration.");
        }

        _httpClientFactory = httpClientFactory;
        _logger.LogInformation("Microsoft Graph email service initialized for mailbox {Mailbox}", _options.MsGraph.SenderMailbox);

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
        string? notificationId = null,
        CancellationToken cancellationToken = default)
    {
        notificationId ??= $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";

        try
        {
            _logger.LogInformation("Sending email via Microsoft Graph to {Email} with notification ID {NotificationId}", 
                MaskEmail(toEmail), notificationId);

            var accessToken = await GetMsGraphAccessTokenAsync(cancellationToken);
            var senderMailbox = _options.MsGraph.SenderMailbox;
            var graphRequest = new HttpRequestMessage(HttpMethod.Post, $"https://graph.microsoft.com/v1.0/users/{senderMailbox}/sendMail");
            graphRequest.Headers.Add("Authorization", $"Bearer {accessToken}");

            var emailPayload = new
            {
                message = new
                {
                    subject = subject,
                    body = new { contentType = string.IsNullOrEmpty(htmlContent) ? "Text" : "HTML", content = string.IsNullOrEmpty(htmlContent) ? (plainTextContent ?? string.Empty) : htmlContent },
                    toRecipients = new[] { new { emailAddress = new { address = toEmail } } },
                    from = new { emailAddress = new { address = senderMailbox, name = "KoreNet Operations" } }
                },
                saveToSentItems = true
            };
            graphRequest.Content = new StringContent(System.Text.Json.JsonSerializer.Serialize(emailPayload), System.Text.Encoding.UTF8, "application/json");
            var client = _httpClientFactory?.CreateClient("MsGraph") ?? _fallbackHttpClient;
            var response = await client.SendAsync(graphRequest, cancellationToken);

            var result = new NotificationResult
            {
                NotificationId = notificationId,
                Channel = "EMAIL",
                Success = response.IsSuccessStatusCode,
                MessageId = notificationId,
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

            _logger.LogInformation("Email sent successfully via Microsoft Graph to {Email} with status {Status}", 
                MaskEmail(toEmail), response.StatusCode);

            return result;
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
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
        string? htmlContent = null,
        CancellationToken cancellationToken = default)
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
            try
            {
                var emailResult = await SendEmailAsync(email, title, htmlContent ?? message, message, notificationId, cancellationToken);
                results.Add(emailResult);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                results.Add(new NotificationResult
                {
                    NotificationId = notificationId,
                    Channel = "EMAIL",
                    Success = false,
                    Status = "CANCELLED",
                    ErrorMessage = "Operation was cancelled",
                    SentAt = DateTime.UtcNow,
                    Recipient = MaskEmail(email)
                });
            }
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

    private async Task<string> GetMsGraphAccessTokenAsync(CancellationToken cancellationToken = default)
    {
        if (_msGraphAccessToken != null && DateTime.UtcNow < _msGraphTokenExpiry)
            return _msGraphAccessToken;

        await _tokenLock.WaitAsync(cancellationToken);
        try
        {
            if (_msGraphAccessToken != null && DateTime.UtcNow < _msGraphTokenExpiry)
                return _msGraphAccessToken;

            var tokenRequest = new HttpRequestMessage(HttpMethod.Post, $"https://login.microsoftonline.com/{_options.MsGraph.TenantId}/oauth2/v2.0/token");
            tokenRequest.Content = new FormUrlEncodedContent(new[]
            {
                new KeyValuePair<string, string>("client_id", _options.MsGraph.ClientId),
                new KeyValuePair<string, string>("client_secret", _options.MsGraph.ClientSecret),
                new KeyValuePair<string, string>("scope", "https://graph.microsoft.com/.default"),
                new KeyValuePair<string, string>("grant_type", "client_credentials")
            });

            var client = _httpClientFactory?.CreateClient("MsGraph") ?? _fallbackHttpClient;
            var tokenResponse = await client.SendAsync(tokenRequest, cancellationToken);
            tokenResponse.EnsureSuccessStatusCode();
            var tokenJson = await tokenResponse.Content.ReadAsStringAsync(cancellationToken);
            using var doc = System.Text.Json.JsonDocument.Parse(tokenJson);
            _msGraphAccessToken = doc.RootElement.GetProperty("access_token").GetString()!;
            var expiresIn = doc.RootElement.GetProperty("expires_in").GetInt32();
            _msGraphTokenExpiry = DateTime.UtcNow.AddSeconds(expiresIn - 60);
            return _msGraphAccessToken;
        }
        finally
        {
            _tokenLock.Release();
        }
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
