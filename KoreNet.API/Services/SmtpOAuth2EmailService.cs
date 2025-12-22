using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Common.Fabric.Services;
using MailKit.Net.Smtp;
using MailKit.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Identity.Client;
using MimeKit;

namespace KoreNet.API.Services
{
    public class SmtpOAuth2EmailService : IEmailService
    {
        private readonly ILogger<SmtpOAuth2EmailService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IConfidentialClientApplication? _msalClient;

        private readonly string _opsMailbox;
        private readonly string _treasuryOpsMailbox;
        private readonly string _bankOpsMailbox;
        private readonly string _tenantId;
        private readonly string _clientId;

        private const string SmtpHost = "smtp.office365.com";
        private const int SmtpPort = 587;

        public SmtpOAuth2EmailService(
            ILogger<SmtpOAuth2EmailService> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;

            _opsMailbox = _configuration["MicrosoftGraph:OpsMailbox"] ?? "ops@korenet.cloud";
            _treasuryOpsMailbox = _configuration["MicrosoftGraph:TreasuryOpsMailbox"] ?? "treasuryops@korenet.cloud";
            _bankOpsMailbox = _configuration["MicrosoftGraph:BankOpsMailbox"] ?? "bankops@korenet.cloud";

            try
            {
                _tenantId = _configuration["MicrosoftGraph:TenantId"]
                    ?? Environment.GetEnvironmentVariable("AZURE_TENANT_ID") ?? "";
                _clientId = _configuration["MicrosoftGraph:ClientId"]
                    ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID") ?? "";
                var clientSecret = _configuration["MicrosoftGraph:ClientSecret"]
                    ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_SECRET");

                if (!string.IsNullOrEmpty(_tenantId) &&
                    !string.IsNullOrEmpty(_clientId) &&
                    !string.IsNullOrEmpty(clientSecret))
                {
                    _msalClient = ConfidentialClientApplicationBuilder
                        .Create(_clientId)
                        .WithClientSecret(clientSecret)
                        .WithAuthority(new Uri($"https://login.microsoftonline.com/{_tenantId}"))
                        .Build();

                    _logger.LogInformation("SMTP OAuth2 client initialized successfully for KoreNet email service");
                    _logger.LogInformation("Configured mailboxes - Ops: {Ops}, TreasuryOps: {TreasuryOps}, BankOps: {BankOps}",
                        _opsMailbox, _treasuryOpsMailbox, _bankOpsMailbox);
                }
                else
                {
                    _logger.LogError("CRITICAL: SMTP OAuth2 credentials not configured - email sending DISABLED. Set AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET environment variables.");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize SMTP OAuth2 client");
            }
        }

        private async Task<string?> GetAccessTokenAsync(string userEmail, CancellationToken ct)
        {
            if (_msalClient == null)
            {
                _logger.LogError("SMTP_OAUTH2_EMAIL: MSAL client not initialized");
                return null;
            }

            try
            {
                var scopes = new[] { "https://outlook.office365.com/.default" };
                var result = await _msalClient.AcquireTokenForClient(scopes).ExecuteAsync(ct);
                return result.AccessToken;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SMTP_OAUTH2_EMAIL: Failed to acquire access token for {Email}", userEmail);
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
            var result = new EmailServiceResult { Success = false, Provider = "SmtpOAuth2" };

            try
            {
                _logger.LogInformation(
                    "SMTP_OAUTH2_EMAIL: Sending email from {From} to {To}, Subject: {Subject}",
                    from, string.Join(", ", to), subject);

                if (_msalClient == null)
                {
                    _logger.LogError("SMTP_OAUTH2_EMAIL: Cannot send email - MSAL client not initialized");
                    result.ErrorMessage = "SMTP OAuth2 client not initialized - credentials not configured";
                    return result;
                }

                var accessToken = await GetAccessTokenAsync(from, ct);
                if (string.IsNullOrEmpty(accessToken))
                {
                    result.ErrorMessage = "Failed to acquire OAuth2 access token";
                    return result;
                }

                var message = new MimeMessage();
                message.From.Add(new MailboxAddress(from.Split('@')[0], from));
                
                foreach (var recipient in to)
                {
                    message.To.Add(new MailboxAddress(recipient, recipient));
                }

                if (cc != null)
                {
                    foreach (var recipient in cc)
                    {
                        message.Cc.Add(new MailboxAddress(recipient, recipient));
                    }
                }

                if (bcc != null)
                {
                    foreach (var recipient in bcc)
                    {
                        message.Bcc.Add(new MailboxAddress(recipient, recipient));
                    }
                }

                message.Subject = subject;

                var bodyBuilder = new BodyBuilder();
                if (isHtml)
                {
                    bodyBuilder.HtmlBody = body;
                }
                else
                {
                    bodyBuilder.TextBody = body;
                }
                message.Body = bodyBuilder.ToMessageBody();

                using var client = new SmtpClient();
                
                await client.ConnectAsync(SmtpHost, SmtpPort, SecureSocketOptions.StartTls, ct);

                var oauth2 = new SaslMechanismOAuth2(from, accessToken);
                await client.AuthenticateAsync(oauth2, ct);

                await client.SendAsync(message, ct);
                await client.DisconnectAsync(true, ct);

                result.Success = true;
                result.MessageId = message.MessageId;
                result.SentAt = DateTime.UtcNow;

                _logger.LogInformation(
                    "SMTP_OAUTH2_EMAIL: Email sent successfully from {From} to {To}, MessageId: {MessageId}",
                    from, string.Join(", ", to), result.MessageId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SMTP_OAUTH2_EMAIL: Failed to send email from {From} to {To}",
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
            _logger.LogInformation("SMTP_OAUTH2_EMAIL: Sending ops email via {Mailbox}", _opsMailbox);
            return await SendEmailAsync(_opsMailbox, to, subject, body, isHtml, ct: ct);
        }

        public async Task<EmailServiceResult> SendTreasuryOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default)
        {
            _logger.LogInformation("SMTP_OAUTH2_EMAIL: Sending treasury ops email via {Mailbox}", _treasuryOpsMailbox);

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
            _logger.LogInformation("SMTP_OAUTH2_EMAIL: Sending bank ops email via {Mailbox}", _bankOpsMailbox);
            return await SendEmailAsync(_bankOpsMailbox, to, subject, body, isHtml, ct: ct);
        }
    }
}
