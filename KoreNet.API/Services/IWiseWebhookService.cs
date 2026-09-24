using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface IWiseWebhookService
    {
        Task<bool> ValidateSignatureAsync(string payload, string signature);
        Task ProcessWebhookEventAsync(string eventType, JsonElement webhookData, string rawPayload);
    }
}
