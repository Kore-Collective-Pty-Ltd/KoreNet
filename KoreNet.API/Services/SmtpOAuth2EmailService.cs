using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using MailKit.Net.Smtp;
using MailKit.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using MimeKit;

namespace KoreNet.API.Services
{
    /// <summary>
    /// SMTP Email Service using basic authentication for Microsoft 365 mailboxes.
    /// Uses username/password authentication since Microsoft 365 SMTP doesn't support
    /// app-only OAuth2 (client credentials flow) - only Graph API does.
    /// </summary>
    public class SmtpOAuth2EmailService : IEmailService
    {
        private readonly ILogger<SmtpOAuth2EmailService> _logger;
        private readonly IConfiguration _configuration;

        private readonly string _opsMailbox;
        private readonly string _treasuryOpsMailbox;
        private readonly string _bankOpsMailbox;
        private readonly string _smtpPassword;
        private readonly bool _isConfigured;

        private const string SmtpHost = "smtp.office365.com";
        private const int SmtpPort = 587;

        public SmtpOAuth2EmailService(
            ILogger<SmtpOAuth2EmailService> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;

            _opsMailbox = _configuration["MicrosoftGraph:OpsMailbox"] ?? "ops@korenet.cloud";
            _treasuryOpsMailbox = _configuration["MicrosoftGraph:TreasuryOpsMailbox"] ?? "acbliquidityops@korenet.cloud";
            _bankOpsMailbox = _configuration["MicrosoftGraph:BankOpsMailbox"] ?? "acbops@korenet.cloud";

            _smtpPassword = _configuration["Smtp:Password"]
                ?? Environment.GetEnvironmentVariable("SMTP_PASSWORD") ?? "";

            _isConfigured = !string.IsNullOrEmpty(_smtpPassword);

            if (_isConfigured)
            {
                _logger.LogInformation("SMTP Email Service initialized successfully for KoreNet");
                _logger.LogInformation("Configured mailboxes - Ops: {Ops}, TreasuryOps: {TreasuryOps}, BankOps: {BankOps}",
                    _opsMailbox, _treasuryOpsMailbox, _bankOpsMailbox);
            }
            else
            {
                _logger.LogError("CRITICAL: SMTP password not configured - email sending DISABLED. Set SMTP_PASSWORD environment variable.");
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
            var result = new EmailServiceResult { Success = false, Provider = "SmtpBasicAuth" };

            try
            {
                _logger.LogInformation(
                    "SMTP_EMAIL: Sending email from {From} to {To}, Subject: {Subject}",
                    from, string.Join(", ", to), subject);

                if (!_isConfigured)
                {
                    _logger.LogError("SMTP_EMAIL: Cannot send email - SMTP password not configured");
                    result.ErrorMessage = "SMTP password not configured - set SMTP_PASSWORD environment variable";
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
                await client.AuthenticateAsync(from, _smtpPassword, ct);

                await client.SendAsync(message, ct);
                await client.DisconnectAsync(true, ct);

                result.Success = true;
                result.MessageId = message.MessageId;
                result.SentAt = DateTime.UtcNow;

                _logger.LogInformation(
                    "SMTP_EMAIL: Email sent successfully from {From} to {To}, MessageId: {MessageId}",
                    from, string.Join(", ", to), result.MessageId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SMTP_EMAIL: Failed to send email from {From} to {To}",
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
            _logger.LogInformation("SMTP_EMAIL: Sending ops email via {Mailbox}", _opsMailbox);
            return await SendEmailAsync(_opsMailbox, to, subject, body, isHtml, ct: ct);
        }

        public async Task<EmailServiceResult> SendTreasuryOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default)
        {
            _logger.LogInformation("SMTP_EMAIL: Sending treasury ops email via {Mailbox}", _treasuryOpsMailbox);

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
            _logger.LogInformation("SMTP_EMAIL: Sending bank ops email via {Mailbox}", _bankOpsMailbox);
            return await SendEmailAsync(_bankOpsMailbox, to, subject, body, isHtml, ct: ct);
        }
    }
}
