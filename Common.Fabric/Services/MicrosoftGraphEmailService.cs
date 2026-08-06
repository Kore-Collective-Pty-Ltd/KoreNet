using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Graph;
using Microsoft.Graph.Models;
using Microsoft.Graph.Users.Item.SendMail;
using System.Security.Cryptography;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Microsoft Graph API email service for sending emails via Microsoft 365 mailboxes.
    /// This service is shared across all KoreNet modules for consistent email functionality.
    /// Configured mailboxes: acbops@korenet.cloud, acbliquidityops@korenet.cloud, acbops@korenet.cloud
    /// </summary>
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
            _opsMailbox = _configuration["MicrosoftGraph:OpsMailbox"] ?? "acbops@korenet.cloud";
            _treasuryOpsMailbox = _configuration["MicrosoftGraph:TreasuryOpsMailbox"] ?? "acbliquidityops@korenet.cloud";
            _bankOpsMailbox = _configuration["MicrosoftGraph:BankOpsMailbox"] ?? "acbops@korenet.cloud";

            try
            {
                var tenantId = _configuration["MicrosoftGraph:TenantId"]
                    ?? Environment.GetEnvironmentVariable("AZURE_TENANT_ID");

                // Graph app-only requires an App Registration. Under AKS Workload Identity
                // AZURE_CLIENT_ID is a managed identity, which Entra rejects on the
                // client-secret flow (AADSTS7000232), so never fall back to it there.
                var underWorkloadIdentity = !string.IsNullOrEmpty(
                    Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE"));
                var clientId = _configuration["MicrosoftGraph:ClientId"]
                    ?? (underWorkloadIdentity ? null : Environment.GetEnvironmentVariable("AZURE_CLIENT_ID"));
                var clientSecret = _configuration["MicrosoftGraph:ClientSecret"]
                    ?? (underWorkloadIdentity ? null : Environment.GetEnvironmentVariable("AZURE_CLIENT_SECRET"));

                if (!string.IsNullOrEmpty(tenantId) &&
                    !string.IsNullOrEmpty(clientId) &&
                    !string.IsNullOrEmpty(clientSecret))
                {
                    var credential = new ClientSecretCredential(tenantId, clientId, clientSecret);
                    _graphClient = new GraphServiceClient(credential, new[] { "https://graph.microsoft.com/.default" });
                    _logger.LogInformation("MICROSOFT_GRAPH_EMAIL: Client initialized successfully for KoreNet email service");
                    _logger.LogInformation("MICROSOFT_GRAPH_EMAIL: Configured mailboxes - Ops: {Ops}, TreasuryOps: {TreasuryOps}, BankOps: {BankOps}",
                        _opsMailbox, _treasuryOpsMailbox, _bankOpsMailbox);
                }
                else
                {
                    _logger.LogError("MICROSOFT_GRAPH_EMAIL: CRITICAL - Credentials not configured - email sending DISABLED. Set MicrosoftGraph:TenantId, MicrosoftGraph:ClientId and MicrosoftGraph:ClientSecret to an App Registration.");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "MICROSOFT_GRAPH_EMAIL: Failed to initialize Microsoft Graph client");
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
                    _logger.LogError("MICROSOFT_GRAPH_EMAIL: Cannot send email - Microsoft Graph client not initialized. Check AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET environment variables.");
                    result.Success = false;
                    result.ErrorMessage = "Microsoft Graph client not initialized - email credentials not configured";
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

                // Note: Don't set From/Sender explicitly - the sender is defined by the
                // /users/{mailbox}/sendMail endpoint path. Setting From can trigger
                // "send as/on behalf of" permission checks that may fail even with Mail.Send granted.
                var message = new Message
                {
                    Subject = subject,
                    Body = new ItemBody
                    {
                        ContentType = isHtml ? BodyType.Html : BodyType.Text,
                        Content = body
                    },
                    ToRecipients = toRecipients,
                    CcRecipients = ccRecipients,
                    BccRecipients = bccRecipients
                };

                var sendMailRequest = new SendMailPostRequestBody
                {
                    Message = message,
                    SaveToSentItems = true
                };

                await _graphClient.Users[from].SendMail.PostAsync(sendMailRequest, cancellationToken: ct);

                result.Success = true;
                result.MessageId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8]}";
                result.SentAt = DateTime.UtcNow;

                _logger.LogInformation(
                    "MICROSOFT_GRAPH_EMAIL: Email sent successfully from {From} to {To}, MessageId: {MessageId}",
                    from, string.Join(", ", to), result.MessageId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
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

            // CC ops mailbox on all treasury ops emails for visibility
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
