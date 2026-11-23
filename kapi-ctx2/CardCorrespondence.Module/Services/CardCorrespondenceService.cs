using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace CardCorrespondence.Module.Services;

public class CardCorrespondenceService : ICardCorrespondenceService
{
    private readonly ILogger<CardCorrespondenceService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    public CardCorrespondenceService(ILogger<CardCorrespondenceService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    private static string GenerateSecureCorrespondenceId()
    {
        using var rng = RandomNumberGenerator.Create();
        var bytes = new byte[16];
        rng.GetBytes(bytes);
        return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant();
    }

    private async Task<string> GetMicrosoftGraphTokenAsync()
    {
        var tenantId = Environment.GetEnvironmentVariable("MS_GRAPH_TENANT_ID")
            ?? throw new InvalidOperationException("MS_GRAPH_TENANT_ID environment variable must be configured for Microsoft 365 email sending");
        var clientId = Environment.GetEnvironmentVariable("MS_GRAPH_CLIENT_ID")
            ?? throw new InvalidOperationException("MS_GRAPH_CLIENT_ID environment variable must be configured for Microsoft 365 email sending");
        var clientSecret = Environment.GetEnvironmentVariable("MS_GRAPH_CLIENT_SECRET")
            ?? throw new InvalidOperationException("MS_GRAPH_CLIENT_SECRET environment variable must be configured for Microsoft 365 email sending");

        var client = _httpClientFactory.CreateClient();
        var tokenContent = new FormUrlEncodedContent(new Dictionary<string, string>
        {
            ["client_id"] = clientId,
            ["scope"] = "https://graph.microsoft.com/.default",
            ["client_secret"] = clientSecret,
            ["grant_type"] = "client_credentials"
        });

        var tokenResponse = await client.PostAsync($"https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/token", tokenContent);
        tokenResponse.EnsureSuccessStatusCode();
        var tokenBody = await tokenResponse.Content.ReadAsStringAsync();
        var tokenResult = JsonSerializer.Deserialize<JsonElement>(tokenBody);
        return tokenResult.GetProperty("access_token").GetString()!;
    }

    private async Task SendEmailViaMicrosoftGraphAsync(string toEmail, string subject, string htmlContent)
    {
        var senderMailbox = Environment.GetEnvironmentVariable("MS_GRAPH_SENDER_MAILBOX") ?? "acbops@korenet.cloud";
        var accessToken = await GetMicrosoftGraphTokenAsync();

        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", accessToken);

        var payload = new
        {
            message = new
            {
                subject,
                body = new { contentType = "HTML", content = htmlContent },
                toRecipients = new[] { new { emailAddress = new { address = toEmail } } }
            },
            saveToSentItems = true
        };

        var jsonContent = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json");
        var response = await client.PostAsync($"https://graph.microsoft.com/v1.0/users/{senderMailbox}/sendMail", jsonContent);
        response.EnsureSuccessStatusCode();
        _logger.LogInformation("Email sent via Microsoft Graph ({Mailbox}) to {Email}, subject: {Subject}", senderMailbox, toEmail, subject);
    }

    private async Task SendSmsViaTwilioAsync(string toPhone, string message)
    {
        var accountSid = Environment.GetEnvironmentVariable("TWILIO_ACCOUNT_SID")
            ?? throw new InvalidOperationException("TWILIO_ACCOUNT_SID environment variable must be configured for production SMS sending");
        var authToken = Environment.GetEnvironmentVariable("TWILIO_AUTH_TOKEN")
            ?? throw new InvalidOperationException("TWILIO_AUTH_TOKEN environment variable must be configured for production SMS sending");
        var fromPhone = Environment.GetEnvironmentVariable("TWILIO_FROM_PHONE") ?? "+15005550006";

        var client = _httpClientFactory.CreateClient();
        var authBytes = Encoding.ASCII.GetBytes($"{accountSid}:{authToken}");
        client.DefaultRequestHeaders.Add("Authorization", $"Basic {Convert.ToBase64String(authBytes)}");

        var content = new FormUrlEncodedContent(new Dictionary<string, string>
        {
            ["To"] = toPhone,
            ["From"] = fromPhone,
            ["Body"] = message
        });

        var response = await client.PostAsync($"https://api.twilio.com/2010-04-01/Accounts/{accountSid}/Messages.json", content);
        response.EnsureSuccessStatusCode();
        _logger.LogInformation("SMS sent via Twilio to {Phone}", toPhone);
    }

    public async Task<CorrespondenceResult> SendCardStatementAsync(StatementRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var subject = $"Your Monthly Card Statement - {request.StatementPeriodStart:MMM yyyy}";
        var body = $"<h2>Card Statement</h2><p>Period: {request.StatementPeriodStart:yyyy-MM-dd} to {request.StatementPeriodEnd:yyyy-MM-dd}</p><p>Opening Balance: {request.OpeningBalance:C}</p><p>Closing Balance: {request.ClosingBalance:C}</p><p>Minimum Payment Due: {request.MinimumPayment:C} by {request.PaymentDueDate:yyyy-MM-dd}</p>";

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, subject, body);
        return new CorrespondenceResult(true, correspondenceId, "email", "Statement sent successfully", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendTransactionAlertAsync(TransactionAlertRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var message = $"KoreNet Alert: {request.Amount:C} {request.Currency} transaction at {request.MerchantName} on your card ending {request.CardId[^4..]}";

        if (!string.IsNullOrEmpty(request.CardholderPhone))
        {
            await SendSmsViaTwilioAsync(request.CardholderPhone, message);
            return new CorrespondenceResult(true, correspondenceId, "sms", "Transaction alert sent via SMS", DateTime.UtcNow);
        }

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, "Transaction Alert", $"<p>{message}</p>");
        return new CorrespondenceResult(true, correspondenceId, "email", "Transaction alert sent via email", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendCardActivationNoticeAsync(ActivationNoticeRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var body = $"<h2>Card Activated</h2><p>Dear {request.CardholderName},</p><p>Your {request.CardType} card ending in {request.CardLast4} has been activated on {request.ActivationDate:yyyy-MM-dd}.</p>";

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, "Card Activated Successfully", body);
        return new CorrespondenceResult(true, correspondenceId, "email", "Activation notice sent", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendPinReminderAsync(PinReminderRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var body = $"<h2>PIN Reminder</h2><p>Dear {request.CardholderName},</p><p>A PIN reminder has been requested for your card. Please contact your branch for secure PIN retrieval.</p>";

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, "Card PIN Reminder", body);
        return new CorrespondenceResult(true, correspondenceId, "email", "PIN reminder sent", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendFraudAlertAsync(FraudAlertRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var smsMessage = $"URGENT: Suspected {request.FraudType} on your card ending {request.CardId[^4..]}. {request.Amount:C} at {request.MerchantName}. {request.ActionRequired}";

        if (!string.IsNullOrEmpty(request.CardholderPhone))
            await SendSmsViaTwilioAsync(request.CardholderPhone, smsMessage);

        var emailBody = $"<h2 style='color:red'>Fraud Alert</h2><p>Suspicious activity detected on your card:</p><ul><li>Amount: {request.Amount:C}</li><li>Merchant: {request.MerchantName}</li><li>Type: {request.FraudType}</li></ul><p><strong>Action Required:</strong> {request.ActionRequired}</p>";
        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, "URGENT: Fraud Alert on Your Card", emailBody);
        return new CorrespondenceResult(true, correspondenceId, "sms+email", "Fraud alert sent via SMS and email", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendLimitChangeNotificationAsync(LimitChangeRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var body = $"<h2>Card Limit Updated</h2><p>Your {request.LimitType} limit has been changed from {request.OldLimit:C} to {request.NewLimit:C} {request.Currency}, effective {request.EffectiveDate:yyyy-MM-dd}.</p>";

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, "Card Limit Updated", body);
        return new CorrespondenceResult(true, correspondenceId, "email", "Limit change notification sent", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendCardExpiryReminderAsync(ExpiryReminderRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var body = $"<h2>Card Expiring Soon</h2><p>Dear {request.CardholderName},</p><p>Your card ending in {request.CardLast4} will expire on {request.ExpiryDate:yyyy-MM-dd} ({request.DaysUntilExpiry} days). Please contact us for a replacement.</p>";

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, "Your Card is Expiring Soon", body);
        return new CorrespondenceResult(true, correspondenceId, "email", "Expiry reminder sent", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendReplacementCardNoticeAsync(ReplacementNoticeRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var body = $"<h2>Replacement Card Dispatched</h2><p>Dear {request.CardholderName},</p><p>A replacement card (ending {request.NewCardLast4}) has been dispatched. Reason: {request.ReplacementReason}. Tracking: {request.TrackingNumber}. Estimated delivery: {request.EstimatedDelivery:yyyy-MM-dd}.</p>";

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, "Replacement Card Dispatched", body);
        return new CorrespondenceResult(true, correspondenceId, "email", "Replacement notice sent", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendDisputeUpdateAsync(DisputeUpdateRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var body = $"<h2>Dispute Update</h2><p>Dispute {request.DisputeId} for {request.DisputedAmount:C} has been updated:</p><p>Status: {request.DisputeStatus}</p><p>{request.UpdateMessage}</p>";

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, $"Dispute Update - {request.DisputeId}", body);
        return new CorrespondenceResult(true, correspondenceId, "email", "Dispute update sent", DateTime.UtcNow);
    }

    public async Task<CorrespondenceResult> SendRewardsSummaryAsync(RewardsSummaryRequest request)
    {
        var correspondenceId = GenerateSecureCorrespondenceId();
        var body = $"<h2>Rewards Summary</h2><p>Period: {request.PeriodStart:yyyy-MM-dd} to {request.PeriodEnd:yyyy-MM-dd}</p><p>Points Earned: {request.PointsEarned}</p><p>Points Redeemed: {request.PointsRedeemed}</p><p>Balance: {request.PointsBalance}</p><p>Cashback: {request.CashbackEarned:C}</p>";

        await SendEmailViaMicrosoftGraphAsync(request.CardholderEmail, "Your Rewards Summary", body);
        return new CorrespondenceResult(true, correspondenceId, "email", "Rewards summary sent", DateTime.UtcNow);
    }

    public Task<IEnumerable<CorrespondenceHistory>> GetCorrespondenceHistoryAsync(string cardId)
    {
        _logger.LogInformation("Retrieving correspondence history for card {CardId}", cardId);
        return Task.FromResult<IEnumerable<CorrespondenceHistory>>(Array.Empty<CorrespondenceHistory>());
    }

    public Task<CorrespondenceTemplate> GetTemplateAsync(string templateId)
    {
        var template = templateId switch
        {
            "STATEMENT" => new CorrespondenceTemplate("STATEMENT", "Monthly Statement", "email", "Your Monthly Card Statement", "Your monthly card statement is attached.", new[] { "CardId", "CardholderEmail" }, true),
            "TRANSACTION_ALERT" => new CorrespondenceTemplate("TRANSACTION_ALERT", "Transaction Alert", "sms", "Transaction Alert", "A transaction was made on your card.", new[] { "CardId", "Amount" }, true),
            "FRAUD_ALERT" => new CorrespondenceTemplate("FRAUD_ALERT", "Fraud Alert", "sms+email", "Fraud Alert", "Suspicious activity detected on your card.", new[] { "CardId", "FraudType" }, true),
            _ => new CorrespondenceTemplate(templateId, "Custom Template", "email", "Custom", "Template content", Array.Empty<string>(), true)
        };
        return Task.FromResult(template);
    }

    public Task<IEnumerable<CorrespondenceTemplate>> ListTemplatesAsync()
    {
        var templates = new List<CorrespondenceTemplate>
        {
            new("STATEMENT", "Monthly Statement", "email", "Your Monthly Card Statement", "Your monthly card statement is attached.", new[] { "CardId", "CardholderEmail" }, true),
            new("TRANSACTION_ALERT", "Transaction Alert", "sms", "Transaction Alert", "A transaction was made on your card.", new[] { "CardId", "Amount" }, true),
            new("ACTIVATION_NOTICE", "Card Activation", "email", "Card Activated", "Your card has been activated successfully.", new[] { "CardId", "CardholderEmail" }, true),
            new("PIN_REMINDER", "PIN Reminder", "sms", "PIN Reminder", "Your card PIN reminder.", new[] { "CardId" }, true),
            new("FRAUD_ALERT", "Fraud Alert", "sms+email", "Fraud Alert", "Suspicious activity detected on your card.", new[] { "CardId", "FraudType" }, true),
            new("LIMIT_CHANGE", "Limit Change", "email", "Limit Updated", "Your card limit has been updated.", new[] { "CardId", "OldLimit", "NewLimit" }, true),
            new("EXPIRY_REMINDER", "Expiry Reminder", "email", "Card Expiring", "Your card is expiring soon.", new[] { "CardId", "ExpiryDate" }, true),
            new("REPLACEMENT_NOTICE", "Replacement Card", "email", "Replacement Dispatched", "Your replacement card has been dispatched.", new[] { "CardId", "TrackingNumber" }, true),
            new("DISPUTE_UPDATE", "Dispute Update", "email", "Dispute Update", "Update on your dispute case.", new[] { "CardId", "DisputeId" }, true),
            new("REWARDS_SUMMARY", "Rewards Summary", "email", "Rewards Summary", "Your rewards points summary.", new[] { "CardId" }, true)
        };
        return Task.FromResult<IEnumerable<CorrespondenceTemplate>>(templates);
    }

    public Task<CorrespondenceHealth> GetHealthAsync()
    {
        var msGraphConfigured = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("MS_GRAPH_TENANT_ID"))
            && !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("MS_GRAPH_CLIENT_ID"))
            && !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("MS_GRAPH_CLIENT_SECRET"));
        var twilioConfigured = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("TWILIO_ACCOUNT_SID"));
        return Task.FromResult(new CorrespondenceHealth(msGraphConfigured || twilioConfigured, 10, 0L, 0L, 1.0m));
    }
}
