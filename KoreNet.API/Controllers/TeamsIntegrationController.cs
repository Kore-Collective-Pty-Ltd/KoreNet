using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using System.Security.Cryptography;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// Controller for Microsoft Teams integration endpoints.
/// Handles events, bot messages, actions, and commands.
/// </summary>
[ApiController]
[Route("integrations/teams")]
[Authorize]
public class TeamsIntegrationController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<TeamsIntegrationController> _logger;
    private readonly ICaseService _caseService;
    private readonly IApprovalService _approvalService;
    private readonly IEscalationPackService _escalationPackService;
    private readonly IAuditWriter _auditWriter;
    private readonly ICardTokenSigner _cardTokenSigner;
    private readonly IRbacEvaluator _rbacEvaluator;
    private readonly ILickSignatureVerifier _lickSignatureVerifier;
    private readonly ITeamsClient _teamsClient;
    private readonly ITeamsMessageComposer _messageComposer;
    private readonly IAdaptiveCardFactory _cardFactory;
    private readonly ICaseStateMachine _stateMachine;
    private readonly IConfiguration _configuration;

    public TeamsIntegrationController(
        ILogger<TeamsIntegrationController> logger,
        ICaseService caseService,
        IApprovalService approvalService,
        IEscalationPackService escalationPackService,
        IAuditWriter auditWriter,
        ICardTokenSigner cardTokenSigner,
        IRbacEvaluator rbacEvaluator,
        ILickSignatureVerifier lickSignatureVerifier,
        ITeamsClient teamsClient,
        ITeamsMessageComposer messageComposer,
        IAdaptiveCardFactory cardFactory,
        ICaseStateMachine stateMachine,
        IConfiguration configuration,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _caseService = caseService;
        _approvalService = approvalService;
        _escalationPackService = escalationPackService;
        _auditWriter = auditWriter;
        _cardTokenSigner = cardTokenSigner;
        _rbacEvaluator = rbacEvaluator;
        _lickSignatureVerifier = lickSignatureVerifier;
        _teamsClient = teamsClient;
        _messageComposer = messageComposer;
        _cardFactory = cardFactory;
        _stateMachine = stateMachine;
        _configuration = configuration;
    }
    /// <summary>
    /// Receives KoreNet events and creates/updates Teams cases.
    /// </summary>
    [HttpPost("events")]
    public async Task<IActionResult> ProcessEvent([FromBody] KoreNetEventDto eventDto)
    {
        var correlationId = eventDto.CorrelationId != Guid.Empty ? eventDto.CorrelationId : Guid.NewGuid();
        _logger.LogInformation("Processing Teams event {EventType} for KoreId {KoreId}, correlation {CorrelationId}",
            eventDto.EventType, eventDto.KoreId, correlationId);

        try
        {
            // Find or create case
            var caseDto = await _caseService.FindOrCreateCaseAsync(eventDto);

            // Compute next state based on event
            var nextState = _stateMachine.ComputeNextState(caseDto.State, eventDto.EventType);
            if (nextState != caseDto.State)
            {
                caseDto = await _caseService.UpdateCaseStateAsync(
                    caseDto.Id,
                    nextState,
                    eventDto.HumanSummary,
                    eventDto.NextAction);
            }

            await _auditWriter.WriteCaseActionAsync(
                caseDto.Id,
                "SYSTEM",
                "System",
                "SYSTEM",
                $"EVENT_{eventDto.EventType}",
                eventDto,
                correlationId,
                true);

            return Ok(new
            {
                success = true,
                caseId = caseDto.Id,
                state = caseDto.StateString,
                teamsMessageId = caseDto.TeamsMessageId,
                correlationId
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Teams event {EventType}", eventDto.EventType);
            throw;
        }
    }
    /// <summary>
    /// Receives bot messages from Teams.
    /// </summary>
    [HttpPost("bot/messages")]
    public async Task<IActionResult> ProcessBotMessage([FromBody] TeamsBotMessageDto message)
    {
        var correlationId = Guid.NewGuid();
        _logger.LogInformation("Processing bot message from {Actor}, correlation {CorrelationId}",
            message.ActorDisplayName, correlationId);

        try
        {
            if (string.IsNullOrWhiteSpace(message.Text) && message.Attachments.Count > 0)
            {
                return Ok(new
                {
                    success = true,
                    message = "Attachment-only message received",
                    attachmentCount = message.Attachments.Count
                });
            }

            // Parse command from message text
            var command = ParseCommand(message.Text);
            if (command == null)
            {
                return Ok(new { success = true, message = "Message received but no command detected" });
            }

            // Route to appropriate handler
            return command.Name.ToUpperInvariant() switch
            {
                "TRACE" => await HandleTraceCommand(command, message, correlationId),
                "ESCALATE" => await HandleEscalateCommand(command, message, correlationId),
                "RELEASE" => await HandleReleaseCommand(command, message, correlationId),
                "CASE" => await HandleCaseCommand(command, message, correlationId),
                _ => Ok(new { success = false, error = $"Unknown command: {command.Name}" })
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing bot message");
            throw;
        }
    }
    /// <summary>
    /// Approves an action for a case.
    /// </summary>
    [HttpPost("actions/approve")]
    public async Task<IActionResult> ApproveAction([FromBody] TeamsApprovalActionDto action)
    {
        var correlationId = action.CorrelationId != Guid.Empty ? action.CorrelationId : Guid.NewGuid();
        _logger.LogInformation("Processing approval for case {CaseId}, approval {ApprovalId}, correlation {CorrelationId}",
            action.CaseId, action.ApprovalId, correlationId);

        try
        {
            // Validate card token
            var tokenValidation = await _cardTokenSigner.ValidateTokenAsync(action.CardToken);
            if (!tokenValidation.IsValid)
            {
                await _auditWriter.WriteCardActionAsync(
                    action.CaseId,
                    action.ActorAadId,
                    action.ActorDisplayName,
                    "approve",
                    action.CardToken,
                    false,
                    correlationId,
                    false,
                    tokenValidation.Error);

                return BadRequest(new { success = false, error = tokenValidation.Error, correlationId });
            }

            // Validate RBAC
            var rbacResult = await _rbacEvaluator.EvaluateAsync(
                action.ActorAadId,
                action.ActorGroups,
                "APPROVER_TREASURY",
                "approve");

            if (!rbacResult.IsAuthorized && !await _rbacEvaluator.EvaluateAsync(
                action.ActorAadId,
                action.ActorGroups,
                "APPROVER_COMPLIANCE",
                "approve").ContinueWith(t => t.Result.IsAuthorized))
            {
                await _auditWriter.WriteRbacActionAsync(
                    action.ActorAadId,
                    action.ActorDisplayName,
                    "APPROVER_TREASURY or APPROVER_COMPLIANCE",
                    false,
                    "actions/approve",
                    correlationId);

                return Forbid();
            }

            // Determine actor group
            var actorGroup = rbacResult.IsAuthorized ? rbacResult.MatchedRole : "APPROVER_COMPLIANCE";

            // Record decision
            var decision = await _approvalService.RecordDecisionAsync(
                action.ApprovalId,
                action.ActorAadId,
                action.ActorDisplayName,
                actorGroup,
                1, // APPROVE
                action.Reason,
                HttpContext.RequestAborted);

            // Get updated approval status
            var approval = await _approvalService.GetApprovalAsync(action.ApprovalId);

            await _auditWriter.WriteApprovalActionAsync(
                action.CaseId,
                action.ApprovalId,
                action.ActorAadId,
                action.ActorDisplayName,
                actorGroup,
                "APPROVE",
                1,
                action.Reason,
                correlationId,
                true);

            // Post update to Teams thread
            var caseDto = await _caseService.GetCaseAsync(action.CaseId);
            if (caseDto != null && !string.IsNullOrEmpty(caseDto.TeamsMessageId))
            {
                var updateMessage = $"[{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss}] APPROVAL - {action.ActorDisplayName} ({actorGroup}) approved. Status: {approval?.StatusString}";
                await _teamsClient.ReplyToThreadAsync(
                    caseDto.TeamsTeamId,
                    caseDto.TeamsChannelId,
                    caseDto.TeamsMessageId,
                    updateMessage);
            }

            return Ok(new
            {
                success = true,
                approvalId = action.ApprovalId,
                decision = "APPROVE",
                actorGroup,
                approvalStatus = approval?.StatusString,
                isFullyApproved = approval?.Status == 1,
                correlationId
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing approval for case {CaseId}", action.CaseId);
            throw;
        }
    }
    /// <summary>
    /// Rejects an action for a case.
    /// </summary>
    [HttpPost("actions/reject")]
    public async Task<IActionResult> RejectAction([FromBody] TeamsApprovalActionDto action)
    {
        var correlationId = action.CorrelationId != Guid.Empty ? action.CorrelationId : Guid.NewGuid();
        _logger.LogInformation("Processing rejection for case {CaseId}, approval {ApprovalId}, correlation {CorrelationId}",
            action.CaseId, action.ApprovalId, correlationId);

        try
        {
            // Validate card token
            var tokenValidation = await _cardTokenSigner.ValidateTokenAsync(action.CardToken);
            if (!tokenValidation.IsValid)
            {
                return BadRequest(new { success = false, error = tokenValidation.Error, correlationId });
            }

            // Validate RBAC
            var rbacResult = await _rbacEvaluator.EvaluateAsync(
                action.ActorAadId,
                action.ActorGroups,
                "APPROVER_TREASURY",
                "reject");

            if (!rbacResult.IsAuthorized && !await _rbacEvaluator.EvaluateAsync(
                action.ActorAadId,
                action.ActorGroups,
                "APPROVER_COMPLIANCE",
                "reject").ContinueWith(t => t.Result.IsAuthorized))
            {
                return Forbid();
            }

            var actorGroup = rbacResult.IsAuthorized ? rbacResult.MatchedRole : "APPROVER_COMPLIANCE";

            // Record decision
            var decision = await _approvalService.RecordDecisionAsync(
                action.ApprovalId,
                action.ActorAadId,
                action.ActorDisplayName,
                actorGroup,
                2, // REJECT
                action.Reason,
                HttpContext.RequestAborted);

            var approval = await _approvalService.GetApprovalAsync(action.ApprovalId);

            await _auditWriter.WriteApprovalActionAsync(
                action.CaseId,
                action.ApprovalId,
                action.ActorAadId,
                action.ActorDisplayName,
                actorGroup,
                "REJECT",
                2,
                action.Reason,
                correlationId,
                true);

            // Update case state to REJECTED
            await _caseService.UpdateCaseStateAsync(
                action.CaseId,
                6, // REJECTED
                $"Rejected by {action.ActorDisplayName}: {action.Reason}",
                "Case closed - rejected");

            return Ok(new
            {
                success = true,
                approvalId = action.ApprovalId,
                decision = "REJECT",
                actorGroup,
                approvalStatus = approval?.StatusString,
                correlationId
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing rejection for case {CaseId}", action.CaseId);
            throw;
        }
    }
    /// <summary>
    /// Executes a Sentinel action after approval and LICK verification.
    /// </summary>
    [HttpPost("actions/execute")]
    public async Task<IActionResult> ExecuteAction([FromBody] TeamsExecuteActionDto action)
    {
        var correlationId = action.CorrelationId != Guid.Empty ? action.CorrelationId : Guid.NewGuid();
        _logger.LogInformation("Processing execution for case {CaseId}, correlation {CorrelationId}",
            action.CaseId, correlationId);

        try
        {
            // Validate card token
            var tokenValidation = await _cardTokenSigner.ValidateTokenAsync(action.CardToken);
            if (!tokenValidation.IsValid)
            {
                return BadRequest(new { success = false, error = tokenValidation.Error, correlationId });
            }

            // Validate RBAC - must be SENTINEL_EXECUTOR
            var rbacResult = await _rbacEvaluator.EvaluateAsync(
                action.ActorAadId,
                action.ActorGroups,
                "SENTINEL_EXECUTOR",
                "execute");

            if (!rbacResult.IsAuthorized)
            {
                await _auditWriter.WriteRbacActionAsync(
                    action.ActorAadId,
                    action.ActorDisplayName,
                    "SENTINEL_EXECUTOR",
                    false,
                    "actions/execute",
                    correlationId);

                return Forbid();
            }

            // Check approval status
            var approval = await _approvalService.GetApprovalByCaseAsync(action.CaseId);
            if (approval == null || approval.Status != 1) // Not APPROVED
            {
                return BadRequest(new
                {
                    success = false,
                    error = "Execution requires dual approval. Current status: " + (approval?.StatusString ?? "No approval found"),
                    correlationId
                });
            }

            // Verify LICK signature
            var lickResult = await _lickSignatureVerifier.VerifySignatureAsync(
                action.LickSignature,
                action.CaseId,
                action.ActionName,
                action.KoreId,
                action.Uetr,
                DateTimeOffset.UtcNow,
                action.ActorAadId,
                HttpContext.RequestAborted);

            if (!lickResult.IsValid)
            {
                await _auditWriter.WriteExecutionActionAsync(
                    action.CaseId,
                    action.ActorAadId,
                    action.ActorDisplayName,
                    action.ActionName,
                    action.ActionHash,
                    false,
                    lickResult.Error,
                    correlationId,
                    false,
                    "LICK verification failed");

                // Post failure to Teams thread
                var caseDto = await _caseService.GetCaseAsync(action.CaseId);
                if (caseDto != null && !string.IsNullOrEmpty(caseDto.TeamsMessageId))
                {
                    await _teamsClient.ReplyToThreadAsync(
                        caseDto.TeamsTeamId,
                        caseDto.TeamsChannelId,
                        caseDto.TeamsMessageId,
                        $"[{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss}] EXECUTION DENIED - LICK verification failed. Reason: {lickResult.Error}");
                }

                return BadRequest(new
                {
                    success = false,
                    error = "LICK signature verification failed",
                    lickError = lickResult.Error,
                    correlationId
                });
            }

            // Update case state to EXECUTING
            await _caseService.UpdateCaseStateAsync(
                action.CaseId,
                4, // EXECUTING
                $"Execution started by {action.ActorDisplayName}",
                "Sentinel action in progress");

            await _auditWriter.WriteExecutionActionAsync(
                action.CaseId,
                action.ActorAadId,
                action.ActorDisplayName,
                action.ActionName,
                action.ActionHash,
                true,
                null,
                correlationId,
                true);

            // Post execution message to Teams
            var executingCase = await _caseService.GetCaseAsync(action.CaseId);
            if (executingCase != null && !string.IsNullOrEmpty(executingCase.TeamsMessageId))
            {
                var executionMessage = _messageComposer.ComposeExecutionMessage(
                    executingCase,
                    action.ActorDisplayName,
                    true,
                    action.ActionName,
                    correlationId);

                await _teamsClient.ReplyToThreadAsync(
                    executingCase.TeamsTeamId,
                    executingCase.TeamsChannelId,
                    executingCase.TeamsMessageId,
                    executionMessage);
            }

            return Ok(new
            {
                success = true,
                caseId = action.CaseId,
                state = "EXECUTING",
                executor = action.ActorDisplayName,
                lickVerified = true,
                correlationId
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing execution for case {CaseId}", action.CaseId);
            throw;
        }
    }
    /// <summary>
    /// Gets an escalation pack for a case.
    /// </summary>
    [HttpGet("packs/{caseId}")]
    public async Task<IActionResult> GetPack(Guid caseId)
    {
        _logger.LogInformation("Getting escalation pack for case {CaseId}", caseId);

        try
        {
            var pack = await _escalationPackService.GetPackByCaseAsync(caseId);
            if (pack == null)
            {
                return NotFound(new { success = false, error = "Pack not found for case" });
            }

            // Record download
            var actorAadId = User.FindFirst("oid")?.Value ?? User.FindFirst("sub")?.Value ?? "unknown";
            await _escalationPackService.RecordDownloadAsync(pack.Id, actorAadId);

            var downloadUrl = await _escalationPackService.GetPackDownloadUrlAsync(pack.Id);

            return Ok(new
            {
                success = true,
                packId = pack.Id,
                caseId = pack.CaseId,
                fileName = pack.FileName,
                fileSizeBytes = pack.FileSizeBytes,
                hashSha256 = pack.HashSha256,
                downloadUrl,
                createdAt = pack.CreatedAt,
                expiresAt = pack.ExpiresAt
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting pack for case {CaseId}", caseId);
            throw;
        }
    }
    /// <summary>
    /// Gets case details.
    /// </summary>
    [HttpGet("cases/{caseId}")]
    public async Task<IActionResult> GetCase(Guid caseId)
    {
        _logger.LogInformation("Getting case {CaseId}", caseId);

        try
        {
            var caseDto = await _caseService.GetCaseAsync(caseId);
            if (caseDto == null)
            {
                return NotFound(new { success = false, error = "Case not found" });
            }

            return Ok(new
            {
                success = true,
                caseId = caseDto.Id,
                koreId = caseDto.KoreId,
                uetr = caseDto.Uetr,
                trn = caseDto.Trn,
                bank = caseDto.Bank,
                severity = caseDto.Severity,
                state = caseDto.StateString,
                currentMilestone = caseDto.CurrentMilestone,
                amount = caseDto.Amount,
                currency = caseDto.Currency,
                humanSummary = caseDto.HumanSummary,
                nextAction = caseDto.NextAction,
                teamsWebUrl = caseDto.TeamsWebUrl,
                caseUrl = caseDto.CaseUrl,
                packUrl = caseDto.PackUrl,
                createdAt = caseDto.CreatedAt,
                updatedAt = caseDto.UpdatedAt,
                resolvedAt = caseDto.ResolvedAt
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting case {CaseId}", caseId);
            throw;
        }
    }
    /// <summary>
    /// Executes trace command to generate evidence pack.
    /// </summary>
    [HttpPost("commands/trace")]
    public async Task<IActionResult> TraceCommand([FromBody] TeamsTraceCommandDto command)
    {
        var correlationId = command.CorrelationId != Guid.Empty ? command.CorrelationId : Guid.NewGuid();
        _logger.LogInformation("Processing trace command for case {CaseId}, correlation {CorrelationId}",
            command.CaseId, correlationId);

        try
        {
            // Validate card token if provided
            if (!string.IsNullOrEmpty(command.CardToken))
            {
                var tokenValidation = await _cardTokenSigner.ValidateTokenAsync(command.CardToken);
                if (!tokenValidation.IsValid)
                {
                    return BadRequest(new { success = false, error = tokenValidation.Error, correlationId });
                }
            }

            // Validate RBAC - must be OPERATOR or higher
            var rbacResult = await _rbacEvaluator.EvaluateAsync(
                command.ActorAadId,
                command.ActorGroups,
                "OPERATOR",
                "trace");

            if (!rbacResult.IsAuthorized)
            {
                return Forbid();
            }

            // Generate escalation pack
            var pack = await _escalationPackService.GeneratePackAsync(
                command.CaseId,
                command.KoreId,
                command.Uetr,
                command.Trn,
                command.Bank,
                command.ActorAadId,
                command.ActorDisplayName,
                correlationId,
                HttpContext.RequestAborted);

            await _auditWriter.WriteTraceActionAsync(
                command.CaseId,
                command.ActorAadId,
                command.ActorDisplayName,
                command.KoreId,
                command.Uetr,
                command.Trn,
                correlationId,
                true,
                pack.StorageUri);

            // Update case state
            await _caseService.UpdateCaseStateAsync(
                command.CaseId,
                1, // AWAITING_TRACE -> completed
                "Trace pack generated",
                "Review pack and escalate if needed");

            // Post pack link to Teams thread
            var caseDto = await _caseService.GetCaseAsync(command.CaseId);
            if (caseDto != null && !string.IsNullOrEmpty(caseDto.TeamsMessageId))
            {
                var packUrl = _escalationPackService.GetPackUrl(pack.Id);
                await _teamsClient.ReplyToThreadAsync(
                    caseDto.TeamsTeamId,
                    caseDto.TeamsChannelId,
                    caseDto.TeamsMessageId,
                    $"[{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss}] TRACE COMPLETE - Pack generated by {command.ActorDisplayName}\n" +
                    $"Download: {packUrl}\n" +
                    $"Hash: {pack.HashSha256.Substring(0, 16)}...");
            }

            return Ok(new
            {
                success = true,
                packId = pack.Id,
                caseId = command.CaseId,
                packUrl = _escalationPackService.GetPackUrl(pack.Id),
                hashSha256 = pack.HashSha256,
                correlationId
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing trace command for case {CaseId}", command.CaseId);
            throw;
        }
    }
    /// <summary>
    /// Executes escalate command to route pack to bank lane.
    /// </summary>
    [HttpPost("commands/escalate")]
    public async Task<IActionResult> EscalateCommand([FromBody] TeamsEscalateCommandDto command)
    {
        var correlationId = command.CorrelationId != Guid.Empty ? command.CorrelationId : Guid.NewGuid();
        _logger.LogInformation("Processing escalate command for case {CaseId} to bank {Bank}, correlation {CorrelationId}",
            command.CaseId, command.BankTarget, correlationId);

        try
        {
            // Validate card token if provided
            if (!string.IsNullOrEmpty(command.CardToken))
            {
                var tokenValidation = await _cardTokenSigner.ValidateTokenAsync(command.CardToken);
                if (!tokenValidation.IsValid)
                {
                    return BadRequest(new { success = false, error = tokenValidation.Error, correlationId });
                }
            }

            // Validate RBAC
            var rbacResult = await _rbacEvaluator.EvaluateAsync(
                command.ActorAadId,
                command.ActorGroups,
                "OPERATOR",
                "escalate");

            if (!rbacResult.IsAuthorized)
            {
                return Forbid();
            }

            // Get or generate pack
            var pack = await _escalationPackService.GetPackByCaseAsync(command.CaseId);
            if (pack == null)
            {
                pack = await _escalationPackService.GeneratePackAsync(
                    command.CaseId,
                    command.KoreId,
                    command.Uetr,
                    command.Trn,
                    command.BankTarget,
                    command.ActorAadId,
                    command.ActorDisplayName,
                    correlationId,
                    HttpContext.RequestAborted);
            }

            // Get bank-specific channel
            var bankChannel = GetBankEscalationChannel(command.BankTarget);

            await _auditWriter.WriteEscalationActionAsync(
                command.CaseId,
                command.ActorAadId,
                command.ActorDisplayName,
                command.BankTarget,
                bankChannel,
                correlationId,
                true,
                pack.StorageUri);

            // Post to bank escalation channel
            var escalationMessage = $"ESCALATION - Case {command.CaseId}\n" +
                $"Bank: {command.BankTarget}\n" +
                $"KoreId: {command.KoreId}\n" +
                $"UETR: {command.Uetr}\n" +
                $"Pack: {_escalationPackService.GetPackUrl(pack.Id)}\n" +
                $"Note: {command.EscalationNote ?? "N/A"}\n" +
                $"Escalated by: {command.ActorDisplayName}";

            // Post escalation message to bank-specific Teams channel
            var teamId = _configuration["Teams:TeamId"];
            var bankKey = command.BankTarget.ToUpperInvariant().Replace(" ", "");
            var channelId = _configuration[$"Teams:ChannelRouting:BankChannels:{bankKey}"]
                         ?? _configuration["Teams:ChannelRouting:BankEscalationsChannelId"];

            if (!string.IsNullOrEmpty(teamId) && !string.IsNullOrEmpty(channelId))
            {
                await _teamsClient.PostMessageAsync(
                    teamId,
                    channelId,
                    escalationMessage,
                    importance: "high",
                    cancellationToken: HttpContext.RequestAborted);
            }
            else
            {
                _logger.LogWarning("Teams escalation channel not configured for bank {Bank} — message not posted (Teams:TeamId or Teams:ChannelRouting:BankChannels:{BankKey} missing)",
                    command.BankTarget, bankKey);
            }

            _logger.LogInformation("Escalation posted to channel {Channel} for bank {Bank}",
                bankChannel, command.BankTarget);

            return Ok(new
            {
                success = true,
                caseId = command.CaseId,
                packId = pack.Id,
                bankTarget = command.BankTarget,
                targetChannel = bankChannel,
                packUrl = _escalationPackService.GetPackUrl(pack.Id),
                correlationId
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing escalate command for case {CaseId}", command.CaseId);
            throw;
        }
    }
    /// <summary>
    /// Executes release command to initiate approval workflow.
    /// </summary>
    [HttpPost("commands/release")]
    public async Task<IActionResult> ReleaseCommand([FromBody] TeamsReleaseCommandDto command)
    {
        var correlationId = command.CorrelationId != Guid.Empty ? command.CorrelationId : Guid.NewGuid();
        _logger.LogInformation("Processing release command for case {CaseId}, correlation {CorrelationId}",
            command.CaseId, correlationId);

        try
        {
            // Validate card token if provided
            if (!string.IsNullOrEmpty(command.CardToken))
            {
                var tokenValidation = await _cardTokenSigner.ValidateTokenAsync(command.CardToken);
                if (!tokenValidation.IsValid)
                {
                    return BadRequest(new { success = false, error = tokenValidation.Error, correlationId });
                }
            }

            // Validate RBAC
            var rbacResult = await _rbacEvaluator.EvaluateAsync(
                command.ActorAadId,
                command.ActorGroups,
                "OPERATOR",
                "release");

            if (!rbacResult.IsAuthorized)
            {
                return Forbid();
            }

            // Create approval request
            var approval = await _approvalService.CreateApprovalAsync(
                command.CaseId,
                "RELEASE",
                command.ActorAadId,
                command.ActorDisplayName,
                correlationId,
                HttpContext.RequestAborted);

            // Update case state
            await _caseService.UpdateCaseStateAsync(
                command.CaseId,
                2, // AWAITING_APPROVAL
                "Release workflow initiated",
                "Awaiting Treasury + Compliance approval");

            await _auditWriter.WriteCaseActionAsync(
                command.CaseId,
                command.ActorAadId,
                command.ActorDisplayName,
                "OPERATOR",
                "RELEASE_INITIATED",
                new { ApprovalId = approval.Id },
                correlationId,
                true);

            // Post approval request to Teams
            var caseDto = await _caseService.GetCaseAsync(command.CaseId);
            if (caseDto != null && !string.IsNullOrEmpty(caseDto.TeamsMessageId))
            {
                var approvalMessage = _messageComposer.ComposeApprovalRequestMessage(
                    caseDto,
                    approval,
                    command.ActorDisplayName);

                await _teamsClient.ReplyToThreadAsync(
                    caseDto.TeamsTeamId,
                    caseDto.TeamsChannelId,
                    caseDto.TeamsMessageId,
                    approvalMessage);

                // Post approval card
                var approvalCard = _cardFactory.CreateApprovalCard(
                    caseDto,
                    approval,
                    await _cardTokenSigner.GenerateTokenAsync(
                        command.CaseId,
                        "approve",
                        correlationId),
                    correlationId);

                await _teamsClient.PostAdaptiveCardAsync(
                    caseDto.TeamsTeamId,
                    caseDto.TeamsChannelId,
                    caseDto.TeamsMessageId,
                    approvalCard);
            }

            return Ok(new
            {
                success = true,
                caseId = command.CaseId,
                approvalId = approval.Id,
                status = approval.StatusString,
                requiredGroups = approval.RequiredGroups,
                expiresAt = approval.ExpiresAt,
                correlationId
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing release command for case {CaseId}", command.CaseId);
            throw;
        }
    }
    /// <summary>
    /// Gets audit logs for a case.
    /// </summary>
    [HttpGet("cases/{caseId}/audit")]
    public async Task<IActionResult> GetCaseAuditLogs(Guid caseId)
    {
        _logger.LogInformation("Getting audit logs for case {CaseId}", caseId);

        try
        {
            var logs = await _auditWriter.GetAuditLogsByCaseAsync(caseId);

            return Ok(new
            {
                success = true,
                caseId,
                count = logs.Count,
                logs = logs.Select(l => new
                {
                    l.Id,
                    l.Action,
                    l.ActionCategory,
                    l.ActorDisplayName,
                    l.ActorRole,
                    l.Success,
                    l.Error,
                    l.Timestamp
                })
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting audit logs for case {CaseId}", caseId);
            throw;
        }
    }

    private static BotCommand? ParseCommand(string text)
    {
        if (string.IsNullOrWhiteSpace(text))
            return null;

        var parts = text.Trim().Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length == 0 || !parts[0].StartsWith('/'))
            return null;

        return new BotCommand
        {
            Name = parts[0].TrimStart('/'),
            Arguments = parts.Skip(1).ToArray()
        };
    }

    private async Task<IActionResult> HandleTraceCommand(BotCommand command, TeamsBotMessageDto message, Guid correlationId)
    {
        if (command.Arguments.Length == 0)
        {
            return BadRequest(new { success = false, error = "Usage: /trace <kore_id|uetr|trn>", correlationId });
        }

        var identifier = command.Arguments[0];
        Guid? koreId = null;
        Guid? uetr = null;
        string? trn = null;

        if (Guid.TryParse(identifier, out var parsedGuid))
        {
            koreId = parsedGuid;
        }
        else
        {
            trn = identifier;
        }

        var traceCommand = new TeamsTraceCommandDto
        {
            CaseId = Guid.NewGuid(), // Would be looked up in production
            KoreId = koreId,
            Uetr = uetr,
            Trn = trn,
            Bank = "UNKNOWN",
            ActorAadId = message.ActorAadId,
            ActorDisplayName = message.ActorDisplayName,
            ActorGroups = message.ActorGroups,
            CorrelationId = correlationId
        };

        return await TraceCommand(traceCommand);
    }

    private async Task<IActionResult> HandleEscalateCommand(BotCommand command, TeamsBotMessageDto message, Guid correlationId)
    {
        if (command.Arguments.Length < 2)
        {
            return BadRequest(new { success = false, error = "Usage: /escalate <bank> <kore_id|uetr|trn>", correlationId });
        }

        var bank = command.Arguments[0].ToUpperInvariant();
        var identifier = command.Arguments[1];

        var escalateCommand = new TeamsEscalateCommandDto
        {
            CaseId = Guid.NewGuid(), // Would be looked up in production
            KoreId = Guid.TryParse(identifier, out var parsedGuid) ? parsedGuid : null,
            Trn = Guid.TryParse(identifier, out _) ? null : identifier,
            BankTarget = bank,
            ActorAadId = message.ActorAadId,
            ActorDisplayName = message.ActorDisplayName,
            ActorGroups = message.ActorGroups,
            CorrelationId = correlationId
        };

        return await EscalateCommand(escalateCommand);
    }

    private async Task<IActionResult> HandleReleaseCommand(BotCommand command, TeamsBotMessageDto message, Guid correlationId)
    {
        if (command.Arguments.Length == 0)
        {
            return BadRequest(new { success = false, error = "Usage: /release <kore_id|uetr|trn>", correlationId });
        }

        var identifier = command.Arguments[0];

        var releaseCommand = new TeamsReleaseCommandDto
        {
            CaseId = Guid.NewGuid(), // Would be looked up in production
            KoreId = Guid.TryParse(identifier, out var parsedGuid) ? parsedGuid : null,
            Trn = Guid.TryParse(identifier, out _) ? null : identifier,
            ActorAadId = message.ActorAadId,
            ActorDisplayName = message.ActorDisplayName,
            ActorGroups = message.ActorGroups,
            CorrelationId = correlationId
        };

        return await ReleaseCommand(releaseCommand);
    }

    private async Task<IActionResult> HandleCaseCommand(BotCommand command, TeamsBotMessageDto message, Guid correlationId)
    {
        if (command.Arguments.Length == 0)
        {
            return BadRequest(new { success = false, error = "Usage: /case <case_id>", correlationId });
        }

        if (!Guid.TryParse(command.Arguments[0], out var caseId))
        {
            return BadRequest(new { success = false, error = "Invalid case ID format", correlationId });
        }

        return await GetCase(caseId);
    }

    private static string GetBankEscalationChannel(string bank)
    {
        return bank.ToUpperInvariant() switch
        {
            "FNB" => "#bank-escalations-fnb",
            "CAPITEC" => "#bank-escalations-capitec",
            "ABSA" => "#bank-escalations-absa",
            "STANDARDBANK" or "STANDARD BANK" => "#bank-escalations-standardbank",
            "NEDBANK" => "#bank-escalations-nedbank",
            _ => "#bank-escalations"
        };
    }

    private class BotCommand
    {
        public string Name { get; set; } = string.Empty;
        public string[] Arguments { get; set; } = Array.Empty<string>();
    }
    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
    /// <summary>
    /// Readiness.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("readiness")]
    public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    /// <summary>
    /// Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "TeamsIntegration", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
    /// <summary>
    /// Lick Authenticate.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TeamsIntegration-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TeamsIntegration", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TeamsIntegration",
                timestamp = DateTime.UtcNow
            });
        }
    /// <summary>
    /// Uv Visibility.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "TeamsIntegration",
                timestamp = DateTime.UtcNow
            });
        }
    /// <summary>
    /// Gfo Execute.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("gfo/execute")]
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
    /// <summary>
    /// Cross Integration Sync.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cross-integration/sync")]
<<<<<<< HEAD
    [HttpPost("cross-integration/sync")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
    /// <summary>
    /// Orchestrator Execute.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("orchestrator/execute")]
<<<<<<< HEAD
    [HttpPost("orchestrator/execute")]
=======
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}
