using Grpc.Core;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using Teams.Integration.Module.Services;

namespace Teams.Integration.Module.Grpc;

/// <summary>
/// gRPC service for Teams integration.
/// Provides internal module communication for sending Teams messages and managing cases.
/// </summary>
public class TeamsGrpcService
{
    private readonly ILogger<TeamsGrpcService> _logger;
    private readonly ICaseService _caseService;
    private readonly IApprovalService _approvalService;
    private readonly IProactiveMessagingService _proactiveMessaging;
    private readonly ITeamsClient _teamsClient;
    private readonly IAuditWriter _auditWriter;

    public TeamsGrpcService(
        ILogger<TeamsGrpcService> logger,
        ICaseService caseService,
        IApprovalService approvalService,
        IProactiveMessagingService proactiveMessaging,
        ITeamsClient teamsClient,
        IAuditWriter auditWriter)
    {
        _logger = logger;
        _caseService = caseService;
        _approvalService = approvalService;
        _proactiveMessaging = proactiveMessaging;
        _teamsClient = teamsClient;
        _auditWriter = auditWriter;
    }

    /// <summary>
    /// Sends a Sentinel alert to the appropriate Teams channel.
    /// </summary>
    public async Task<SendAlertResponse> SendSentinelAlertAsync(
        SendAlertRequest request,
        CancellationToken cancellationToken = default)
    {
        var correlationId = request.CorrelationId != Guid.Empty ? request.CorrelationId : GenerateSecureGuid();
        
        _logger.LogInformation(
            "gRPC: SendSentinelAlert for KoreId {KoreId}, tier {Tier}, correlation: {CorrelationId}",
            request.KoreId, request.EscalationTier, correlationId);

        try
        {
            var alert = new SentinelAlertDto
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Bank = request.Bank,
                Amount = request.Amount,
                Currency = request.Currency,
                TransactionState = request.TransactionState,
                BlockerType = request.BlockerType,
                EscalationTier = request.EscalationTier,
                Severity = request.Severity,
                Summary = request.Summary,
                NextAction = request.NextAction,
                CorrelationId = correlationId
            };

            var result = await _proactiveMessaging.SendSentinelAlertAsync(alert, cancellationToken);

            return new SendAlertResponse
            {
                Success = result.Success,
                MessageId = result.MessageId ?? string.Empty,
                ThreadId = result.ThreadId ?? string.Empty,
                Error = result.Error ?? string.Empty,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: Error sending Sentinel alert, correlation: {CorrelationId}", correlationId);
            return new SendAlertResponse
            {
                Success = false,
                Error = ex.Message,
                CorrelationId = correlationId
            };
        }
    }

    /// <summary>
    /// Creates or updates a Teams case from a KoreNet event.
    /// </summary>
    public async Task<ProcessEventResponse> ProcessEventAsync(
        ProcessEventRequest request,
        CancellationToken cancellationToken = default)
    {
        var correlationId = request.CorrelationId != Guid.Empty ? request.CorrelationId : GenerateSecureGuid();
        
        _logger.LogInformation(
            "gRPC: ProcessEvent {EventType} for KoreId {KoreId}, correlation: {CorrelationId}",
            request.EventType, request.KoreId, correlationId);

        try
        {
            var severityString = request.Severity switch
            {
                >= 4 => "CRITICAL",
                >= 3 => "WARN",
                _ => "INFO"
            };
            
            var eventDto = new KoreNetEventDto
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Trn = request.Trn,
                Bank = request.Bank,
                EventType = request.EventType,
                Severity = severityString,
                Amount = request.Amount,
                Currency = request.Currency,
                HumanSummary = request.HumanSummary,
                NextAction = request.NextAction,
                CurrentMilestone = request.CurrentMilestone,
                CorrelationId = correlationId
            };

            var caseDto = await _caseService.FindOrCreateCaseAsync(eventDto);

            await _auditWriter.WriteSystemActionAsync(
                $"GRPC_EVENT_{request.EventType}",
                new { KoreId = request.KoreId, CaseId = caseDto.Id },
                correlationId,
                true);

            return new ProcessEventResponse
            {
                Success = true,
                CaseId = caseDto.Id,
                State = caseDto.State,
                StateString = caseDto.StateString,
                TeamsMessageId = caseDto.TeamsMessageId ?? string.Empty,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: Error processing event, correlation: {CorrelationId}", correlationId);
            return new ProcessEventResponse
            {
                Success = false,
                Error = ex.Message,
                CorrelationId = correlationId
            };
        }
    }

