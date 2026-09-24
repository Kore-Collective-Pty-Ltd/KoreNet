using CardCorrespondence.Module.Models;

namespace CardCorrespondence.Module.Services;

public interface INotificationService
{
    Task<SendNotificationResponse> SendNotificationAsync(SendNotificationRequest request, CancellationToken cancellationToken = default);
    Task<bool> SendEmailAsync(string userId, string subject, string message, CancellationToken cancellationToken = default);
    Task<bool> SendSMSAsync(string userId, string message, CancellationToken cancellationToken = default);
    Task<bool> SendPushAsync(string userId, string title, string message, CancellationToken cancellationToken = default);
}
