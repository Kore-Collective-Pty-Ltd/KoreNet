using CardCorrespondence.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace CardCorrespondence.Module.Services;

public class NotificationService : INotificationService
{
    private readonly ILogger<NotificationService> _logger;
    private readonly HttpClient _httpClient;
    private readonly string _msGraphTenantId;
    private readonly string _msGraphClientId;
    private readonly string _msGraphClientSecret;
    private readonly string _twilioAccountSid;
    private readonly string _twilioAuthToken;
    private readonly string _twilioFromNumber;
    private readonly string _firebaseServerKey;
    private readonly SemaphoreSlim _tokenLock = new(1, 1);
    private string? _msGraphAccessToken;
    private DateTime _msGraphTokenExpiry = DateTime.MinValue;

    public NotificationService(ILogger<NotificationService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("Notifications");
        
        _msGraphTenantId = Environment.GetEnvironmentVariable("MS_GRAPH_TENANT_ID")
            ?? throw new InvalidOperationException("MS_GRAPH_TENANT_ID environment variable is required for production email notifications");
        _msGraphClientId = Environment.GetEnvironmentVariable("MS_GRAPH_CLIENT_ID")
            ?? throw new InvalidOperationException("MS_GRAPH_CLIENT_ID environment variable is required for production email notifications");
        _msGraphClientSecret = Environment.GetEnvironmentVariable("MS_GRAPH_CLIENT_SECRET")
            ?? throw new InvalidOperationException("MS_GRAPH_CLIENT_SECRET environment variable is required for production email notifications");
        _twilioAccountSid = Environment.GetEnvironmentVariable("TWILIO_ACCOUNT_SID")
            ?? throw new InvalidOperationException("TWILIO_ACCOUNT_SID environment variable is required for production SMS notifications");
        _twilioAuthToken = Environment.GetEnvironmentVariable("TWILIO_AUTH_TOKEN")
            ?? throw new InvalidOperationException("TWILIO_AUTH_TOKEN environment variable is required for production SMS notifications");
        _twilioFromNumber = Environment.GetEnvironmentVariable("TWILIO_FROM_NUMBER")
            ?? throw new InvalidOperationException("TWILIO_FROM_NUMBER environment variable is required for production SMS notifications");
        _firebaseServerKey = Environment.GetEnvironmentVariable("FIREBASE_SERVER_KEY")
            ?? throw new InvalidOperationException("FIREBASE_SERVER_KEY environment variable is required for production push notifications");
    }

