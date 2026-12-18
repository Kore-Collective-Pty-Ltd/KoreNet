using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Common.Constants;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of Teams message composer.
/// Creates human-readable, compliance-safe messages in the standard KoreNet format.
/// </summary>
public sealed partial class TeamsMessageComposer : ITeamsMessageComposer
{
    private readonly TeamsOptions _options;
    private readonly ILogger<TeamsMessageComposer> _logger;

    // Regex patterns for sensitive data redaction
    [GeneratedRegex(@"\b\d{10,}\b", RegexOptions.Compiled)]
    private static partial Regex AccountNumberPattern();

    [GeneratedRegex(@"\b[A-Z]{2}\d{2}[A-Z0-9]{4,30}\b", RegexOptions.Compiled | RegexOptions.IgnoreCase)]
    private static partial Regex IbanPattern();

    [GeneratedRegex(@"\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b", RegexOptions.Compiled)]
    private static partial Regex SsnPattern();

    public TeamsMessageComposer(
        IOptions<TeamsOptions> options,
        ILogger<TeamsMessageComposer> logger)
    {
        _options = options.Value;
        _logger = logger;
    }

    /// <inheritdoc />
    public string ComposeRootCaseMessage(TeamsCaseDto caseDto, KoreNetEventDto eventDto)
    {
        var sb = new StringBuilder();

        // Title line
        var severity = FormatSeverity(eventDto.Severity);
        var caseIdShort = FormatCaseIdShort(caseDto.Id);
        var amount = FormatAmount(eventDto.Amount, eventDto.Currency);

        sb.AppendLine($"<b>[{severity}] [CASE:{caseIdShort}] [{eventDto.Bank}] {eventDto.EventType} — {amount}</b>");
        sb.AppendLine();

        // Body lines
        sb.AppendLine($"• <b>KoreId:</b> {eventDto.KoreId}");
        sb.AppendLine($"• <b>UETR:</b> {eventDto.Uetr?.ToString() ?? "n/a"} | <b>TRN:</b> {eventDto.Trn ?? "n/a"}");
        sb.AppendLine($"• <b>Stage:</b> {eventDto.CurrentMilestone ?? "UNKNOWN"} → Target: SPENDABLE");
        sb.AppendLine($"• <b>Summary:</b> {RedactSensitiveInfo(eventDto.HumanSummary)}");
        sb.AppendLine($"• <b>Next action:</b> {eventDto.NextAction}");

        // Links
        var caseUrl = GetCaseUrl(caseDto.Id);
        var packUrl = caseDto.PackUrl ?? "pending";
        sb.AppendLine($"• <b>Links:</b> <a href=\"{caseUrl}\">Case</a> | Pack={packUrl}");

        // Footer
        sb.AppendLine();
        sb.AppendLine("<i>(Account numbers redacted for security)</i>");

        return sb.ToString();
    }

    /// <inheritdoc />
    public string ComposeUpdateMessage(
        TeamsCaseDto caseDto,
        string updateSummary,
        string delta,
        string nextAction,
        IEnumerable<string>? evidenceRefs = null)
    {
        var sb = new StringBuilder();
        var timestamp = DateTimeOffset.UtcNow.ToString(_options.Message.DateTimeFormat);

        sb.AppendLine($"<b>[{timestamp}] {caseDto.StateString} — {updateSummary}</b>");
        sb.AppendLine($"• <b>What changed:</b> {delta}");
        sb.AppendLine($"• <b>Next action:</b> {nextAction}");

        var evidenceList = evidenceRefs?.ToList();
        if (evidenceList != null && evidenceList.Count > 0)
        {
            sb.AppendLine($"• <b>Evidence:</b> {string.Join(", ", evidenceList)}");
        }
        else
        {
            sb.AppendLine("• <b>Evidence:</b> n/a");
        }

        return sb.ToString();
    }

