using CardCorrespondence.Module.Models;
using Microsoft.Extensions.Logging;

namespace CardCorrespondence.Module.Services;

public class NotificationService : INotificationService
{
    private readonly ILogger<NotificationService> _logger;

    public NotificationService(ILogger<NotificationService> logger)
    {
        _logger = logger;
    }

    public async Task<SendNotificationResponse> SendNotificationAsync(SendNotificationRequest request, CancellationToken cancellationToken = default)
    {
        var response = new SendNotificationResponse
        {
            NotificationId = Guid.NewGuid().ToString(),
            Success = true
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
            // TODO: Integrate with SendGrid or similar email service
            await Task.Delay(100, cancellationToken); // Simulate API call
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
            // TODO: Integrate with Twilio or similar SMS service
            await Task.Delay(100, cancellationToken); // Simulate API call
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
            // TODO: Integrate with Firebase or similar push service
            await Task.Delay(100, cancellationToken); // Simulate API call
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
