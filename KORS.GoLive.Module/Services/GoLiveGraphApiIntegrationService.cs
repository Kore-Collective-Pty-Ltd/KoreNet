using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using KORS.GoLive.Module.Models;
using CorridorActivationResult = KORS.GoLive.Module.Models.CorridorActivationResult;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;
using System.Net;
using System.Text;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Go-Live Graph API Integration Service.
/// Sends email notifications via Microsoft Graph API (acbops@korenet.cloud, acbliquidityops@korenet.cloud,
/// acbops@korenet.cloud) at key Go-Live pipeline milestones.
///
/// Notification triggers:
///   - Go-Live execution start (ops)
///   - Critical section failures (ops + treasuryops)
///   - Corridor activations summary (bankops + treasuryops)
///   - Final Go-Live report (all mailboxes)
///   - Security events / LICK failures (ops)
/// </summary>
public interface IGoLiveGraphApiIntegrationService
{
    /// <summary>
    /// Sends Go-Live execution start notification.
    /// </summary>
    Task<GraphEmailNotificationResult> NotifyGoLiveStartAsync(CancellationToken ct = default);

    /// <summary>
    /// Sends notification when a critical section fails.
    /// </summary>
    Task<GraphEmailNotificationResult> NotifySectionFailureAsync(
        int sectionNumber,
        string sectionName,
        string failureReason,
        CancellationToken ct = default);

    /// <summary>
    /// Sends corridor activation summary notification.
    /// </summary>
    Task<GraphEmailNotificationResult> NotifyCorridorActivationsAsync(
        List<CorridorActivationResult> activations,
        CancellationToken ct = default);

    /// <summary>
    /// Sends the final Go-Live report notification with full summary.
    /// </summary>
    Task<GraphEmailNotificationResult> NotifyGoLiveReportAsync(
        GoLiveReport report,
        CancellationToken ct = default);

    /// <summary>
    /// Sends security event notification (LICK failures, multi-sig issues).
    /// </summary>
    Task<GraphEmailNotificationResult> NotifySecurityEventAsync(
        string eventType,
        string description,
        CancellationToken ct = default);

    /// <summary>
    /// Returns the summary of all Graph API email notifications sent during this execution.
    /// </summary>
    GraphApiGoLiveSummary GetNotificationSummary();
}

public class GoLiveGraphApiIntegrationService : IGoLiveGraphApiIntegrationService
{
    private readonly IEmailService _emailService;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _config;
    private readonly ILogger<GoLiveGraphApiIntegrationService> _logger;
    private readonly ConcurrentBag<GraphEmailNotificationResult> _notificationResults = new();

    // Notification recipients from configuration
    private readonly string[] _opsRecipients;
    private readonly string[] _treasuryOpsRecipients;
    private readonly string[] _bankOpsRecipients;

    public GoLiveGraphApiIntegrationService(
        IEmailService emailService,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        IConfiguration config,
        ILogger<GoLiveGraphApiIntegrationService> logger)
    {
        _emailService = emailService;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _config = config;
        _logger = logger;

        // Load notification recipients from config with sensible defaults
        _opsRecipients = (_config["GoLive:Notifications:OpsRecipients"] ?? "acbops@korenet.cloud")
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        _treasuryOpsRecipients = (_config["GoLive:Notifications:TreasuryOpsRecipients"] ?? "acbliquidityops@korenet.cloud")
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        _bankOpsRecipients = (_config["GoLive:Notifications:BankOpsRecipients"] ?? "acbops@korenet.cloud")
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
    }

    public async Task<GraphEmailNotificationResult> NotifyGoLiveStartAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[GraphAPI] Sending Go-Live execution start notification");

        var subject = $"[KORS Go-Live] Pipeline Execution Started — {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC";
        var body = BuildGoLiveStartEmailBody();

        var result = new GraphEmailNotificationResult
        {
            NotificationType = "GOLIVE_START",
            Mailbox = "acbops@korenet.cloud",
            Recipients = _opsRecipients.ToList(),
            Subject = subject,
            SentAt = DateTime.UtcNow
        };

