using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface INotificationService
    {
        Task SendEscrowInitiationNotificationAsync(string escrowId, EscrowSettlementRequest request, List<string> recipients, CancellationToken ct = default);
        Task SendEscrowRollbackNotificationAsync(string escrowId, string reason, List<string> recipients, CancellationToken ct = default);
        Task SendBankCreditConfirmationNotificationAsync(string escrowId, string uetr, List<string> recipients, CancellationToken ct = default);
        Task SendMultisigReleaseNotificationAsync(string escrowId, List<string> recipients, CancellationToken ct = default);
    }

    public class NotificationService : INotificationService
    {
        private readonly ILogger<NotificationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly IEmailService _emailService;

        public NotificationService(
            ILogger<NotificationService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IEmailService emailService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _emailService = emailService;
        }

        public async Task SendEscrowInitiationNotificationAsync(
            string escrowId, 
            EscrowSettlementRequest request, 
            List<string> recipients, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Sending escrow initiation notification for {EscrowId} to {Count} recipients",
                escrowId, recipients.Count);

            var subject = $"Escrow Settlement Initiated - {escrowId}";
            var body = $@"
Escrow Settlement Initiated

Escrow ID: {escrowId}
Amount: {request.Amount:N2} {request.Currency}
Beneficiary: {request.Beneficiary.AccountName}
Account: {request.Beneficiary.AccountNumber}
Bank: {request.Beneficiary.BankName}
Purpose: {request.Purpose}
Value Date: {request.ValueDate:yyyy-MM-dd}

Status: Awaiting Treasury and Legal Sign-off for SWIFT Dispatch

Sign off at: https://signing.korenet.cloud/ — Dashboard, 'Escrow settlements awaiting signature'.
Roster signers sign under their own M365 identity; dual sign-off requires two distinct people.

Required Actions:
- Treasury Signer: Review and approve payment instruction
- Legal Signer: Review and approve compliance documentation
- Compliance: Monitor for regulatory requirements

This is a production escrow settlement requiring dual sign-off before SWIFT dispatch.

KoreNet Escrow Framework
{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC
";

            foreach (var recipient in recipients)
            {
                await SendEmailAsync(recipient, subject, body, ct);
            }

            await _auditTrail.LogAsync("EscrowInitiationNotificationSent", new
            {
                escrowId,
                recipients,
                timestamp = DateTime.UtcNow
            });
        }

        public async Task SendEscrowRollbackNotificationAsync(
            string escrowId, 
            string reason, 
            List<string> recipients, 
            CancellationToken ct = default)
        {
            _logger.LogWarning("Sending escrow rollback notification for {EscrowId}", escrowId);

            var subject = $"URGENT: Escrow Settlement Rollback - {escrowId}";
            var body = $@"
URGENT: Escrow Settlement Rollback

Escrow ID: {escrowId}
Reason: {reason}
Timestamp: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC

The escrow settlement has been rolled back due to the reason stated above.

Actions Taken:
- Treasury funds unreserved
- Incident record created
- Compliance and Executive teams notified

Required Actions:
- Review incident record
- Investigate root cause
- Determine if resubmission is appropriate

KoreNet Escrow Framework
";

            foreach (var recipient in recipients)
            {
                await SendEmailAsync(recipient, subject, body, ct);
            }

            await _auditTrail.LogAsync("EscrowRollbackNotificationSent", new
            {
                escrowId,
                reason,
                recipients,
                timestamp = DateTime.UtcNow
            });
        }

        public async Task SendBankCreditConfirmationNotificationAsync(
            string escrowId, 
            string uetr, 
            List<string> recipients, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Sending bank credit confirmation notification for {EscrowId}", escrowId);

            var subject = $"Bank Credit Confirmed - {escrowId}";
            var body = $@"
Bank Credit Confirmation Received

Escrow ID: {escrowId}
UETR: {uetr}
Confirmed At: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC

The beneficiary bank has confirmed credit posting for this escrow settlement.

Next Steps:
- Multisig release flow will be initiated
- Funds will be marked visible and spendable in client portal
- Comprehensive documentation will be generated

KoreNet Escrow Framework
";

            foreach (var recipient in recipients)
            {
                await SendEmailAsync(recipient, subject, body, ct);
            }

            await _auditTrail.LogAsync("BankCreditConfirmationNotificationSent", new
            {
                escrowId,
                uetr,
                recipients,
                timestamp = DateTime.UtcNow
            });
        }

        public async Task SendMultisigReleaseNotificationAsync(
            string escrowId, 
            List<string> recipients, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Sending multisig release notification for {EscrowId}", escrowId);

            var subject = $"Escrow Funds Released - {escrowId}";
            var body = $@"
Escrow Funds Released

Escrow ID: {escrowId}
Released At: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC

The escrow funds have been released following successful:
- Bank credit confirmation
- Treasury signer approval
- Legal signer approval

Status: POSTED_AND_RELEASED

The funds are now visible and spendable in the client portal.

KoreNet Escrow Framework
";

            foreach (var recipient in recipients)
            {
                await SendEmailAsync(recipient, subject, body, ct);
            }

            await _auditTrail.LogAsync("MultisigReleaseNotificationSent", new
            {
                escrowId,
                recipients,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task SendEmailAsync(string recipient, string subject, string body, CancellationToken ct)
        {
            _logger.LogInformation("Attempting to send email to {Recipient}: {Subject}", recipient, subject);

            var smtpHost = _configuration["Notifications:SmtpHost"];
            if (string.IsNullOrEmpty(smtpHost))
            {
                // No SMTP relay configured — fall back to Microsoft Graph sendMail
                // (IEmailService → MicrosoftGraphEmailService) so notifications are
                // not silently dropped. Result is logged, never faked. The Graph
                // client throws on failure — notifications must never break the
                // settlement flow that triggered them, so catch everything.
                _logger.LogInformation("Notifications:SmtpHost not configured — sending '{Recipient}' via Graph email fallback", recipient);
                try
                {
                    var graphResult = await _emailService.SendOpsEmailAsync(
                        new[] { recipient }, subject, body, isHtml: false, ct);
                    if (graphResult.Success)
                    {
                        _logger.LogInformation("Email sent via Graph fallback to {Recipient}: {Subject} ({MessageId})",
                            recipient, subject, graphResult.MessageId);
                    }
                    else
                    {
                        _logger.LogError("Graph email fallback failed for {Recipient}: {Subject} — {Error}",
                            recipient, subject, graphResult.ErrorMessage);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Graph email fallback threw for {Recipient}: {Subject}", recipient, subject);
                }
                return;
            }

            var smtpPort = int.TryParse(_configuration["Notifications:SmtpPort"], out var port) ? port : 587;
            var smtpUser = _configuration["Notifications:SmtpUser"] ?? string.Empty;
            var smtpPass = _configuration["Notifications:SmtpPassword"] ?? string.Empty;
            var fromAddress = _configuration["Notifications:FromAddress"] ?? "noreply@korenet.cloud";

            using var smtpClient = new System.Net.Mail.SmtpClient(smtpHost, smtpPort)
            {
                EnableSsl = true,
                Credentials = new System.Net.NetworkCredential(smtpUser, smtpPass)
            };

            using var message = new System.Net.Mail.MailMessage(fromAddress, recipient, subject, body);
            await smtpClient.SendMailAsync(message, ct);
            _logger.LogInformation("Email sent successfully to {Recipient}: {Subject}", recipient, subject);
        }
    }
}