    /// <summary>
    /// Gets case details by ID.
    /// </summary>
    public async Task<GetCaseResponse> GetCaseAsync(
        GetCaseRequest request,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("gRPC: GetCase {CaseId}", request.CaseId);

        try
        {
            var caseDto = await _caseService.GetCaseAsync(request.CaseId);
            if (caseDto == null)
            {
                return new GetCaseResponse
                {
                    Success = false,
                    Error = "Case not found"
                };
            }

            return new GetCaseResponse
            {
                Success = true,
                CaseId = caseDto.Id,
                KoreId = caseDto.KoreId,
                Uetr = caseDto.Uetr,
                Trn = caseDto.Trn ?? string.Empty,
                Bank = caseDto.Bank,
                State = caseDto.State,
                StateString = caseDto.StateString,
                CurrentMilestone = caseDto.CurrentMilestone ?? string.Empty,
                Amount = caseDto.Amount,
                Currency = caseDto.Currency,
                HumanSummary = caseDto.HumanSummary ?? string.Empty,
                NextAction = caseDto.NextAction ?? string.Empty,
                TeamsMessageId = caseDto.TeamsMessageId ?? string.Empty,
                TeamsWebUrl = caseDto.TeamsWebUrl ?? string.Empty
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: Error getting case {CaseId}", request.CaseId);
            return new GetCaseResponse
            {
                Success = false,
                Error = ex.Message
            };
        }
    }

    /// <summary>
    /// Sends a case update message to the Teams thread.
    /// </summary>
    public async Task<SendUpdateResponse> SendCaseUpdateAsync(
        SendUpdateRequest request,
        CancellationToken cancellationToken = default)
    {
        var correlationId = request.CorrelationId != Guid.Empty ? request.CorrelationId : GenerateSecureGuid();
        
        _logger.LogInformation(
            "gRPC: SendCaseUpdate for case {CaseId}, correlation: {CorrelationId}",
            request.CaseId, correlationId);

        try
        {
            var caseDto = await _caseService.GetCaseAsync(request.CaseId);
            if (caseDto == null)
            {
                return new SendUpdateResponse
                {
                    Success = false,
                    Error = "Case not found",
                    CorrelationId = correlationId
                };
            }

            var result = await _proactiveMessaging.SendCaseUpdateAsync(
                caseDto,
                request.Message,
                cancellationToken);

            return new SendUpdateResponse
            {
                Success = result.Success,
                MessageId = result.MessageId ?? string.Empty,
                Error = result.Error ?? string.Empty,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: Error sending case update, correlation: {CorrelationId}", correlationId);
            return new SendUpdateResponse
            {
                Success = false,
                Error = ex.Message,
                CorrelationId = correlationId
            };
        }
    }

    /// <summary>
    /// Requests approval for a case action.
    /// </summary>
    public async Task<RequestApprovalResponse> RequestApprovalAsync(
        RequestApprovalRequest request,
        CancellationToken cancellationToken = default)
    {
        var correlationId = request.CorrelationId != Guid.Empty ? request.CorrelationId : GenerateSecureGuid();
        
        _logger.LogInformation(
            "gRPC: RequestApproval for case {CaseId}, action {ActionName}, correlation: {CorrelationId}",
            request.CaseId, request.ActionName, correlationId);

        try
        {
            var caseDto = await _caseService.GetCaseAsync(request.CaseId);
            if (caseDto == null)
            {
                return new RequestApprovalResponse
                {
                    Success = false,
                    Error = "Case not found",
                    CorrelationId = correlationId
                };
            }

            var approvalDto = await _approvalService.CreateApprovalAsync(
                request.CaseId,
                request.ActionName,
                "system",
                "TeamsGrpcService",
                correlationId,
                cancellationToken);

            var result = await _proactiveMessaging.SendApprovalRequestAsync(
                caseDto,
                approvalDto,
                cancellationToken);

            return new RequestApprovalResponse
            {
                Success = result.Success,
                ApprovalId = approvalDto.Id,
                MessageId = result.MessageId ?? string.Empty,
                Error = result.Error ?? string.Empty,
                CorrelationId = correlationId
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: Error requesting approval, correlation: {CorrelationId}", correlationId);
            return new RequestApprovalResponse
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

    /// <summary>
    /// Checks the health of the Teams integration service.
    /// </summary>
    public async Task<HealthCheckResponse> CheckHealthAsync(CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("gRPC: HealthCheck");

        try
        {
            var teamsHealthy = await _teamsClient.IsHealthyAsync(cancellationToken);

            return new HealthCheckResponse
            {
                Healthy = teamsHealthy,
                TeamsClientHealthy = teamsHealthy,
                Timestamp = DateTime.UtcNow
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: Error checking health");
            return new HealthCheckResponse
            {
                Healthy = false,
                TeamsClientHealthy = false,
                Error = ex.Message,
                Timestamp = DateTime.UtcNow
            };
        }
    }
}

#region Request/Response DTOs

public class SendAlertRequest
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

public class SendAlertResponse
{
    public bool Success { get; set; }
    public string MessageId { get; set; } = string.Empty;
    public string ThreadId { get; set; } = string.Empty;
    public string Error { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
}

public class ProcessEventRequest
{
    public Guid KoreId { get; set; }
    public Guid? Uetr { get; set; }
    public string? Trn { get; set; }
    public string Bank { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public int Severity { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string HumanSummary { get; set; } = string.Empty;
    public string NextAction { get; set; } = string.Empty;
    public string CurrentMilestone { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
}

public class ProcessEventResponse
{
    public bool Success { get; set; }
    public Guid CaseId { get; set; }
    public int State { get; set; }
    public string StateString { get; set; } = string.Empty;
    public string TeamsMessageId { get; set; } = string.Empty;
    public string Error { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
}

public class GetCaseRequest
{
    public Guid CaseId { get; set; }
}

public class GetCaseResponse
{
    public bool Success { get; set; }
    public Guid CaseId { get; set; }
    public Guid KoreId { get; set; }
    public Guid? Uetr { get; set; }
    public string Trn { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public int State { get; set; }
    public string StateString { get; set; } = string.Empty;
    public string CurrentMilestone { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string HumanSummary { get; set; } = string.Empty;
    public string NextAction { get; set; } = string.Empty;
    public string TeamsMessageId { get; set; } = string.Empty;
    public string TeamsWebUrl { get; set; } = string.Empty;
    public string Error { get; set; } = string.Empty;
}

public class SendUpdateRequest
{
    public Guid CaseId { get; set; }
    public string Message { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
}

public class SendUpdateResponse
{
    public bool Success { get; set; }
    public string MessageId { get; set; } = string.Empty;
    public string Error { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
}

public class RequestApprovalRequest
{
    public Guid CaseId { get; set; }
    public string ActionName { get; set; } = string.Empty;
    public string ActionHash { get; set; } = string.Empty;
    public int RequiredApprovers { get; set; } = 2;
    public Guid CorrelationId { get; set; }
}

public class RequestApprovalResponse
{
    public bool Success { get; set; }
    public Guid ApprovalId { get; set; }
    public string MessageId { get; set; } = string.Empty;
    public string Error { get; set; } = string.Empty;
    public Guid CorrelationId { get; set; }
}

public class HealthCheckResponse
{
    public bool Healthy { get; set; }
    public bool TeamsClientHealthy { get; set; }
    public string Error { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
}

#endregion
