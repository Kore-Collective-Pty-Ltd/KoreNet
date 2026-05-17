using System;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IEmailNotificationService
    {
        Task SendAccountActivationEmailAsync(string email, string fullName, string activationUrl, string[] linkedAccounts);
        Task SendMigrationStartedEmailAsync(string email, string migrationId, CancellationToken ct = default);
        Task SendMigrationCompletedEmailAsync(string email, string migrationId, string productionUserId, string accessToken, CancellationToken ct = default);
        Task SendMigrationFailedEmailAsync(string email, string migrationId, string errorMessage, CancellationToken ct = default);
        Task SendKycAmlValidationEmailAsync(string email, bool isValid, string certificateId, CancellationToken ct = default);
    }

    public class EmailNotificationService : IEmailNotificationService
    {
        private readonly ILogger<EmailNotificationService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;

        public EmailNotificationService(
            ILogger<EmailNotificationService> logger,
            IConfiguration configuration,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _configuration = configuration;
            _auditTrail = auditTrail;
        }

        public async Task SendAccountActivationEmailAsync(string email, string fullName, string activationUrl, string[] linkedAccounts)
        {
            _logger.LogInformation("Sending account activation email to {Email} for {FullName}", email, fullName);

            var linkedAccountsList = linkedAccounts.Length > 0
                ? string.Join("\n", linkedAccounts.Select((a, i) => $"  {i + 1}. {a}"))
                : "  None linked yet";

            var emailContent = $@"
Dear {fullName},

Welcome to KoreNet! Your account has been created and is ready for activation.

Activation Link: {activationUrl}

Linked Accounts:
{linkedAccountsList}

Please click the activation link above to complete your account setup.
This link expires in 24 hours.

If you did not request this account, please contact support immediately.

Best regards,
KoreNet Team
";

            await SendEmailAsync(email, "Activate Your KoreNet Account", emailContent, CancellationToken.None);

            await _auditTrail.LogAsync("ACTIVATION_EMAIL_SENT", new
            {
                recipient = email,
                fullName,
                linkedAccountsCount = linkedAccounts.Length,
                timestamp = DateTime.UtcNow
            });
        }


        public async Task SendMigrationStartedEmailAsync(string email, string migrationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending migration started email to {Email} for migration {MigrationId}", email, migrationId);

            var emailContent = $@"
Dear User,

Your sandbox-to-production migration has been initiated.

Migration ID: {migrationId}
Status: IN PROGRESS
Started At: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}

The migration process includes:
1. KYC/AML Validation
2. OFAC Sanctions Screening
3. Production User Creation
4. OAuth Token Generation
5. Role Assignment

You will receive another email once the migration is complete.

Best regards,
KoreNet Migration Team
";

            await SendEmailAsync(email, "KoreNet Migration Started", emailContent, ct);

            await _auditTrail.LogAsync("MIGRATION_EMAIL_SENT", new
            {
                recipient = email,
                migrationId,
                emailType = "MIGRATION_STARTED",
                timestamp = DateTime.UtcNow
            });
        }

        public async Task SendMigrationCompletedEmailAsync(string email, string migrationId, string productionUserId, string accessToken, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending migration completed email to {Email} for migration {MigrationId}", email, migrationId);

            var emailContent = $@"
Dear User,

Your sandbox-to-production migration has been completed successfully!

Migration ID: {migrationId}
Production User ID: {productionUserId}
Status: COMPLETED
Completed At: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}

Your Production Credentials:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Access Token (expires in 1 hour):
{accessToken.Substring(0, Math.Min(50, accessToken.Length))}...

IMPORTANT SECURITY NOTES:
• Store your access token securely
• Never share your credentials
• Use the refresh token to obtain new access tokens
• Your API key is available in the migration response

Production Environment Access:
• API Endpoint: https://api.korenet.cloud
• Documentation: https://docs.korenet.cloud
• Support: bryan@korenet.cloud

Next Steps:
1. Test your API access using the provided token
2. Configure your production integrations
3. Review your assigned roles and permissions
4. Complete any remaining onboarding requirements

Best regards,
KoreNet Migration Team
";

            await SendEmailAsync(email, "KoreNet Migration Completed", emailContent, ct);

            await _auditTrail.LogAsync("MIGRATION_EMAIL_SENT", new
            {
                recipient = email,
                migrationId,
                productionUserId,
                emailType = "MIGRATION_COMPLETED",
                timestamp = DateTime.UtcNow
            });
        }

        public async Task SendMigrationFailedEmailAsync(string email, string migrationId, string errorMessage, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending migration failed email to {Email} for migration {MigrationId}", email, migrationId);

            var emailContent = $@"
Dear User,

Your sandbox-to-production migration encountered an error.

Migration ID: {migrationId}
Status: FAILED
Failed At: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}

