using System.Net;
using System.Net.Mail;
using System.Text;
using Microsoft.Extensions.Options;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Email escalation channel implementation.
/// Supports SMTP and SendGrid for sending escalation emails.
/// </summary>
public class EmailEscalationService : IEmailEscalationService
{
    private readonly EmailEscalationOptions _options;
    private readonly ILogger<EmailEscalationService> _logger;
    private readonly HttpClient _httpClient;

    public string ChannelName => "Email";
    public bool IsConfigured => !string.IsNullOrEmpty(_options.SmtpHost) || !string.IsNullOrEmpty(_options.SendGridApiKey);

    public EmailEscalationService(
        IOptions<EmailEscalationOptions> options,
        ILogger<EmailEscalationService> logger,
        HttpClient httpClient)
    {
        _options = options.Value;
        _logger = logger;
        _httpClient = httpClient;
    }

    public async Task<ChannelResult> SendEscalationAsync(EscalationPayload payload)
    {
        var stopwatch = System.Diagnostics.Stopwatch.StartNew();
        var result = new ChannelResult { Channel = ChannelName };

        try
        {
            if (!IsConfigured)
            {
                _logger.LogWarning("Email escalation not configured, skipping");
                result.Success = false;
                result.Error = "Email not configured";
                return result;
            }

            var recipients = GetRecipients(payload.EscalationLevel);
            var subject = BuildSubject(payload);
            var body = BuildHtmlBody(payload);

            bool success;
            if (!string.IsNullOrEmpty(_options.SendGridApiKey))
            {
                success = await SendViaSendGridAsync(recipients, subject, body);
            }
            else
            {
                success = await SendViaSmtpAsync(recipients, subject, body);
            }

            result.Success = success;
            result.ReferenceId = $"EMAIL-{payload.EscalationId}";

            _logger.LogInformation("Email escalation sent for KoreId {KoreId}, level {Level}, success: {Success}",
                payload.KoreId, payload.EscalationLevel, result.Success);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending email escalation for KoreId {KoreId}", payload.KoreId);
            result.Success = false;
            result.Error = ex.Message;
        }
        finally
        {
            stopwatch.Stop();
            result.DurationMs = (int)stopwatch.ElapsedMilliseconds;
        }

        return result;
    }

    private List<string> GetRecipients(int escalationLevel)
    {
        var recipients = new List<string>();

        if (_options.OpsDistroEmail != null)
        {
            recipients.AddRange(_options.OpsDistroEmail);
        }

        if (escalationLevel >= 2 && _options.BankLiaisonDistroEmail != null)
        {
            recipients.AddRange(_options.BankLiaisonDistroEmail);
        }

        if (escalationLevel >= 3 && _options.ManagementDistroEmail != null)
        {
            recipients.AddRange(_options.ManagementDistroEmail);
        }

        return recipients.Distinct().ToList();
    }

    private string BuildSubject(EscalationPayload payload)
    {
        var urgency = payload.EscalationLevel switch
        {
            1 => "[INFO]",
            2 => "[WARNING]",
            3 => "[URGENT]",
            4 => "[CRITICAL]",
            _ => "[INFO]"
        };

        return $"{urgency} Visibility Escalation L{payload.EscalationLevel}: {payload.Currency} {payload.Amount:N2} to {payload.BeneficiaryName ?? "Unknown"} - {payload.KoreId}";
    }

