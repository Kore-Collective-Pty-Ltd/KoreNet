using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Microsoft Graph API Email Service for sending emails via M365 mailboxes.
    /// Uses OAuth2 client_credentials flow via Azure AD Service Principal.
    /// Configured mailboxes: acbops@korenet.cloud, acbliquidityops@korenet.cloud, acbops@korenet.cloud
    /// </summary>
    public class SmtpOAuth2EmailService : IEmailService
    {
        private readonly ILogger<SmtpOAuth2EmailService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;

        private readonly string _opsMailbox;
        private readonly string _treasuryOpsMailbox;
        private readonly string _bankOpsMailbox;
        private readonly string _tenantId;
        private readonly string _clientId;
        private readonly string _clientSecret;
        private readonly bool _isConfigured;

        private string? _cachedAccessToken;
        private DateTime _tokenExpiresAt = DateTime.MinValue;

        public SmtpOAuth2EmailService(
            ILogger<SmtpOAuth2EmailService> logger,
            IConfiguration configuration,
            HttpClient httpClient)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClient;

            _opsMailbox = _configuration["MicrosoftGraph:OpsMailbox"] ?? "acbops@korenet.cloud";
            _treasuryOpsMailbox = _configuration["MicrosoftGraph:TreasuryOpsMailbox"] ?? "acbliquidityops@korenet.cloud";
            _bankOpsMailbox = _configuration["MicrosoftGraph:BankOpsMailbox"] ?? "acbops@korenet.cloud";

            _tenantId = _configuration["MicrosoftGraph:TenantId"]
                ?? Environment.GetEnvironmentVariable("AZURE_TENANT_ID") ?? "";

            // Graph app-only requires an App Registration. Under AKS Workload Identity
            // AZURE_CLIENT_ID is a managed identity, which Entra rejects on the
            // client-secret flow (AADSTS7000232), so never fall back to it there.
            var underWorkloadIdentity = !string.IsNullOrEmpty(
                Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE"));
            _clientId = _configuration["MicrosoftGraph:ClientId"]
                ?? (underWorkloadIdentity ? null : Environment.GetEnvironmentVariable("AZURE_CLIENT_ID")) ?? "";
            _clientSecret = _configuration["MicrosoftGraph:ClientSecret"]
                ?? (underWorkloadIdentity ? null : Environment.GetEnvironmentVariable("AZURE_CLIENT_SECRET")) ?? "";

            _isConfigured = !string.IsNullOrEmpty(_tenantId)
                && !string.IsNullOrEmpty(_clientId)
                && !string.IsNullOrEmpty(_clientSecret);

            if (_isConfigured)
            {
                _logger.LogInformation("Graph API Email Service initialized successfully for KoreNet");
                _logger.LogInformation("Configured mailboxes - Ops: {Ops}, TreasuryOps: {TreasuryOps}, BankOps: {BankOps}",
                    _opsMailbox, _treasuryOpsMailbox, _bankOpsMailbox);
            }
            else
            {
                _logger.LogError("CRITICAL: Microsoft Graph credentials not configured - email sending DISABLED. Set MicrosoftGraph:TenantId, MicrosoftGraph:ClientId and MicrosoftGraph:ClientSecret to an App Registration.");
            }
        }

        private async Task<string?> AcquireGraphAccessTokenAsync(CancellationToken ct)
        {
            if (_cachedAccessToken != null && DateTime.UtcNow < _tokenExpiresAt)
            {
                return _cachedAccessToken;
            }

            try
            {
                var tokenUrl = $"https://login.microsoftonline.com/{_tenantId}/oauth2/v2.0/token";
                var content = new FormUrlEncodedContent(new Dictionary<string, string>
                {
                    ["client_id"] = _clientId,
                    ["client_secret"] = _clientSecret,
                    ["scope"] = "https://graph.microsoft.com/.default",
                    ["grant_type"] = "client_credentials"
                });

                var response = await _httpClient.PostAsync(tokenUrl, content, ct);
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

                _logger.LogInformation("GRAPH_EMAIL: Access token acquired");
                return token;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GRAPH_EMAIL: Failed to acquire access token");
                return null;
            }
        }

        public async Task<EmailServiceResult> SendEmailAsync(
            string from,
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            string[]? cc = null,
            string[]? bcc = null,
            CancellationToken ct = default)
        {
            var result = new EmailServiceResult { Success = false, Provider = "MicrosoftGraph" };

            try
            {
                _logger.LogInformation(
                    "GRAPH_EMAIL: Sending email from {From} to {To}, Subject: {Subject}",
                    from, string.Join(", ", to), subject);

                if (!_isConfigured)
                {
                    _logger.LogError("GRAPH_EMAIL: Cannot send email - Graph API credentials not configured");
                    result.ErrorMessage = "Microsoft Graph credentials not configured - set AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET";
                    return result;
                }

                var accessToken = await AcquireGraphAccessTokenAsync(ct);
                if (string.IsNullOrEmpty(accessToken))
                {
                    result.ErrorMessage = "Failed to acquire Graph API access token";
                    return result;
                }

                var toRecipients = new List<object>();
                foreach (var recipient in to)
                {
                    toRecipients.Add(new { emailAddress = new { address = recipient } });
                }

                var ccRecipients = new List<object>();
                if (cc != null)
                {
                    foreach (var recipient in cc)
                    {
                        ccRecipients.Add(new { emailAddress = new { address = recipient } });
                    }
                }

                var bccRecipients = new List<object>();
                if (bcc != null)
                {
                    foreach (var recipient in bcc)
                    {
                        bccRecipients.Add(new { emailAddress = new { address = recipient } });
                    }
                }

                var payload = new
                {
                    message = new
                    {
                        subject,
                        body = new
                        {
                            contentType = isHtml ? "HTML" : "Text",
                            content = body
                        },
                        toRecipients,
                        ccRecipients,
                        bccRecipients
                    },
                    saveToSentItems = true
                };

                var graphUrl = $"https://graph.microsoft.com/v1.0/users/{from}/sendMail";
                var request = new HttpRequestMessage(HttpMethod.Post, graphUrl);
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(request, ct);
                if (response.StatusCode == System.Net.HttpStatusCode.Accepted || response.IsSuccessStatusCode)
                {
                    result.Success = true;
                    result.MessageId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8]}";
                    result.SentAt = DateTime.UtcNow;

                    _logger.LogInformation(
                        "GRAPH_EMAIL: Email sent successfully from {From} to {To}, MessageId: {MessageId}",
                        from, string.Join(", ", to), result.MessageId);

                    return result;
                }

                var errorBody = await response.Content.ReadAsStringAsync();
                _logger.LogError(
                    "GRAPH_EMAIL: Failed to send email, status {Status}: {Error}",
                    response.StatusCode, errorBody);
                result.ErrorMessage = $"Graph API returned {response.StatusCode}: {errorBody}";
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GRAPH_EMAIL: Failed to send email from {From} to {To}",
                    from, string.Join(", ", to));

                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<EmailServiceResult> SendOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default)
        {
            _logger.LogInformation("GRAPH_EMAIL: Sending ops email via {Mailbox}", _opsMailbox);
            return await SendEmailAsync(_opsMailbox, to, subject, body, isHtml, ct: ct);
        }

        public async Task<EmailServiceResult> SendTreasuryOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default)
        {
            _logger.LogInformation("GRAPH_EMAIL: Sending treasury ops email via {Mailbox}", _treasuryOpsMailbox);

            var cc = new[] { _opsMailbox };
            return await SendEmailAsync(_treasuryOpsMailbox, to, subject, body, isHtml, cc, ct: ct);
        }

        public async Task<EmailServiceResult> SendBankOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default)
        {
            _logger.LogInformation("GRAPH_EMAIL: Sending bank ops email via {Mailbox}", _bankOpsMailbox);
            return await SendEmailAsync(_bankOpsMailbox, to, subject, body, isHtml, ct: ct);
        }
    }
}
