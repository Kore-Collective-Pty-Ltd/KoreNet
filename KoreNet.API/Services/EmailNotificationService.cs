using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IEmailNotificationService
    {
        Task SendMigrationStartedEmailAsync(string email, string migrationId, CancellationToken ct = default);
        Task SendMigrationCompletedEmailAsync(string email, string migrationId, string productionUserId, string accessToken, CancellationToken ct = default);
        Task SendMigrationFailedEmailAsync(string email, string migrationId, string errorMessage, CancellationToken ct = default);
        Task SendKycAmlValidationEmailAsync(string email, bool isValid, string certificateId, CancellationToken ct = default);
        Task SendAccountActivationEmailAsync(string email, string fullName, string activationUrl, string[] linkedAccounts, CancellationToken ct = default);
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

        public async Task SendAccountActivationEmailAsync(string email, string fullName, string activationUrl, string[] linkedAccounts, CancellationToken ct = default)
        {
            _logger.LogInformation("Sending account activation email to {Email}", email);

            var accountsList = string.Join("\n", linkedAccounts.Select(a => $"  • {a}"));

            var emailContent = $@"
Dear {fullName},

Welcome to KoreNet Online Banking!

Your account profile has been created and linked to the following bank accounts:

{accountsList}

To activate your online banking access, please click the button below:

{activationUrl}

This activation link is valid for 24 hours and can only be used once.

After clicking the link, you will be prompted to:
1. Set your secure password
2. Enroll in multi-factor authentication (MFA)
3. Verify your devices
4. Review and accept terms of service

Security Notes:
• Never share this activation link with anyone
• KoreNet will never ask for your password via email
• If you didn't request this activation, please contact support immediately

Mobile App Access:
After activating your account on the web, you can download the KoreNet mobile app:
• iOS: App Store
• Android: Google Play Store

Use the same credentials to sign in to the mobile app.

Support Information:
• Email: support@korenet.cloud
• Phone: +27 (0) 11 123 4567
• Documentation: https://docs.korenet.cloud

Best regards,
KoreNet Onboarding Team

---
This is an automated message. Please do not reply to this email.
";

            await SendEmailAsync(email, "KoreNet Online Banking - Activate Your Account", emailContent, ct);

            await _auditTrail.LogAsync("ACTIVATION_EMAIL_SENT", new
            {
                recipient = email,
                fullName,
                linkedAccountsCount = linkedAccounts.Length,
                emailType = "ACCOUNT_ACTIVATION",
                timestamp = DateTime.UtcNow
            });
        }

        private async Task SendEmailAsync(string to, string subject, string body, CancellationToken ct)
        {
            _logger.LogInformation("Email prepared for {To}", to);
            _logger.LogInformation("Subject: {Subject}", subject);
            _logger.LogDebug("Body: {Body}", body);

            var sendGridApiKey = _configuration["SendGrid:ApiKey"] ?? Environment.GetEnvironmentVariable("SENDGRID_API_KEY");
            var awsSesRegion = _configuration["AWS:SES:Region"] ?? Environment.GetEnvironmentVariable("AWS_SES_REGION");
            var azureCommEndpoint = _configuration["Azure:CommunicationServices:Endpoint"] ?? Environment.GetEnvironmentVariable("AZURE_COMM_ENDPOINT");

            if (!string.IsNullOrEmpty(sendGridApiKey))
            {
                await SendViaSendGridAsync(to, subject, body, sendGridApiKey, ct);
            }
            else if (!string.IsNullOrEmpty(awsSesRegion))
            {
                await SendViaAwsSesAsync(to, subject, body, awsSesRegion, ct);
            }
            else if (!string.IsNullOrEmpty(azureCommEndpoint))
            {
                await SendViaAzureCommunicationServicesAsync(to, subject, body, azureCommEndpoint, ct);
            }
            else
            {
                _logger.LogWarning("EMAIL DELIVERY: No email provider configured. Configure SENDGRID_API_KEY, AWS_SES_REGION, or AZURE_COMM_ENDPOINT.");
                await _auditTrail.LogAsync("EMAIL_NOT_SENT_NO_PROVIDER", new
                {
                    recipient = to,
                    subject,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        private async Task SendViaSendGridAsync(string to, string subject, string body, string apiKey, CancellationToken ct)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", apiKey);

                var fromEmail = _configuration["SendGrid:FromEmail"] ?? "noreply@korenet.cloud";
                var fromName = _configuration["SendGrid:FromName"] ?? "KoreNet Notifications";

                var emailData = new
                {
                    personalizations = new[]
                    {
                        new { to = new[] { new { email = to } } }
                    },
                    from = new { email = fromEmail, name = fromName },
                    subject = subject,
                    content = new[]
                    {
                        new { type = "text/plain", value = body }
                    }
                };

                var json = System.Text.Json.JsonSerializer.Serialize(emailData);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await httpClient.PostAsync("https://api.sendgrid.com/v3/mail/send", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Email sent successfully via SendGrid to {To}", to);
                    await _auditTrail.LogAsync("EMAIL_SENT_SENDGRID", new
                    {
                        recipient = to,
                        subject,
                        timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("SendGrid email failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    await _auditTrail.LogAsync("EMAIL_FAILED_SENDGRID", new
                    {
                        recipient = to,
                        subject,
                        error = errorContent,
                        timestamp = DateTime.UtcNow
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send email via SendGrid to {To}", to);
                await _auditTrail.LogAsync("EMAIL_EXCEPTION_SENDGRID", new
                {
                    recipient = to,
                    subject,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        private async Task SendViaAwsSesAsync(string to, string subject, string body, string region, CancellationToken ct)
        {
            try
            {
                var accessKey = _configuration["AWS:AccessKeyId"] ?? Environment.GetEnvironmentVariable("AWS_ACCESS_KEY_ID");
                var secretKey = _configuration["AWS:SecretAccessKey"] ?? Environment.GetEnvironmentVariable("AWS_SECRET_ACCESS_KEY");
                var fromEmail = _configuration["AWS:SES:FromEmail"] ?? "notifications@korenet.cloud";

                if (string.IsNullOrEmpty(accessKey) || string.IsNullOrEmpty(secretKey))
                {
                    _logger.LogWarning("AWS SES credentials not configured");
                    return;
                }

                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = $"https://email.{region}.amazonaws.com/";
                
                var parameters = new Dictionary<string, string>
                {
                    { "Action", "SendEmail" },
                    { "Source", fromEmail },
                    { "Destination.ToAddresses.member.1", to },
                    { "Message.Subject.Data", subject },
                    { "Message.Body.Text.Data", body },
                    { "Version", "2010-12-01" }
                };

                var content = new System.Net.Http.FormUrlEncodedContent(parameters);
                var response = await httpClient.PostAsync(endpoint, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Email sent successfully via AWS SES to {To}", to);
                    await _auditTrail.LogAsync("EMAIL_SENT_AWS_SES", new
                    {
                        recipient = to,
                        subject,
                        region,
                        timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("AWS SES email failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send email via AWS SES to {To}", to);
            }
        }

        private async Task SendViaAzureCommunicationServicesAsync(string to, string subject, string body, string endpoint, CancellationToken ct)
        {
            try
            {
                var connectionString = _configuration["Azure:CommunicationServices:ConnectionString"] 
                    ?? Environment.GetEnvironmentVariable("AZURE_COMM_CONNECTION_STRING");
                var fromEmail = _configuration["Azure:CommunicationServices:FromEmail"] ?? "noreply@korenet.cloud";

                if (string.IsNullOrEmpty(connectionString))
                {
                    _logger.LogWarning("Azure Communication Services connection string not configured");
                    return;
                }

                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.BaseAddress = new Uri(endpoint);

                var emailData = new
                {
                    senderAddress = fromEmail,
                    recipients = new
                    {
                        to = new[] { new { address = to } }
                    },
                    content = new
                    {
                        subject = subject,
                        plainText = body
                    }
                };

                var json = System.Text.Json.JsonSerializer.Serialize(emailData);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await httpClient.PostAsync("/emails:send?api-version=2023-03-31", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Email sent successfully via Azure Communication Services to {To}", to);
                    await _auditTrail.LogAsync("EMAIL_SENT_AZURE_COMM", new
                    {
                        recipient = to,
                        subject,
                        timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("Azure Communication Services email failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send email via Azure Communication Services to {To}", to);
            }
        }
    }
}
