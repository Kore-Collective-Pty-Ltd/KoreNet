using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreCard.Module.Webhooks
{
    public interface IWebhookService
    {
        Task SendTransactionAuthorizedWebhookAsync(string transactionId, string cardId, decimal amount, string currency, string responseCode, Dictionary<string, object> merchant);
        Task SendTransactionSettledWebhookAsync(string transactionId, decimal finalAmount, string settlementDate);
        Task SendCardStatusUpdatedWebhookAsync(string cardId, string previousStatus, string newStatus, string reason);
        Task SendKycCheckCompletedWebhookAsync(string checkId, string customerId, string status);
        Task SendFraudAlertTriggeredWebhookAsync(string alertId, string cardId, string transactionId, double riskScore, string ruleTriggered);
    }
}