    private string BuildHtmlBody(EscalationPayload payload)
    {
        var levelColor = payload.EscalationLevel switch
        {
            1 => "#FFA500",
            2 => "#FF8C00",
            3 => "#FF4500",
            4 => "#DC143C",
            _ => "#808080"
        };

        return $@"
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .header {{ background-color: {levelColor}; color: white; padding: 20px; text-align: center; }}
        .content {{ padding: 20px; }}
        .details {{ background-color: #f9f9f9; padding: 15px; border-radius: 5px; margin: 15px 0; }}
        .detail-row {{ margin: 8px 0; }}
        .label {{ font-weight: bold; color: #555; }}
        .value {{ color: #333; }}
        .action-button {{ display: inline-block; padding: 10px 20px; background-color: #007bff; color: white; text-decoration: none; border-radius: 5px; margin: 5px; }}
        .footer {{ background-color: #f1f1f1; padding: 15px; text-align: center; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class='header'>
        <h1>Visibility Escalation - Level {payload.EscalationLevel}</h1>
        <p>Beneficiary has not confirmed visibility of funds</p>
    </div>
    <div class='content'>
        <div class='details'>
            <div class='detail-row'><span class='label'>KoreId:</span> <span class='value'>{payload.KoreId}</span></div>
            <div class='detail-row'><span class='label'>Amount:</span> <span class='value'>{payload.Currency} {payload.Amount:N2}</span></div>
            <div class='detail-row'><span class='label'>Beneficiary:</span> <span class='value'>{payload.BeneficiaryName ?? "N/A"}</span></div>
            <div class='detail-row'><span class='label'>Account:</span> <span class='value'>{payload.BeneficiaryAccount ?? "N/A"}</span></div>
            <div class='detail-row'><span class='label'>Bank:</span> <span class='value'>{payload.Bank}</span></div>
            <div class='detail-row'><span class='label'>Rail:</span> <span class='value'>{payload.Rail}</span></div>
            <div class='detail-row'><span class='label'>Value Date:</span> <span class='value'>{payload.ValueDate:yyyy-MM-dd}</span></div>
            <div class='detail-row'><span class='label'>UETR:</span> <span class='value'>{payload.Uetr ?? "N/A"}</span></div>
            <div class='detail-row'><span class='label'>EFT Confirmation:</span> <span class='value'>{payload.EftConfirmationId ?? "N/A"}</span></div>
            <div class='detail-row'><span class='label'>Credit Confirmed At:</span> <span class='value'>{payload.FirstCreditConfirmedAt:yyyy-MM-dd HH:mm:ss} UTC</span></div>
            <div class='detail-row'><span class='label'>Time Since Credit:</span> <span class='value'>{FormatTimeSpan(payload.TimeSinceCreditConfirmed)}</span></div>
        </div>
        <p>Please investigate and confirm visibility with the beneficiary.</p>
        <div style='text-align: center; margin: 20px 0;'>
            <a href='https://sentinel.korenet.cloud/visibility/{payload.KoreId}' class='action-button'>View in Sentinel</a>
            <a href='https://sentinel.korenet.cloud/visibility/{payload.KoreId}/confirm' class='action-button'>Confirm Visibility</a>
        </div>
    </div>
    <div class='footer'>
        <p>Escalation ID: {payload.EscalationId}</p>
        <p>Generated by Sentinel Visibility Watchdog at {payload.EscalationTimestamp:yyyy-MM-dd HH:mm:ss} UTC</p>
        <p>KoreNet - Sentinel Operations</p>
    </div>
</body>
</html>";
    }

    private async Task<bool> SendViaSendGridAsync(List<string> recipients, string subject, string htmlBody)
    {
        try
        {
            var payload = new
            {
                personalizations = new[]
                {
                    new
                    {
                        to = recipients.Select(r => new { email = r }).ToArray()
                    }
                },
                from = new { email = _options.FromEmail, name = _options.FromName },
                subject = subject,
                content = new[]
                {
                    new { type = "text/html", value = htmlBody }
                }
            };

            var request = new HttpRequestMessage(HttpMethod.Post, "https://api.sendgrid.com/v3/mail/send");
            request.Headers.Add("Authorization", $"Bearer {_options.SendGridApiKey}");
            request.Content = new StringContent(
                System.Text.Json.JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.SendAsync(request);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SendGrid email failed");
            return false;
        }
    }

    private async Task<bool> SendViaSmtpAsync(List<string> recipients, string subject, string htmlBody)
    {
        try
        {
            using var client = new SmtpClient(_options.SmtpHost, _options.SmtpPort)
            {
                EnableSsl = _options.SmtpUseSsl,
                Credentials = new NetworkCredential(_options.SmtpUsername, _options.SmtpPassword)
            };

            var message = new MailMessage
            {
                From = new MailAddress(_options.FromEmail ?? "sentinel@korenet.cloud", _options.FromName ?? "Sentinel Visibility Watchdog"),
                Subject = subject,
                Body = htmlBody,
                IsBodyHtml = true
            };

            foreach (var recipient in recipients)
            {
                message.To.Add(recipient);
            }

            await client.SendMailAsync(message);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SMTP email failed");
            return false;
        }
    }

    private static string FormatTimeSpan(TimeSpan ts)
    {
        if (ts.TotalDays >= 1)
            return $"{(int)ts.TotalDays}d {ts.Hours}h {ts.Minutes}m";
        if (ts.TotalHours >= 1)
            return $"{(int)ts.TotalHours}h {ts.Minutes}m";
        return $"{(int)ts.TotalMinutes}m";
    }
}

/// <summary>
/// Configuration options for email escalation.
/// </summary>
public class EmailEscalationOptions
{
    public string? SendGridApiKey { get; set; }
    public string? SmtpHost { get; set; }
    public int SmtpPort { get; set; } = 587;
    public bool SmtpUseSsl { get; set; } = true;
    public string? SmtpUsername { get; set; }
    public string? SmtpPassword { get; set; }
    public string? FromEmail { get; set; }
    public string? FromName { get; set; }
    public string[]? OpsDistroEmail { get; set; }
    public string[]? BankLiaisonDistroEmail { get; set; }
    public string[]? ManagementDistroEmail { get; set; }
}
