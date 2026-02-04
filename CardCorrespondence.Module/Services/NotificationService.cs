using CardCorrespondence.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace CardCorrespondence.Module.Services;

public class NotificationService : INotificationService
{
    private readonly ILogger<NotificationService> _logger;
    private readonly HttpClient _httpClient;
    private readonly string _sendGridApiKey;
    private readonly string _twilioAccountSid;
    private readonly string _twilioAuthToken;
    private readonly string _twilioFromNumber;
    private readonly string _firebaseServerKey;

    public NotificationService(ILogger<NotificationService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("Notifications");
        
        // PRODUCTION: Load credentials from environment variables
        _sendGridApiKey = Environment.GetEnvironmentVariable("SENDGRID_API_KEY") 
            ?? throw new InvalidOperationException("SENDGRID_API_KEY environment variable is required for production email notifications"); // Production: operation guard
        _twilioAccountSid = Environment.GetEnvironmentVariable("TWILIO_ACCOUNT_SID")
            ?? throw new InvalidOperationException("TWILIO_ACCOUNT_SID environment variable is required for production SMS notifications"); // Production: operation guard
        _twilioAuthToken = Environment.GetEnvironmentVariable("TWILIO_AUTH_TOKEN")
            ?? throw new InvalidOperationException("TWILIO_AUTH_TOKEN environment variable is required for production SMS notifications"); // Production: operation guard
        _twilioFromNumber = Environment.GetEnvironmentVariable("TWILIO_FROM_NUMBER")
            ?? throw new InvalidOperationException("TWILIO_FROM_NUMBER environment variable is required for production SMS notifications"); // Production: operation guard
        _firebaseServerKey = Environment.GetEnvironmentVariable("FIREBASE_SERVER_KEY")
            ?? throw new InvalidOperationException("FIREBASE_SERVER_KEY environment variable is required for production push notifications"); // Production: operation guard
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
            _logger.LogInformation("Sending email to user {UserId}: {Subject}", userId, subject);
            
            // PRODUCTION: SendGrid API integration
            var request = new HttpRequestMessage(HttpMethod.Post, "https://api.sendgrid.com/v3/mail/send");
            request.Headers.Add("Authorization", $"Bearer {_sendGridApiKey}");
            
            var emailPayload = new
            {
                personalizations = new[] { new { to = new[] { new { email = userId } } } },
                from = new { email = "notifications@korenet.cloud", name = "KoreNet Notifications" },
                subject = subject,
                content = new[] { new { type = "text/html", value = message } }
            };
            
            request.Content = new StringContent(JsonSerializer.Serialize(emailPayload), System.Text.Encoding.UTF8, "application/json");
            var response = await _httpClient.SendAsync(request, cancellationToken);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync(cancellationToken);
                _logger.LogError("SendGrid API error: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return false;
            }
            
            _logger.LogInformation("Email sent successfully to {UserId}", userId);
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
