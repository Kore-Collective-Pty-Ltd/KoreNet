using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using System.Security.Cryptography;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace Teams.Integration.Module.Services;

/// <summary>
/// Service for sending proactive messages to Teams channels.
/// Used for Sentinel escalations, alerts, and notifications.
/// </summary>
public interface IProactiveMessagingService
{
    Task<ProactiveMessageResult> SendSentinelAlertAsync(
        SentinelAlertDto alert,
        CancellationToken cancellationToken = default);

    Task<ProactiveMessageResult> SendEscalationNotificationAsync(
        EscalationNotificationDto notification,
        CancellationToken cancellationToken = default);

    Task<ProactiveMessageResult> SendCaseUpdateAsync(
        TeamsCaseDto caseDto,
        string updateMessage,
        CancellationToken cancellationToken = default);

    Task<ProactiveMessageResult> SendApprovalRequestAsync(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        CancellationToken cancellationToken = default);

    Task<ProactiveMessageResult> SendExecutionResultAsync(
        TeamsCaseDto caseDto,
        bool success,
        string? errorMessage = null,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Implementation of proactive messaging service.
/// </summary>
public sealed class ProactiveMessagingService : IProactiveMessagingService
{
    private readonly ILogger<ProactiveMessagingService> _logger;
    private readonly TeamsOptions _options;
    private readonly ITeamsClient _teamsClient;
    private readonly ITeamsMessageComposer _messageComposer;
    private readonly IAdaptiveCardFactory _cardFactory;
    private readonly ICardTokenSigner _cardTokenSigner;
    private readonly ITeamsRoutingPolicy _routingPolicy;

    public ProactiveMessagingService(
        ILogger<ProactiveMessagingService> logger,
        IOptions<TeamsOptions> options,
        ITeamsClient teamsClient,
        ITeamsMessageComposer messageComposer,
        IAdaptiveCardFactory cardFactory,
        ICardTokenSigner cardTokenSigner,
        ITeamsRoutingPolicy routingPolicy)
    {
        _logger = logger;
        _options = options.Value;
        _teamsClient = teamsClient;
        _messageComposer = messageComposer;
        _cardFactory = cardFactory;
        _cardTokenSigner = cardTokenSigner;
        _routingPolicy = routingPolicy;
    }

    /// <inheritdoc />
    public async Task<ProactiveMessageResult> SendSentinelAlertAsync(
        SentinelAlertDto alert,
        CancellationToken cancellationToken = default)
    {
        var correlationId = alert.CorrelationId != Guid.Empty ? alert.CorrelationId : GenerateSecureGuid();
        
        _logger.LogInformation(
            "Sending Sentinel alert for tier {Tier}, KoreId {KoreId}, correlation: {CorrelationId}",
            alert.EscalationTier, alert.KoreId, correlationId);

        try
        {
            var teamId = _options.Graph.TeamId;
            var channelId = GetChannelForSeverity(alert.Severity);

            var message = ComposeSentinelAlertMessage(alert);
            var importance = alert.Severity >= 3 ? "high" : "normal";

            var result = await _teamsClient.PostMessageAsync(
                teamId,
                channelId,
                message,
                importance,
                cancellationToken);

            if (!result.Success)
            {
                _logger.LogError("Failed to send Sentinel alert: {Error}", result.Error);
                return new ProactiveMessageResult
                {
                    Success = false,
                    Error = result.Error,
                    CorrelationId = correlationId
                };
            }

            _logger.LogInformation(
                "Sentinel alert sent successfully, messageId: {MessageId}, correlation: {CorrelationId}",
                result.MessageId, correlationId);

            return new ProactiveMessageResult
            {
                Success = true,
                MessageId = result.MessageId,
                ThreadId = result.ThreadId,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending Sentinel alert, correlation: {CorrelationId}", correlationId);
            return new ProactiveMessageResult
            {
                Success = false,
                Error = ex.Message,
                CorrelationId = correlationId
            };
        }
    }

    /// <inheritdoc />
    public async Task<ProactiveMessageResult> SendEscalationNotificationAsync(
        EscalationNotificationDto notification,
        CancellationToken cancellationToken = default)
    {
        var correlationId = notification.CorrelationId != Guid.Empty ? notification.CorrelationId : GenerateSecureGuid();
        
        _logger.LogInformation(
            "Sending escalation notification for case {CaseId}, bank {Bank}, correlation: {CorrelationId}",
            notification.CaseId, notification.Bank, correlationId);

        try
        {
            var teamId = _options.Graph.TeamId;
            var routingResult = _routingPolicy.GetRoutingForBankEscalation(notification.Bank);
            var channelId = routingResult.ChannelId;

            var message = ComposeEscalationMessage(notification);

            var result = await _teamsClient.PostMessageAsync(
                teamId,
                channelId,
                message,
                "high",
                cancellationToken);

            if (!result.Success)
            {
                _logger.LogError("Failed to send escalation notification: {Error}", result.Error);
                return new ProactiveMessageResult
                {
                    Success = false,
                    Error = result.Error,
                    CorrelationId = correlationId
                };
            }

            _logger.LogInformation(
                "Escalation notification sent successfully, messageId: {MessageId}, correlation: {CorrelationId}",
                result.MessageId, correlationId);

            return new ProactiveMessageResult
            {
                Success = true,
                MessageId = result.MessageId,
                ThreadId = result.ThreadId,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending escalation notification, correlation: {CorrelationId}", correlationId);
            return new ProactiveMessageResult
            {
                Success = false,
                Error = ex.Message,
                CorrelationId = correlationId
            };
        }
    }

    /// <inheritdoc />
    public async Task<ProactiveMessageResult> SendCaseUpdateAsync(
        TeamsCaseDto caseDto,
        string updateMessage,
        CancellationToken cancellationToken = default)
    {
        var correlationId = GenerateSecureGuid();
        
        _logger.LogInformation(
            "Sending case update for case {CaseId}, correlation: {CorrelationId}",
            caseDto.Id, correlationId);

        try
        {
            if (string.IsNullOrEmpty(caseDto.TeamsMessageId))
            {
                _logger.LogWarning("Case {CaseId} has no Teams message ID, cannot send update", caseDto.Id);
                return new ProactiveMessageResult
                {
                    Success = false,
                    Error = "Case has no Teams message ID",
                    CorrelationId = correlationId
                };
            }

            var teamId = caseDto.TeamsTeamId ?? _options.Graph.TeamId;
            var channelId = caseDto.TeamsChannelId ?? _options.ChannelRouting.OpsChannelId;

            var formattedMessage = $"[{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss}] {updateMessage}";

            var result = await _teamsClient.ReplyToThreadAsync(
                teamId,
                channelId,
                caseDto.TeamsMessageId,
                formattedMessage,
                cancellationToken);

            if (!result.Success)
            {
                _logger.LogError("Failed to send case update: {Error}", result.Error);
                return new ProactiveMessageResult
                {
                    Success = false,
                    Error = result.Error,
                    CorrelationId = correlationId
                };
            }

            return new ProactiveMessageResult
            {
                Success = true,
                MessageId = result.MessageId,
                ThreadId = caseDto.TeamsMessageId,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending case update, correlation: {CorrelationId}", correlationId);
            return new ProactiveMessageResult
            {
                Success = false,
                Error = ex.Message,
                CorrelationId = correlationId
            };
        }
    }

    /// <inheritdoc />
    public async Task<ProactiveMessageResult> SendApprovalRequestAsync(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        CancellationToken cancellationToken = default)
    {
        var correlationId = GenerateSecureGuid();
        
        _logger.LogInformation(
            "Sending approval request for case {CaseId}, approval {ApprovalId}, correlation: {CorrelationId}",
            caseDto.Id, approvalDto.Id, correlationId);

        try
        {
            var teamId = caseDto.TeamsTeamId ?? _options.Graph.TeamId;
            var channelId = _options.ChannelRouting.TreasuryChannelId;

            var cardToken = await _cardTokenSigner.GenerateTokenAsync(
                caseDto.Id,
                "approval",
                correlationId);

            var adaptiveCard = _cardFactory.CreateApprovalCard(caseDto, approvalDto, cardToken, correlationId);
            var fallbackText = $"Approval required for case {caseDto.Id} - {approvalDto.ActionName}";

            var result = await _teamsClient.PostAdaptiveCardAsync(
                teamId,
                channelId,
                adaptiveCard,
                fallbackText,
                cancellationToken);

            if (!result.Success)
            {
                _logger.LogError("Failed to send approval request: {Error}", result.Error);
                return new ProactiveMessageResult
                {
                    Success = false,
                    Error = result.Error,
                    CorrelationId = correlationId
                };
            }

            _logger.LogInformation(
                "Approval request sent successfully, messageId: {MessageId}, correlation: {CorrelationId}",
                result.MessageId, correlationId);

            return new ProactiveMessageResult
            {
                Success = true,
                MessageId = result.MessageId,
                ThreadId = result.ThreadId,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending approval request, correlation: {CorrelationId}", correlationId);
            return new ProactiveMessageResult
            {
                Success = false,
                Error = ex.Message,
                CorrelationId = correlationId
            };
        }
    }

    /// <inheritdoc />
    public async Task<ProactiveMessageResult> SendExecutionResultAsync(
        TeamsCaseDto caseDto,
        bool success,
        string? errorMessage = null,
        CancellationToken cancellationToken = default)
    {
        var correlationId = GenerateSecureGuid();
        
        _logger.LogInformation(
            "Sending execution result for case {CaseId}, success: {Success}, correlation: {CorrelationId}",
            caseDto.Id, success, correlationId);

        try
        {
            if (string.IsNullOrEmpty(caseDto.TeamsMessageId))
            {
                return new ProactiveMessageResult
                {
                    Success = false,
                    Error = "Case has no Teams message ID",
                    CorrelationId = correlationId
                };
            }

            var teamId = caseDto.TeamsTeamId ?? _options.Graph.TeamId;
            var channelId = caseDto.TeamsChannelId ?? _options.ChannelRouting.OpsChannelId;

            var message = success
                ? $"[{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss}] EXECUTION COMPLETED - Case {caseDto.Id} executed successfully"
                : $"[{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss}] EXECUTION FAILED - Case {caseDto.Id}: {errorMessage}";

            var result = await _teamsClient.ReplyToThreadAsync(
                teamId,
                channelId,
                caseDto.TeamsMessageId,
                message,
                cancellationToken);

            return new ProactiveMessageResult
            {
                Success = result.Success,
                MessageId = result.MessageId,
                ThreadId = caseDto.TeamsMessageId,
                Error = result.Error,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending execution result, correlation: {CorrelationId}", correlationId);
            return new ProactiveMessageResult
            {
                Success = false,
                Error = ex.Message,
                CorrelationId = correlationId
            };
        }
    }

    private static Guid GenerateSecureGuid()
    {
        using var rng = RandomNumberGenerator.Create();
        var bytes = new byte[16];
        rng.GetBytes(bytes);
        return new Guid(bytes);
    }

    private string GetChannelForSeverity(int severity)
    {
        return severity switch
        {
            >= 4 => _options.ChannelRouting.ComplianceChannelId,
            >= 3 => _options.ChannelRouting.TreasuryChannelId,
            _ => _options.ChannelRouting.OpsChannelId
        };
    }

    private string ComposeSentinelAlertMessage(SentinelAlertDto alert)
    {
        var tierName = alert.EscalationTier switch
        {
            0 => "OBSERVATION",
            1 => "TECHNICAL_NUDGE",
            2 => "OPERATIONS_ESCALATION",
            3 => "COMPLIANCE_NOTICE",
            4 => "EXECUTIVE_NOTICE",
            5 => "REGULATORY_READINESS",
            _ => $"TIER_{alert.EscalationTier}"
        };

        return $"""
            <b>Sentinel Alert - {tierName}</b>
            
            <b>KoreId:</b> {alert.KoreId}
            <b>UETR:</b> {alert.Uetr?.ToString() ?? "N/A"}
            <b>Bank:</b> {alert.Bank}
            <b>Amount:</b> {alert.Amount:N2} {alert.Currency}
            <b>State:</b> {alert.TransactionState}
            <b>Blocker:</b> {alert.BlockerType}
            
            <b>Summary:</b> {alert.Summary}
            
            <b>Next Action:</b> {alert.NextAction}
            
            <i>Correlation: {alert.CorrelationId}</i>
            """;
    }

    private string ComposeEscalationMessage(EscalationNotificationDto notification)
    {
        return $"""
            <b>Bank Escalation - {notification.Bank}</b>
            
            <b>Case ID:</b> {notification.CaseId}
            <b>KoreId:</b> {notification.KoreId}
            <b>UETR:</b> {notification.Uetr?.ToString() ?? "N/A"}
            <b>TRN:</b> {notification.Trn ?? "N/A"}
            <b>Amount:</b> {notification.Amount:N2} {notification.Currency}
            
            <b>Escalation Tier:</b> {notification.EscalationTier}
            <b>SLA Deadline:</b> {notification.SlaDeadline:yyyy-MM-dd HH:mm:ss} UTC
            
            <b>Summary:</b> {notification.Summary}
            
            <b>Required Action:</b> {notification.RequiredAction}
            
            <i>Correlation: {notification.CorrelationId}</i>
            """;
    }
}

/// <summary>
/// Result of a proactive message operation.
/// </summary>
public class ProactiveMessageResult
{
    public bool Success { get; set; }
    public string? MessageId { get; set; }
    public string? ThreadId { get; set; }
    public string? Error { get; set; }
    public Guid CorrelationId { get; set; }
}

/// <summary>
/// DTO for Sentinel alerts.
/// </summary>
public class SentinelAlertDto
{
    public Guid KoreId { get; set; }
    public Guid? Uetr { get; set; }
    public string Bank { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string TransactionState { get; set; } = string.Empty;
    public string BlockerType { get; set; } = string.Empty;
    public int EscalationTier { get; set; }
    public int Severity { get; set; }
    public string Summary { get; set; } = string.Empty;
    public string NextAction { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
}

/// <summary>
/// DTO for escalation notifications.
/// </summary>
public class EscalationNotificationDto
{
    public Guid CaseId { get; set; }
    public Guid KoreId { get; set; }
    public Guid? Uetr { get; set; }
    public string? Trn { get; set; }
    public string Bank { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public int EscalationTier { get; set; }
    public DateTime SlaDeadline { get; set; }
    public string Summary { get; set; } = string.Empty;
    public string RequiredAction { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
}