        try
        {
            var emailResult = await _emailService.SendOpsEmailAsync(_opsRecipients, subject, body, isHtml: true, ct);
            result.Success = emailResult.Success;
            result.MessageId = emailResult.MessageId;
            if (!emailResult.Success)
            {
                result.ErrorMessage = emailResult.ErrorMessage ?? "Unknown error";
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[GraphAPI] Failed to send Go-Live start notification");
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _notificationResults.Add(result);

        await _auditTrail.LogAsync("GoLiveGraphApiStartNotification", new
        {
            notificationType = result.NotificationType,
            success = result.Success,
            messageId = result.MessageId
        });

        return result;
    }

    public async Task<GraphEmailNotificationResult> NotifySectionFailureAsync(
        int sectionNumber,
        string sectionName,
        string failureReason,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[GraphAPI] Sending section failure notification: Section {Section} ({Name})",
            sectionNumber, sectionName);

        var subject = $"[KORS Go-Live] CRITICAL — Section {sectionNumber} ({sectionName}) FAILED";
        var body = BuildSectionFailureEmailBody(sectionNumber, sectionName, failureReason);

        // Critical failures go to ops AND treasury ops
        var allRecipients = _opsRecipients.Concat(_treasuryOpsRecipients).Distinct().ToArray();

        var result = new GraphEmailNotificationResult
        {
            NotificationType = "SECTION_FAILURE",
            Mailbox = "acbops@korenet.cloud",
            Recipients = allRecipients.ToList(),
            Subject = subject,
            SentAt = DateTime.UtcNow
        };

        try
        {
            var emailResult = await _emailService.SendOpsEmailAsync(allRecipients, subject, body, isHtml: true, ct);
            result.Success = emailResult.Success;
            result.MessageId = emailResult.MessageId;
            if (!emailResult.Success)
            {
                result.ErrorMessage = emailResult.ErrorMessage ?? "Unknown error";
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[GraphAPI] Failed to send section failure notification for Section {Section}", sectionNumber);
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _notificationResults.Add(result);

        await _auditTrail.LogAsync("GoLiveGraphApiSectionFailure", new
        {
            notificationType = result.NotificationType,
            sectionNumber,
            sectionName,
            success = result.Success
        });

        return result;
    }

    public async Task<GraphEmailNotificationResult> NotifyCorridorActivationsAsync(
        List<CorridorActivationResult> activations,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[GraphAPI] Sending corridor activation summary notification");

        var activated = activations.Count(a => a.ExecutionEnabled);
        var blocked = activations.Count(a => !a.ExecutionEnabled);

        var subject = $"[KORS Go-Live] Corridor Activations — {activated}/{activations.Count} Active";
        var body = BuildCorridorActivationsEmailBody(activations);

        // Corridor activations go to bank ops and treasury ops
        var allRecipients = _bankOpsRecipients.Concat(_treasuryOpsRecipients).Distinct().ToArray();

        var result = new GraphEmailNotificationResult
        {
            NotificationType = "CORRIDOR_ACTIVATIONS",
            Mailbox = "acbops@korenet.cloud",
            Recipients = allRecipients.ToList(),
            Subject = subject,
            SentAt = DateTime.UtcNow
        };

        try
        {
            var emailResult = await _emailService.SendBankOpsEmailAsync(allRecipients, subject, body, isHtml: true, ct);
            result.Success = emailResult.Success;
            result.MessageId = emailResult.MessageId;
            if (!emailResult.Success)
            {
                result.ErrorMessage = emailResult.ErrorMessage ?? "Unknown error";
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[GraphAPI] Failed to send corridor activations notification");
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _notificationResults.Add(result);

        await _auditTrail.LogAsync("GoLiveGraphApiCorridorNotification", new
        {
            notificationType = result.NotificationType,
            totalCorridors = activations.Count,
            activated,
            blocked,
            success = result.Success
        });

        return result;
    }

    public async Task<GraphEmailNotificationResult> NotifyGoLiveReportAsync(
        GoLiveReport report,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[GraphAPI] Sending Go-Live report notification: {ReportId}", report.ReportId);

        var subject = $"[KORS Go-Live] Final Report — {report.ReportId} — State: {report.GlobalAutonomyState}";
        var body = BuildGoLiveReportEmailBody(report);

        // Final report goes to ALL mailboxes
        var allRecipients = _opsRecipients
            .Concat(_treasuryOpsRecipients)
            .Concat(_bankOpsRecipients)
            .Distinct()
            .ToArray();

        var result = new GraphEmailNotificationResult
        {
            NotificationType = "GOLIVE_REPORT",
            Mailbox = "acbops@korenet.cloud",
            Recipients = allRecipients.ToList(),
            Subject = subject,
            SentAt = DateTime.UtcNow
        };

        try
        {
            var emailResult = await _emailService.SendOpsEmailAsync(allRecipients, subject, body, isHtml: true, ct);
            result.Success = emailResult.Success;
            result.MessageId = emailResult.MessageId;
            if (!emailResult.Success)
            {
                result.ErrorMessage = emailResult.ErrorMessage ?? "Unknown error";
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[GraphAPI] Failed to send Go-Live report notification");
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _notificationResults.Add(result);

        await _auditTrail.LogAsync("GoLiveGraphApiReportNotification", new
        {
            notificationType = result.NotificationType,
            report.ReportId,
            report.GlobalAutonomyState,
            success = result.Success
        });

        return result;
    }

    public async Task<GraphEmailNotificationResult> NotifySecurityEventAsync(
        string eventType,
        string description,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[GraphAPI] Sending security event notification: {EventType}", eventType);

        var subject = $"[KORS Go-Live] SECURITY — {eventType}";
        var body = BuildSecurityEventEmailBody(eventType, description);

        var result = new GraphEmailNotificationResult
        {
            NotificationType = "SECURITY_EVENT",
            Mailbox = "acbops@korenet.cloud",
            Recipients = _opsRecipients.ToList(),
            Subject = subject,
            SentAt = DateTime.UtcNow
        };

        try
        {
            var emailResult = await _emailService.SendOpsEmailAsync(_opsRecipients, subject, body, isHtml: true, ct);
            result.Success = emailResult.Success;
            result.MessageId = emailResult.MessageId;
            if (!emailResult.Success)
            {
                result.ErrorMessage = emailResult.ErrorMessage ?? "Unknown error";
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[GraphAPI] Failed to send security event notification");
            result.Success = false;
            result.ErrorMessage = ex.Message;
        }

        _notificationResults.Add(result);

        await _auditTrail.LogAsync("GoLiveGraphApiSecurityNotification", new
        {
            notificationType = result.NotificationType,
            eventType,
            success = result.Success
        });

        return result;
    }

    public GraphApiGoLiveSummary GetNotificationSummary()
    {
        var snapshot = _notificationResults.ToArray();
        return new GraphApiGoLiveSummary
        {
            TotalNotificationsSent = snapshot.Length,
            SuccessfulNotifications = snapshot.Count(r => r.Success),
            FailedNotifications = snapshot.Count(r => !r.Success),
            NotificationResults = snapshot.ToList(),
            CompletedAt = DateTime.UtcNow
        };
    }

    // ══════════════════════════════════════════════════════════════════
    // Email Body Builders
    // ══════════════════════════════════════════════════════════════════

    private static string BuildGoLiveStartEmailBody()
    {
        var sb = new StringBuilder();
        sb.AppendLine("<html><body style='font-family: Arial, sans-serif;'>");
        sb.AppendLine("<h2 style='color: #0066cc;'>KORS Global Autonomy Go-Live — Execution Started</h2>");
        sb.AppendLine("<hr/>");
        sb.AppendLine($"<p><strong>Started At:</strong> {DateTime.UtcNow:O}</p>");
        sb.AppendLine("<p>The KORS Global Autonomy Go-Live pipeline has begun execution across all 16 sections.</p>");
        sb.AppendLine("<h3>Pipeline Sections:</h3>");
        sb.AppendLine("<ol>");
        sb.AppendLine("<li>System Validation</li>");
        sb.AppendLine("<li>Connector Discovery &amp; Build</li>");
        sb.AppendLine("<li>Messaging Rail Deployment</li>");
        sb.AppendLine("<li>Organization &amp; HR Structure Sync</li>");
        sb.AppendLine("<li>Global Transaction Discovery</li>");
        sb.AppendLine("<li>Global Correlation Graph</li>");
        sb.AppendLine("<li>Genesis Rerun</li>");
        sb.AppendLine("<li>Global Ledger Merge</li>");
        sb.AppendLine("<li>Ledger Remediation</li>");
        sb.AppendLine("<li>Global Payment Recovery</li>");
        sb.AppendLine("<li>Bank Artifact Automation</li>");
        sb.AppendLine("<li>Parity Validation</li>");
        sb.AppendLine("<li>Corridor Re-Activation</li>");
        sb.AppendLine("<li>Permanent Monitoring</li>");
        sb.AppendLine("<li>Autonomous Control Handover</li>");
        sb.AppendLine("<li>Final Global Report</li>");
        sb.AppendLine("</ol>");
        sb.AppendLine("<p><em>All events are signed with LICK and anchored in KoreAudit.</em></p>");
        sb.AppendLine("</body></html>");
        return sb.ToString();
    }

    private static string BuildSectionFailureEmailBody(int sectionNumber, string sectionName, string failureReason)
    {
        var sb = new StringBuilder();
        sb.AppendLine("<html><body style='font-family: Arial, sans-serif;'>");
        sb.AppendLine("<h2 style='color: #cc0000;'>KORS Go-Live — CRITICAL Section Failure</h2>");
        sb.AppendLine("<hr/>");
        sb.AppendLine($"<p><strong>Section:</strong> {sectionNumber} — {WebUtility.HtmlEncode(sectionName)}</p>");
        sb.AppendLine($"<p><strong>Failed At:</strong> {DateTime.UtcNow:O}</p>");
        sb.AppendLine($"<p><strong>Failure Reason:</strong></p>");
        sb.AppendLine($"<pre style='background: #fff0f0; padding: 10px; border: 1px solid #cc0000;'>{WebUtility.HtmlEncode(failureReason)}</pre>");
        sb.AppendLine("<p style='color: #cc0000;'><strong>Action Required:</strong> Investigate and resolve before re-executing the pipeline.</p>");
        sb.AppendLine("</body></html>");
        return sb.ToString();
    }

    private static string BuildCorridorActivationsEmailBody(List<CorridorActivationResult> activations)
    {
        var sb = new StringBuilder();
        sb.AppendLine("<html><body style='font-family: Arial, sans-serif;'>");
        sb.AppendLine("<h2 style='color: #0066cc;'>KORS Go-Live — Corridor Activation Summary</h2>");
        sb.AppendLine("<hr/>");
        sb.AppendLine($"<p><strong>Total Corridors:</strong> {activations.Count}</p>");
        sb.AppendLine($"<p><strong>Activated:</strong> {activations.Count(a => a.ExecutionEnabled)}</p>");
        sb.AppendLine($"<p><strong>Blocked:</strong> {activations.Count(a => !a.ExecutionEnabled)}</p>");
        sb.AppendLine("<table border='1' cellpadding='5' cellspacing='0' style='border-collapse: collapse;'>");
        sb.AppendLine("<tr style='background: #0066cc; color: white;'><th>Corridor</th><th>Enabled</th><th>Drift Grade</th><th>Parity</th><th>Sentinel</th><th>Block Reason</th></tr>");
        foreach (var a in activations)
        {
            var rowColor = a.ExecutionEnabled ? "#f0fff0" : "#fff0f0";
            sb.AppendLine($"<tr style='background: {rowColor};'><td>{WebUtility.HtmlEncode(a.Corridor)}</td><td>{(a.ExecutionEnabled ? "YES" : "NO")}</td><td>{WebUtility.HtmlEncode(a.DriftGrade)}</td><td>{(a.ParityValidated ? "YES" : "NO")}</td><td>{(a.SentinelApproved ? "YES" : "NO")}</td><td>{WebUtility.HtmlEncode(a.BlockReason ?? "—")}</td></tr>");
        }
        sb.AppendLine("</table>");
        sb.AppendLine("</body></html>");
        return sb.ToString();
    }

    private static string BuildGoLiveReportEmailBody(GoLiveReport report)
    {
        var sb = new StringBuilder();
        sb.AppendLine("<html><body style='font-family: Arial, sans-serif;'>");
        sb.AppendLine($"<h2 style='color: #0066cc;'>KORS Global Go-Live Report — {WebUtility.HtmlEncode(report.ReportId)}</h2>");
        sb.AppendLine("<hr/>");
        sb.AppendLine($"<p><strong>Global Autonomy State:</strong> <span style='font-size: 1.2em; font-weight: bold; color: {(report.GlobalAutonomyState == "ACTIVE" ? "#009900" : "#cc6600")};'>{WebUtility.HtmlEncode(report.GlobalAutonomyState)}</span></p>");
        sb.AppendLine($"<p><strong>Generated At:</strong> {report.GeneratedAt:O}</p>");
        sb.AppendLine("<h3>Summary</h3>");
        sb.AppendLine("<table border='1' cellpadding='5' cellspacing='0' style='border-collapse: collapse;'>");
        sb.AppendLine($"<tr><td><strong>Connectors Deployed</strong></td><td>{report.ConnectorsDeployed.Count}</td></tr>");
        sb.AppendLine($"<tr><td><strong>Corridors Activated</strong></td><td>{report.CorridorsActivated.Count}</td></tr>");
        sb.AppendLine($"<tr><td><strong>Transactions Recovered</strong></td><td>{report.TransactionsRecovered}</td></tr>");
        sb.AppendLine($"<tr><td><strong>Ledger Repairs</strong></td><td>{report.LedgerRepairsExecuted}</td></tr>");
        sb.AppendLine($"<tr><td><strong>Outstanding Incidents</strong></td><td>{report.OutstandingIncidents.Count}</td></tr>");
        sb.AppendLine($"<tr><td><strong>Monitoring Loops</strong></td><td>{report.MonitoringLoops.Count}</td></tr>");
        sb.AppendLine($"<tr><td><strong>Control Handover</strong></td><td>{(report.ControlHandover.Success ? "SUCCESS" : "PENDING")}</td></tr>");
        sb.AppendLine($"<tr><td><strong>LICK Signature</strong></td><td><code>{WebUtility.HtmlEncode(report.LickSignature?[..Math.Min(16, report.LickSignature?.Length ?? 0)])}...</code></td></tr>");
        sb.AppendLine($"<tr><td><strong>Audit Anchor</strong></td><td><code>{WebUtility.HtmlEncode(report.AuditAnchorHash?[..Math.Min(16, report.AuditAnchorHash?.Length ?? 0)])}...</code></td></tr>");
        sb.AppendLine("</table>");
        if (report.OutstandingIncidents.Count > 0)
        {
            sb.AppendLine("<h3 style='color: #cc6600;'>Outstanding Incidents</h3>");
            sb.AppendLine("<ul>");
            foreach (var incident in report.OutstandingIncidents)
            {
                sb.AppendLine($"<li>{WebUtility.HtmlEncode(incident)}</li>");
            }
            sb.AppendLine("</ul>");
        }
        sb.AppendLine("<p><em>Report signed with LICK and anchored in KoreAudit.</em></p>");
        sb.AppendLine("</body></html>");
        return sb.ToString();
    }

    private static string BuildSecurityEventEmailBody(string eventType, string description)
    {
        var sb = new StringBuilder();
        sb.AppendLine("<html><body style='font-family: Arial, sans-serif;'>");
        sb.AppendLine("<h2 style='color: #cc0000;'>KORS Go-Live — Security Event</h2>");
        sb.AppendLine("<hr/>");
        sb.AppendLine($"<p><strong>Event Type:</strong> {WebUtility.HtmlEncode(eventType)}</p>");
        sb.AppendLine($"<p><strong>Detected At:</strong> {DateTime.UtcNow:O}</p>");
        sb.AppendLine($"<p><strong>Description:</strong></p>");
        sb.AppendLine($"<pre style='background: #fff0f0; padding: 10px; border: 1px solid #cc0000;'>{WebUtility.HtmlEncode(description)}</pre>");
        sb.AppendLine("<p style='color: #cc0000;'><strong>Action Required:</strong> Review security event and take appropriate action.</p>");
        sb.AppendLine("</body></html>");
        return sb.ToString();
    }
}
