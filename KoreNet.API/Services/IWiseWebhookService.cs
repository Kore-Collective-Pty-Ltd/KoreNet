using KoreNet.API.Services.Wise;

namespace KoreNet.API.Services
{
    public interface IWiseWebhookService
    {
        /// <summary>Decides and applies the outcome of one stored receipt. Throws when the outcome could not be published.</summary>
        Task<WiseWebhookOutcome> ProcessReceiptAsync(WiseWebhookReceipt receipt, CancellationToken ct = default);
    }
}