    private async Task<string> GetMsGraphAccessTokenAsync(CancellationToken cancellationToken)
    {
        if (_msGraphAccessToken != null && DateTime.UtcNow < _msGraphTokenExpiry)
            return _msGraphAccessToken;

        await _tokenLock.WaitAsync(cancellationToken);
        try
        {
            if (_msGraphAccessToken != null && DateTime.UtcNow < _msGraphTokenExpiry)
                return _msGraphAccessToken;

            var tokenRequest = new HttpRequestMessage(HttpMethod.Post, $"https://login.microsoftonline.com/{_msGraphTenantId}/oauth2/v2.0/token");
            tokenRequest.Content = new FormUrlEncodedContent(new[]
            {
                new KeyValuePair<string, string>("client_id", _msGraphClientId),
                new KeyValuePair<string, string>("client_secret", _msGraphClientSecret),
                new KeyValuePair<string, string>("scope", "https://graph.microsoft.com/.default"),
                new KeyValuePair<string, string>("grant_type", "client_credentials")
            });

            var tokenResponse = await _httpClient.SendAsync(tokenRequest, cancellationToken);
            tokenResponse.EnsureSuccessStatusCode();
            var tokenJson = await tokenResponse.Content.ReadAsStringAsync(cancellationToken);
            using var doc = JsonDocument.Parse(tokenJson);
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

    public async Task<SendNotificationResponse> SendNotificationAsync(SendNotificationRequest request, CancellationToken cancellationToken = default)
    {
        // PRODUCTION: Generate cryptographically secure notification ID
        var idBytes = new byte[16];
        System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
        var notificationId = $"notif-{Convert.ToHexString(idBytes).ToLowerInvariant()}";
        
        var response = new SendNotificationResponse
        {
            NotificationId = notificationId,
            Success = true,
            ChannelResults = new Dictionary<NotificationChannel, bool>()
        };

        foreach (var channel in request.Channels)
        {
            bool result = channel switch
            {
                NotificationChannel.Email => await SendEmailAsync(request.UserId, $"Card {request.Type}", GetNotificationMessage(request.Type, request.Data), cancellationToken),
                NotificationChannel.SMS => await SendSMSAsync(request.UserId, GetNotificationMessage(request.Type, request.Data), cancellationToken),
                NotificationChannel.Push => await SendPushAsync(request.UserId, $"Card {request.Type}", GetNotificationMessage(request.Type, request.Data), cancellationToken),
                _ => false
            };

            response.ChannelResults[channel] = result;
            if (!result) response.Success = false;
        }

        response.Message = response.Success ? "All notifications sent successfully" : "Some notifications failed";
        return response;
    }

    public async Task<bool> SendEmailAsync(string userId, string subject, string message, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Sending email via Microsoft Graph API to user {UserId}: {Subject}", userId, subject);
            
            var accessToken = await GetMsGraphAccessTokenAsync(cancellationToken);
            var senderMailbox = Environment.GetEnvironmentVariable("MS_GRAPH_SENDER_MAILBOX") ?? "ops@korenet.cloud";
            var request = new HttpRequestMessage(HttpMethod.Post, $"https://graph.microsoft.com/v1.0/users/{senderMailbox}/sendMail");
            request.Headers.Add("Authorization", $"Bearer {accessToken}");
            
            var emailPayload = new
            {
                message = new
                {
                    subject = subject,
                    body = new { contentType = "HTML", content = message },
                    toRecipients = new[] { new { emailAddress = new { address = userId } } },
                    from = new { emailAddress = new { address = senderMailbox, name = "KoreNet Notifications" } }
                },
                saveToSentItems = true
            };
            
            request.Content = new StringContent(JsonSerializer.Serialize(emailPayload), System.Text.Encoding.UTF8, "application/json");
            var response = await _httpClient.SendAsync(request, cancellationToken);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync(cancellationToken);
                _logger.LogError("Microsoft Graph API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return false;
            }
            
            _logger.LogInformation("Email sent successfully via Microsoft Graph to {UserId}", userId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending email to user {UserId}", userId);
            return false;
        }
    }

    public async Task<bool> SendSMSAsync(string userId, string message, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Sending SMS to user {UserId}", userId);
            
            // PRODUCTION: Twilio API integration
            var request = new HttpRequestMessage(HttpMethod.Post, $"https://api.twilio.com/2010-04-01/Accounts/{_twilioAccountSid}/Messages.json");
            var authBytes = System.Text.Encoding.ASCII.GetBytes($"{_twilioAccountSid}:{_twilioAuthToken}");
            request.Headers.Add("Authorization", $"Basic {Convert.ToBase64String(authBytes)}");
            
            var formContent = new FormUrlEncodedContent(new[]
            {
                new KeyValuePair<string, string>("To", userId),
                new KeyValuePair<string, string>("From", _twilioFromNumber),
                new KeyValuePair<string, string>("Body", message)
            });
            request.Content = formContent;
            
            var response = await _httpClient.SendAsync(request, cancellationToken);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync(cancellationToken);
                _logger.LogError("Twilio API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return false;
            }
            
            _logger.LogInformation("SMS sent successfully to {UserId}", userId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending SMS to user {UserId}", userId);
            return false;
        }
    }

    public async Task<bool> SendPushAsync(string userId, string title, string message, CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Sending push notification to user {UserId}: {Title}", userId, title);
            
            // PRODUCTION: Firebase Cloud Messaging API integration
            var request = new HttpRequestMessage(HttpMethod.Post, "https://fcm.googleapis.com/fcm/send");
            request.Headers.Add("Authorization", $"key={_firebaseServerKey}");
            
            var pushPayload = new
            {
                to = userId, // This should be the FCM device token
                notification = new
                {
                    title = title,
                    body = message
                },
                data = new
                {
                    click_action = "FLUTTER_NOTIFICATION_CLICK",
                    source = "KoreNet"
                }
            };
            
            request.Content = new StringContent(JsonSerializer.Serialize(pushPayload), System.Text.Encoding.UTF8, "application/json");
            var response = await _httpClient.SendAsync(request, cancellationToken);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync(cancellationToken);
                _logger.LogError("Firebase FCM API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return false;
            }
            
            _logger.LogInformation("Push notification sent successfully to {UserId}", userId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending push notification to user {UserId}", userId);
            return false;
        }
    }

    private string GetNotificationMessage(NotificationType type, Dictionary<string, string> data)
    {
        return type switch
        {
            NotificationType.TransactionAlert => $"Transaction of {data.GetValueOrDefault("amount", "N/A")} {data.GetValueOrDefault("currency", "USD")} processed",
            NotificationType.CardActivation => "Your card has been activated",
            NotificationType.CardBlocked => "Your card has been blocked for security reasons",
            NotificationType.CardExpiring => "Your card is expiring soon",
            NotificationType.LimitExceeded => "Spending limit exceeded",
            NotificationType.FraudAlert => "Suspicious activity detected on your card",
            NotificationType.PaymentDeclined => "Payment was declined",
            _ => "Card notification"
        };
    }
}