    /// <inheritdoc />
    public string ComposeApprovalRequestMessage(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        string requestedBy)
    {
        var sb = new StringBuilder();

        sb.AppendLine("<b>APPROVAL REQUIRED — Release workflow</b>");
        sb.AppendLine($"• <b>Policy:</b> Treasury Exec + Compliance Exec (2-person rule)");
        sb.AppendLine($"• <b>Requested by:</b> {requestedBy}");
        sb.AppendLine($"• <b>Action:</b> {approvalDto.ActionName} ({approvalDto.ActionHashShort})");

        var caseUrl = GetCaseUrl(caseDto.Id);
        sb.AppendLine($"• <b>Case:</b> <a href=\"{caseUrl}\">{FormatCaseIdShort(caseDto.Id)}</a>");

        return sb.ToString();
    }

    /// <inheritdoc />
    public string ComposeExecutionMessage(
        TeamsCaseDto caseDto,
        string executorDisplayName,
        bool lickVerified,
        string actionName,
        Guid correlationId)
    {
        var sb = new StringBuilder();

        sb.AppendLine("<b>EXECUTION STARTED — Sentinel action</b>");
        sb.AppendLine($"• <b>Executor:</b> {executorDisplayName}");
        sb.AppendLine($"• <b>LICK:</b> {(lickVerified ? "Verified" : "Rejected")}");
        sb.AppendLine($"• <b>Action:</b> {actionName}");

        if (_options.Message.IncludeCorrelationIds)
        {
            sb.AppendLine($"• <b>Correlation:</b> {correlationId}");
        }

        return sb.ToString();
    }

    /// <inheritdoc />
    public string ComposeResolutionMessage(
        TeamsCaseDto caseDto,
        string finalMilestone,
        string proofRef,
        string closedBy,
        TimeSpan timeToResolve)
    {
        var sb = new StringBuilder();

        sb.AppendLine($"<b>RESOLVED — Funds now {finalMilestone}</b>");
        sb.AppendLine($"• <b>Confirmation:</b> {proofRef}");
        sb.AppendLine($"• <b>Closed by:</b> {closedBy}");
        sb.AppendLine($"• <b>Time-to-resolve:</b> {FormatDuration(timeToResolve)}");

        return sb.ToString();
    }

    /// <inheritdoc />
    public string ComposeErrorMessage(
        TeamsCaseDto caseDto,
        string errorSummary,
        string nextAction)
    {
        var sb = new StringBuilder();
        var timestamp = DateTimeOffset.UtcNow.ToString(_options.Message.DateTimeFormat);

        sb.AppendLine($"<b>[{timestamp}] ERROR — {errorSummary}</b>");
        sb.AppendLine($"• <b>Case:</b> {FormatCaseIdShort(caseDto.Id)}");
        sb.AppendLine($"• <b>Next action:</b> {nextAction}");

        return sb.ToString();
    }

    /// <inheritdoc />
    public string ComposeTraceCompletedMessage(
        TeamsCaseDto caseDto,
        string packUrl,
        string currentMilestone,
        string summary)
    {
        var sb = new StringBuilder();
        var timestamp = DateTimeOffset.UtcNow.ToString(_options.Message.DateTimeFormat);

        sb.AppendLine($"<b>[{timestamp}] TRACE COMPLETED</b>");
        sb.AppendLine($"• <b>Current milestone:</b> {currentMilestone}");
        sb.AppendLine($"• <b>Summary:</b> {RedactSensitiveInfo(summary)}");
        sb.AppendLine($"• <b>Evidence pack:</b> <a href=\"{packUrl}\">Download</a>");

        return sb.ToString();
    }

    /// <inheritdoc />
    public string ComposeEscalationMessage(
        TeamsCaseDto caseDto,
        string targetBank,
        string packUrl,
        string? escalationNote = null)
    {
        var sb = new StringBuilder();
        var timestamp = DateTimeOffset.UtcNow.ToString(_options.Message.DateTimeFormat);

        sb.AppendLine($"<b>[{timestamp}] ESCALATION INITIATED — {targetBank}</b>");
        sb.AppendLine($"• <b>Case:</b> {FormatCaseIdShort(caseDto.Id)}");
        sb.AppendLine($"• <b>Target bank:</b> {targetBank}");
        sb.AppendLine($"• <b>Bank tech pack:</b> <a href=\"{packUrl}\">Download</a>");

        if (!string.IsNullOrEmpty(escalationNote))
        {
            sb.AppendLine($"• <b>Note:</b> {RedactSensitiveInfo(escalationNote)}");
        }

        return sb.ToString();
    }

