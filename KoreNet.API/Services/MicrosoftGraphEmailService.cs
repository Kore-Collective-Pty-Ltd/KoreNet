using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Common.Fabric.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Graph;
using Microsoft.Graph.Models;
using Microsoft.Graph.Users.Item.SendMail;

namespace KoreNet.API.Services
{
    public class MicrosoftGraphEmailService : IEmailService
    {
        private readonly ILogger<MicrosoftGraphEmailService> _logger;
        private readonly IConfiguration _configuration;
        private readonly GraphServiceClient? _graphClient;

        private readonly string _opsMailbox;
        private readonly string _treasuryOpsMailbox;
        private readonly string _bankOpsMailbox;

        public MicrosoftGraphEmailService(
            ILogger<MicrosoftGraphEmailService> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;

            // Load mailbox addresses from configuration with defaults
            _opsMailbox = _configuration["MicrosoftGraph:OpsMailbox"] ?? "ops@korenet.cloud";
            _treasuryOpsMailbox = _configuration["MicrosoftGraph:TreasuryOpsMailbox"] ?? "treasuryops@korenet.cloud";
            _bankOpsMailbox = _configuration["MicrosoftGraph:BankOpsMailbox"] ?? "bankops@korenet.cloud";

            try
            {
                var tenantId = _configuration["MicrosoftGraph:TenantId"] 
                    ?? Environment.GetEnvironmentVariable("AZURE_TENANT_ID");
                var clientId = _configuration["MicrosoftGraph:ClientId"] 
                    ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");
                var clientSecret = _configuration["MicrosoftGraph:ClientSecret"] 
                    ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_SECRET");

                // Treat placeholder values as unset
                if (tenantId?.StartsWith("${") == true) tenantId = null;
                if (clientId?.StartsWith("${") == true) clientId = null;
                if (clientSecret?.StartsWith("${") == true) clientSecret = null;

                if (!string.IsNullOrEmpty(tenantId) && 
                    !string.IsNullOrEmpty(clientId) && 
                    !string.IsNullOrEmpty(clientSecret))
                {
                    var credential = new ClientSecretCredential(tenantId, clientId, clientSecret);
                    _graphClient = new GraphServiceClient(credential, new[] { "https://graph.microsoft.com/.default" });
                    _logger.LogInformation("Microsoft Graph client initialized successfully for KoreNet email service");
                    _logger.LogInformation("Configured mailboxes - Ops: {Ops}, TreasuryOps: {TreasuryOps}, BankOps: {BankOps}",
                        _opsMailbox, _treasuryOpsMailbox, _bankOpsMailbox);
                }
                else
                {
                    _logger.LogWarning("Microsoft Graph credentials not configured - email sending will be simulated");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize Microsoft Graph client");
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
                    "MICROSOFT_GRAPH_EMAIL: Sending email from {From} to {To}, Subject: {Subject}",
                    from, string.Join(", ", to), subject);

                if (_graphClient == null)
                {
                    _logger.LogWarning("Microsoft Graph client not initialized - simulating email send");
                    result.Success = true;
                    result.MessageId = $"SIMULATED-{Guid.NewGuid():N}";
                    _logger.LogInformation(
                        "MICROSOFT_GRAPH_EMAIL: Simulated email from {From} to {To}",
                        from, string.Join(", ", to));
                    return result;
                }

                var toRecipients = new List<Recipient>();
                foreach (var recipient in to)
                {
                    toRecipients.Add(new Recipient
                    {
                        EmailAddress = new EmailAddress { Address = recipient }
                    });
                }

                var ccRecipients = new List<Recipient>();
                if (cc != null)
                {
                    foreach (var recipient in cc)
                    {
                        ccRecipients.Add(new Recipient
                        {
                            EmailAddress = new EmailAddress { Address = recipient }
                        });
                    }
                }

                var bccRecipients = new List<Recipient>();
                if (bcc != null)
                {
                    foreach (var recipient in bcc)
                    {
                        bccRecipients.Add(new Recipient
                        {
                            EmailAddress = new EmailAddress { Address = recipient }
                        });
                    }
                }

                var message = new Message
                {
                    Subject = subject,
                    Body = new ItemBody
                    {
                        ContentType = isHtml ? BodyType.Html : BodyType.Text,
                        Content = body
                    },
                    ToRecipients = toRecipients,
                    CcRecipients = ccRecipients.Count > 0 ? ccRecipients : null,
                    BccRecipients = bccRecipients.Count > 0 ? bccRecipients : null,
                    From = new Recipient
                    {
                        EmailAddress = new EmailAddress { Address = from }
                    }
                };

                var sendMailRequest = new SendMailPostRequestBody
                {
                    Message = message,
                    SaveToSentItems = true
                };

                await _graphClient.Users[from].SendMail.PostAsync(sendMailRequest, cancellationToken: ct);

                result.Success = true;
                result.MessageId = Guid.NewGuid().ToString();
                result.SentAt = DateTime.UtcNow;

                _logger.LogInformation(
                    "MICROSOFT_GRAPH_EMAIL: Email sent successfully from {From} to {To}, MessageId: {MessageId}",
                    from, string.Join(", ", to), result.MessageId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "MICROSOFT_GRAPH_EMAIL: Failed to send email from {From} to {To}",
                    from, string.Join(", ", to));

                result.Success = false;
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
            _logger.LogInformation("MICROSOFT_GRAPH_EMAIL: Sending ops email via {Mailbox}", _opsMailbox);
            return await SendEmailAsync(_opsMailbox, to, subject, body, isHtml, ct: ct);
        }

        public async Task<EmailServiceResult> SendTreasuryOpsEmailAsync(
            string[] to,
            string subject,
            string body,
            bool isHtml = true,
            CancellationToken ct = default)
        {
            _logger.LogInformation("MICROSOFT_GRAPH_EMAIL: Sending treasury ops email via {Mailbox}", _treasuryOpsMailbox);
            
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
            _logger.LogInformation("MICROSOFT_GRAPH_EMAIL: Sending bank ops email via {Mailbox}", _bankOpsMailbox);
            return await SendEmailAsync(_bankOpsMailbox, to, subject, body, isHtml, ct: ct);
        }
    }
}
