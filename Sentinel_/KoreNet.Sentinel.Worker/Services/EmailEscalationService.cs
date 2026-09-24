using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Options;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Email escalation channel implementation.
/// Uses Microsoft Graph API for sending escalation emails via M365 mailboxes.
/// </summary>
public class EmailEscalationService : IEmailEscalationService
{
    private readonly EmailEscalationOptions _options;
    private readonly ILogger<EmailEscalationService> _logger;
    private readonly HttpClient _httpClient;

    private string? _cachedAccessToken;
    private DateTime _tokenExpiresAt = DateTime.MinValue;

    public string ChannelName => "Email";
    public bool IsConfigured => !string.IsNullOrEmpty(_options.TenantId)
        && !string.IsNullOrEmpty(_options.ClientId)
        && !string.IsNullOrEmpty(_options.ClientSecret);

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

            var success = await SendViaGraphApiAsync(recipients, subject, body);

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

    private async Task<string?> AcquireGraphAccessTokenAsync()
    {
        if (_cachedAccessToken != null && DateTime.UtcNow < _tokenExpiresAt)
        {
            return _cachedAccessToken;
        }

        try
        {
            var tokenUrl = $"https://login.microsoftonline.com/{_options.TenantId}/oauth2/v2.0/token";
            var content = new FormUrlEncodedContent(new Dictionary<string, string>
            {
                ["client_id"] = _options.ClientId!,
                ["client_secret"] = _options.ClientSecret!,
                ["scope"] = "https://graph.microsoft.com/.default",
                ["grant_type"] = "client_credentials"
            });

            var response = await _httpClient.PostAsync(tokenUrl, content);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Graph API token request failed with status {Status}", response.StatusCode);
                return null;
            }

            var json = await response.Content.ReadAsStringAsync();
            using var doc = JsonDocument.Parse(json);
            var token = doc.RootElement.GetProperty("access_token").GetString();
            var expiresIn = doc.RootElement.GetProperty("expires_in").GetInt32();

            _cachedAccessToken = token;
            _tokenExpiresAt = DateTime.UtcNow.AddSeconds(expiresIn - 60);

            _logger.LogInformation("Graph API access token acquired for email escalation");
            return token;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to acquire Graph API access token");
            return null;
        }
    }

    private async Task<bool> SendViaGraphApiAsync(List<string> recipients, string subject, string htmlBody)
    {
        try
        {
            var accessToken = await AcquireGraphAccessTokenAsync();
            if (string.IsNullOrEmpty(accessToken))
            {
                _logger.LogError("Cannot send email escalation - no Graph API access token");
                return false;
            }

            var fromEmail = _options.FromEmail ?? "acbops@korenet.cloud";
            var toRecipients = recipients.Select(r => new
            {
                emailAddress = new { address = r }
            }).ToArray();

            var payload = new
            {
                message = new
                {
                    subject,
                    body = new
                    {
                        contentType = "HTML",
                        content = htmlBody
                    },
                    toRecipients
                },
                saveToSentItems = true
            };

            var graphUrl = $"https://graph.microsoft.com/v1.0/users/{fromEmail}/sendMail";
            var request = new HttpRequestMessage(HttpMethod.Post, graphUrl);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
            request.Content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.SendAsync(request);
            if (response.StatusCode == System.Net.HttpStatusCode.Accepted || response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Email escalation sent via Microsoft Graph API to {Recipients}",
                    string.Join(", ", recipients));
                return true;
            }

            var errorBody = await response.Content.ReadAsStringAsync();
            _logger.LogError("Graph API email failed with status {Status}: {Error}",
                response.StatusCode, errorBody);
            return false;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Graph API email escalation failed");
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
/// Configuration options for email escalation via Microsoft Graph API.
/// </summary>
public class EmailEscalationOptions
{
    public string? TenantId { get; set; }
    public string? ClientId { get; set; }
    public string? ClientSecret { get; set; }
    public string? FromEmail { get; set; }
    public string? FromName { get; set; }
    public string[]? OpsDistroEmail { get; set; }
    public string[]? BankLiaisonDistroEmail { get; set; }
    public string[]? ManagementDistroEmail { get; set; }
}