    /// <inheritdoc />
    public string ComposeApprovalDecisionMessage(
        TeamsCaseDto caseDto,
        TeamsApprovalDecisionDto decisionDto,
        TeamsApprovalDto approvalDto)
    {
        var sb = new StringBuilder();
        var timestamp = decisionDto.Timestamp.ToString(_options.Message.DateTimeFormat);
        var decision = decisionDto.DecisionString;

        sb.AppendLine($"<b>[{timestamp}] APPROVAL {decision}</b>");
        sb.AppendLine($"• <b>Approver:</b> {decisionDto.ActorDisplayName} ({decisionDto.ActorGroup})");
        sb.AppendLine($"• <b>Action:</b> {approvalDto.ActionName}");

        if (!string.IsNullOrEmpty(decisionDto.Reason))
        {
            sb.AppendLine($"• <b>Reason:</b> {RedactSensitiveInfo(decisionDto.Reason)}");
        }

        // Show remaining groups if not complete
        if (!approvalDto.IsComplete)
        {
            var remaining = approvalDto.Decisions
                .Where(d => d.Decision == 0)
                .Select(d => d.ActorGroup)
                .Distinct()
                .ToList();

            if (remaining.Count > 0)
            {
                sb.AppendLine($"• <b>Awaiting:</b> {string.Join(", ", remaining)}");
            }
        }
        else
        {
            sb.AppendLine($"• <b>Status:</b> {approvalDto.StatusString}");
        }

        return sb.ToString();
    }

    /// <inheritdoc />
    public string FormatSeverity(string severity)
    {
        return severity.ToUpperInvariant() switch
        {
            "CRITICAL" or "CRIT" => "SEV:CRITICAL",
            "WARNING" or "WARN" => "SEV:WARN",
            "INFO" or "INFORMATION" => "SEV:INFO",
            _ => $"SEV:{severity.ToUpperInvariant()}"
        };
    }

    /// <inheritdoc />
    public string FormatCaseIdShort(Guid caseId)
    {
        return caseId.ToString("N")[..8].ToUpperInvariant();
    }

    /// <inheritdoc />
    public string FormatAmount(decimal amount, string currency)
    {
        return $"{amount:N2} {currency}";
    }

    /// <inheritdoc />
    public string RedactSensitiveInfo(string input)
    {
        if (string.IsNullOrEmpty(input) || !_options.Message.RedactSensitiveInfo)
        {
            return input;
        }

        var result = input;

        // Redact account numbers (10+ digits)
        result = AccountNumberPattern().Replace(result, match =>
        {
            var value = match.Value;
            if (value.Length > 4)
            {
                return "****" + value[^4..];
            }
            return "****";
        });

        // Redact IBANs
        result = IbanPattern().Replace(result, match =>
        {
            var value = match.Value;
            if (value.Length > 4)
            {
                return value[..4] + "****" + value[^4..];
            }
            return "****";
        });

        // Redact SSN-like patterns
        result = SsnPattern().Replace(result, "***-**-****");

        return result;
    }

    /// <inheritdoc />
    public string FormatAccountLast4(string accountNumber)
    {
        if (string.IsNullOrEmpty(accountNumber))
        {
            return "****";
        }

        var visibleDigits = _options.Message.AccountNumberVisibleDigits;
        if (accountNumber.Length <= visibleDigits)
        {
            return accountNumber;
        }

        return "****" + accountNumber[^visibleDigits..];
    }

    private string GetCaseUrl(Guid caseId)
    {
        if (!_options.Message.IncludeDeepLinks)
        {
            return "#";
        }

        return $"{_options.Message.CaseBaseUrl}/{caseId}";
    }

    private static string FormatDuration(TimeSpan duration)
    {
        if (duration.TotalDays >= 1)
        {
            return $"{duration.TotalDays:F1} days";
        }
        if (duration.TotalHours >= 1)
        {
            return $"{duration.TotalHours:F1} hours";
        }
        if (duration.TotalMinutes >= 1)
        {
            return $"{duration.TotalMinutes:F0} minutes";
        }
        return $"{duration.TotalSeconds:F0} seconds";
    }
}