Error Details:
{errorMessage}

Next Steps:
1. Review the error message above
2. Contact support if you need assistance: bryan@korenet.cloud
3. Provide your Migration ID when contacting support
4. You can retry the migration once the issue is resolved

Support Information:
• Email: bryan@korenet.cloud
• Documentation: https://docs.korenet.cloud
• Status Page: https://status.korenet.cloud

Best regards,
KoreNet Migration Team
";

            await SendEmailAsync(email, "KoreNet Migration Failed", emailContent, ct);

            await _auditTrail.LogAsync("MIGRATION_EMAIL_SENT", new
            {
                recipient = email,
                migrationId,
                emailType = "MIGRATION_FAILED",
                errorMessage,
                timestamp = DateTime.UtcNow
            });
        }

        public async Task SendKycAmlValidationEmailAsync(string email, bool isValid, string certificateId, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending KYC/AML validation email to {Email}, valid: {IsValid}", email, isValid);

            var status = isValid ? "PASSED" : "FAILED";
            var emailContent = $@"
Dear User,

Your KYC/AML validation has been {status.ToLower()}.

Certificate ID: {certificateId}
Validation Status: {status}
Validated At: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}

{(isValid ? @"Your identity has been successfully verified and you meet all compliance requirements.

Next Steps:
• Your migration will continue automatically
• You will receive production credentials once migration is complete
• Keep this certificate ID for your records
" : @"Your identity verification did not meet all compliance requirements.

Possible Reasons:
• OFAC sanctions screening flagged issues
• Incomplete or invalid identity documents
• High-risk entity classification

Next Steps:
• Contact compliance@korenet.cloud for details
• Provide additional documentation if requested
• Retry migration after resolving compliance issues
")}

Best regards,
KoreNet Compliance Team
";

            await SendEmailAsync(email, $"KYC/AML Validation {status}", emailContent, ct);

            await _auditTrail.LogAsync("KYC_EMAIL_SENT", new
            {
                recipient = email,
                isValid,
                certificateId,
                timestamp = DateTime.UtcNow
            });
        }

        private async Task SendEmailAsync(string to, string subject, string body, CancellationToken ct)
        {
            _logger.LogInformation("Email prepared for {To}", to);
            _logger.LogInformation("Subject: {Subject}", subject);
            _logger.LogDebug("Body: {Body}", body);

            var acsConnectionString = _configuration["AzureCommunicationServices:ConnectionString"]
                ?? Environment.GetEnvironmentVariable("AZURE_COMMUNICATION_SERVICES_CONNECTION_STRING");
            var senderAddress = _configuration["AzureCommunicationServices:SenderAddress"]
                ?? Environment.GetEnvironmentVariable("AZURE_EMAIL_SENDER_ADDRESS")
                ?? "noreply@korenet.cloud";

            if (!string.IsNullOrEmpty(acsConnectionString))
            {
                try
                {
                    using var httpClient = new HttpClient();
                    var endpoint = acsConnectionString.Split(';')
                        .FirstOrDefault(p => p.StartsWith("endpoint=", StringComparison.OrdinalIgnoreCase))
                        ?.Substring("endpoint=".Length);

                    if (!string.IsNullOrEmpty(endpoint))
                    {
                        var emailPayload = new
                        {
                            senderAddress,
                            recipients = new { to = new[] { new { address = to } } },
                            content = new { subject, plainText = body }
                        };
                        var json = JsonSerializer.Serialize(emailPayload);
                        var request = new HttpRequestMessage(HttpMethod.Post, $"{endpoint}/emails:send?api-version=2023-03-31")
                        {
                            Content = new StringContent(json, Encoding.UTF8, "application/json")
                        };
                        var response = await httpClient.SendAsync(request, ct);
                        _logger.LogInformation("Azure Communication Services email sent to {To}, status: {Status}", to, response.StatusCode);

                        await _auditTrail.LogAsync("EMAIL_DISPATCHED_ACS", new
                        {
                            recipient = to,
                            subject,
                            status = response.StatusCode.ToString(),
                            timestamp = DateTime.UtcNow
                        });
                        return;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Azure Communication Services email delivery failed for {To}, recording to audit trail", to);
                }
            }
            else
            {
                _logger.LogWarning("AZURE_COMMUNICATION_SERVICES_CONNECTION_STRING not configured, email recorded to audit trail only");
            }

            await _auditTrail.LogAsync("EMAIL_QUEUED_FALLBACK", new
            {
                recipient = to,
                subject,
                bodyLength = body.Length,
                reason = "ACS not configured or delivery failed",
                timestamp = DateTime.UtcNow
            });
        }
    }
}
