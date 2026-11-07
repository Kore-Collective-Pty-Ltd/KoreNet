using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using System.Security.Cryptography;
using System.Security.Claims;
using System.Text.Json;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace Teams.Integration.Module.Controllers;

/// <summary>
/// Controller for handling Microsoft Teams webhook callbacks and bot activities.
/// Processes incoming bot messages, adaptive card actions, and Teams events.
/// </summary>
[ApiController]
[Route("api/teams")]
public class TeamsWebhookController : ControllerBase
{
    private readonly ILogger<TeamsWebhookController> _logger;
    private readonly TeamsOptions _options;
    private readonly ICaseService _caseService;
    private readonly IApprovalService _approvalService;
    private readonly IAuditWriter _auditWriter;
    private readonly ICardTokenSigner _cardTokenSigner;
    private readonly IRbacEvaluator _rbacEvaluator;
    private readonly ITeamsClient _teamsClient;
    private readonly ITeamsMessageComposer _messageComposer;
    private readonly IAdaptiveCardFactory _cardFactory;
    private readonly ICaseStateMachine _stateMachine;
    private readonly ILickSignatureVerifier _lickVerifier;
    private readonly IAgentMemoryStore _memoryStore;
    private readonly IM365ApprovalService _m365ApprovalService;

    public TeamsWebhookController(
        ILogger<TeamsWebhookController> logger,
        IOptions<TeamsOptions> options,
        ICaseService caseService,
        IApprovalService approvalService,
        IAuditWriter auditWriter,
        ICardTokenSigner cardTokenSigner,
        IRbacEvaluator rbacEvaluator,
        ITeamsClient teamsClient,
        ITeamsMessageComposer messageComposer,
        IAdaptiveCardFactory cardFactory,
        ICaseStateMachine stateMachine,
        ILickSignatureVerifier lickVerifier,
        IAgentMemoryStore memoryStore,
        IM365ApprovalService m365ApprovalService)
    {
        _logger = logger;
        _options = options.Value;
        _caseService = caseService;
        _approvalService = approvalService;
        _auditWriter = auditWriter;
        _cardTokenSigner = cardTokenSigner;
        _rbacEvaluator = rbacEvaluator;
        _teamsClient = teamsClient;
        _messageComposer = messageComposer;
        _cardFactory = cardFactory;
        _stateMachine = stateMachine;
        _lickVerifier = lickVerifier;
        _memoryStore = memoryStore;
        _m365ApprovalService = m365ApprovalService;
    }

    /// <summary>
    /// Webhook endpoint for Teams Bot Framework activities.
    /// Handles incoming messages, adaptive card submissions, and conversation updates.
    /// </summary>
    [HttpPost("webhook")]
    [AllowAnonymous]
    public async Task<IActionResult> HandleWebhook([FromBody] JsonElement activity)
    {
        var correlationId = GenerateSecureGuid();
        
        try
        {
            var activityType = activity.TryGetProperty("type", out var typeElement) 
                ? typeElement.GetString() 
                : "unknown";

            _logger.LogInformation("Received Teams webhook activity type: {ActivityType}, correlation: {CorrelationId}",
                activityType, correlationId);

            return activityType switch
            {
                "message" => await HandleMessageActivity(activity, correlationId),
                "invoke" => await HandleInvokeActivity(activity, correlationId),
                "conversationUpdate" => await HandleConversationUpdate(activity, correlationId),
                _ => Ok(new { status = "ignored", activityType, correlationId })
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Teams webhook, correlation: {CorrelationId}", correlationId);
            throw;
        }
    }

    [HttpPost("approval-bridge/invoke")]
    [Authorize(Policy = Teams.Integration.Module.Services.TeamsApprovalAuthentication.Policy)]
    public Task<IActionResult> HandleApprovalBridge([FromBody] JsonElement activity)
    {
        if (activity.ValueKind != JsonValueKind.Object
            || !activity.TryGetProperty("name", out var name) || name.GetString() != "adaptiveCard/action"
            || !activity.TryGetProperty("value", out var value) || value.ValueKind != JsonValueKind.Object
            || !value.TryGetProperty("action", out var action) || action.ValueKind != JsonValueKind.Object
            || !action.TryGetProperty("verb", out var verb) || verb.ValueKind != JsonValueKind.String
            || !new[] { "approve", "reject", "request-changes" }.Contains(verb.GetString(), StringComparer.OrdinalIgnoreCase))
            return Task.FromResult<IActionResult>(BadRequest(new { error = "Only approval invokes are accepted" }));
        if (!action.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Object
            || !data.TryGetProperty("actorAadId", out var actorElement) || actorElement.ValueKind != JsonValueKind.String
            || !Guid.TryParse(actorElement.GetString(), out var actor)
            || !Guid.TryParse(User.FindFirst("oid")?.Value, out var authenticatedActor) || actor != authenticatedActor)
            return Task.FromResult<IActionResult>(StatusCode(403, new { error = "Delegated token actor mismatch" }));
        return HandleInvokeActivity(activity, GenerateSecureGuid());
    }

    /// <summary>
    /// Handles adaptive card action submissions from Teams.
    /// </summary>
    [HttpPost("actions")]
    [Authorize]
    public async Task<IActionResult> HandleCardAction([FromBody] TeamsCardActionDto action)
    {
        var correlationId = action.CorrelationId != Guid.Empty ? action.CorrelationId : GenerateSecureGuid();

        if (string.Equals(action.Action, "APPROVE", StringComparison.OrdinalIgnoreCase)
            || string.Equals(action.Action, "REJECT", StringComparison.OrdinalIgnoreCase))
        {
            var actorId = User.FindFirst("oid")?.Value
                ?? User.FindFirst("http://schemas.microsoft.com/identity/claims/objectidentifier")?.Value;
            if (User.Identity?.IsAuthenticated != true || !Guid.TryParse(actorId, out var authenticatedActor)
                || !Guid.TryParse(action.ActorAadId, out var submittedActor) || authenticatedActor != submittedActor)
            {
                await _auditWriter.WriteRbacActionAsync(
                    actorId ?? "UNAUTHENTICATED", "", "AUTHENTICATED_CARD_ACTOR", false,
                    "actions/decision", correlationId);
                return StatusCode(403, new { success = false, error = "Authenticated decision actor required", correlationId });
            }

            action.ActorGroups = User.FindAll("groups").Select(claim => claim.Value).ToArray();
            action.ActorDisplayName = User.FindFirst("name")?.Value
                ?? User.FindFirst(ClaimTypes.Name)?.Value ?? actorId!;
        }
        
        _logger.LogInformation("Processing card action {Action} for case {CaseId}, correlation: {CorrelationId}",
            action.Action, action.CaseId, correlationId);

        try
        {
            CardTokenValidationResult tokenValidation;
            if (string.Equals(action.Action, "APPROVE", StringComparison.OrdinalIgnoreCase)
                || string.Equals(action.Action, "REJECT", StringComparison.OrdinalIgnoreCase))
            {
                var approval = await _approvalService.GetApprovalAsync(action.ApprovalId, HttpContext.RequestAborted);
                var bound = action.CorrelationId != Guid.Empty && approval is not null && approval.CaseId == action.CaseId
                    && approval.CorrelationId == action.CorrelationId;
                if (bound)
                    bound = _cardTokenSigner.VerifyApprovalToken(action.CardToken, approval!,
                        Guid.Parse(action.ActorAadId)).IsValid;
                tokenValidation = bound ? CardTokenValidationResult.Success()
                    : CardTokenValidationResult.Failure("Card does not match a persisted approval request");
            }
            else
            {
                tokenValidation = await _cardTokenSigner.ValidateTokenAsync(action.CardToken);
            }
            if (!tokenValidation.IsValid)
            {
                await _auditWriter.WriteCardActionAsync(
                    action.CaseId,
                    action.ActorAadId,
                    action.ActorDisplayName,
                    action.Action,
                    action.CardToken,
                    false,
                    correlationId,
                    false,
                    tokenValidation.Error);

                return BadRequest(new { success = false, error = "Invalid card token", correlationId });
            }

            return action.Action.ToUpperInvariant() switch
            {
                "TRACE" => await HandleTraceAction(action, correlationId),
                "ESCALATE" => await HandleEscalateAction(action, correlationId),
                "APPROVE" => await HandleApproveAction(action, correlationId),
                "REJECT" => await HandleRejectAction(action, correlationId),
                "EXECUTE" => await HandleExecuteAction(action, correlationId),
                _ => BadRequest(new { success = false, error = $"Unknown action: {action.Action}", correlationId })
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing card action {Action}, correlation: {CorrelationId}");
            throw;
        }
    }

    /// <summary>
    /// Processes KoreNet events and creates/updates Teams cases.
    /// </summary>
    [HttpPost("events")]
    [Authorize]
    public async Task<IActionResult> ProcessEvent([FromBody] KoreNetEventDto eventDto)
    {
        var correlationId = eventDto.CorrelationId != Guid.Empty ? eventDto.CorrelationId : GenerateSecureGuid();
        
        _logger.LogInformation("Processing event {EventType} for KoreId {KoreId}, correlation: {CorrelationId}",
            eventDto.EventType, eventDto.KoreId, correlationId);

        try
        {
            var caseDto = await _caseService.FindOrCreateCaseAsync(eventDto);
            var transitionResult = _stateMachine.ProcessEvent(caseDto, eventDto);

            if (transitionResult.TransitionOccurred)
            {
                caseDto = await _caseService.UpdateCaseStateAsync(
                    caseDto.Id,
                    transitionResult.NewState,
                    transitionResult.TransitionSummary ?? eventDto.HumanSummary,
                    transitionResult.NextAction ?? eventDto.NextAction);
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
            _logger.LogError(ex, "Error processing event {EventType}, correlation: {CorrelationId}");
            throw;
        }
    }

    /// <summary>
    /// Gets case details by ID.
    /// </summary>
    [HttpGet("cases/{caseId:guid}")]
    [Authorize]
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
                createdAt = caseDto.CreatedAt,
                updatedAt = caseDto.UpdatedAt
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting case {CaseId}", caseId);
            throw;
        }
    }

    /// <summary>
    /// Lists cases with optional filtering.
    /// </summary>
    [HttpGet("cases")]
    [Authorize]
    public async Task<IActionResult> ListCases(
        [FromQuery] string? bank = null,
        [FromQuery] int? state = null,
        [FromQuery] int limit = 50,
        [FromQuery] int offset = 0)
    {
        _logger.LogInformation("Listing cases with bank={Bank}, state={State}, limit={Limit}, offset={Offset}",
            bank, state, limit, offset);

        try
        {
            IReadOnlyList<TeamsCaseDto> cases;
            if (!string.IsNullOrEmpty(bank))
            {
                cases = await _caseService.GetCasesByBankAsync(bank, state);
            }
            else
            {
                cases = await _caseService.GetOpenCasesAsync();
                if (state != null)
                {
                    cases = cases.Where(c => c.State == state.Value).ToList();
                }
            }
            
            var pagedCases = cases.Skip(offset).Take(limit).ToList();
            return Ok(new
            {
                success = true,
                cases = pagedCases.Select(c => new
                {
                    caseId = c.Id,
                    koreId = c.KoreId,
                    bank = c.Bank,
                    state = c.StateString,
                    amount = c.Amount,
                    currency = c.Currency,
                    createdAt = c.CreatedAt
                }),
                count = pagedCases.Count,
                total = cases.Count,
                limit,
                offset
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error listing cases");
            throw;
        }
    }

    private async Task<IActionResult> HandleMessageActivity(JsonElement activity, Guid correlationId)
    {
        var text = activity.TryGetProperty("text", out var textElement) 
            ? textElement.GetString() ?? string.Empty 
            : string.Empty;

        var attachments = ExtractAttachments(activity);

        if (string.IsNullOrWhiteSpace(text))
        {
            if (attachments.Count == 0)
            {
                return Ok(new { status = "no_text", correlationId });
            }

            _logger.LogInformation("Received attachment-only message with {Count} attachment(s), correlation: {CorrelationId}",
                attachments.Count, correlationId);

            return Ok(new
            {
                status = "attachments_received",
                correlationId,
                attachments = attachments.Select(a => new { a.Name, a.ContentType, a.ContentUrl })
            });
        }

        var command = ParseCommand(text);
        if (command == null)
        {
            return Ok(new { status = "no_command", correlationId });
        }

        _logger.LogInformation("Parsed command {Command} with args {Args}, correlation: {CorrelationId}",
            command.Name, string.Join(", ", command.Args), correlationId);

        var conversationId = activity.TryGetProperty("conversation", out var conv) &&
                            conv.TryGetProperty("id", out var convId)
            ? convId.GetString()
            : null;

        // Extract user identity from the activity
        var userAadId = activity.TryGetProperty("from", out var from) &&
                        from.TryGetProperty("aadObjectId", out var aadId)
            ? aadId.GetString() ?? "unknown"
            : "unknown";
        var userDisplayName = activity.TryGetProperty("from", out _) &&
                              from.TryGetProperty("name", out var nameEl)
            ? nameEl.GetString() ?? "unknown"
            : "unknown";

        var result = command.Name.ToUpperInvariant() switch
        {
            "TRACE" => await HandleTraceCommand(command, conversationId, correlationId),
            "ESCALATE" => await HandleEscalateCommand(command, conversationId, correlationId),
            "RELEASE" => await HandleReleaseCommand(command, conversationId, correlationId),
            "CASE" => await HandleCaseCommand(command, conversationId, correlationId),
            "STATUS" => await HandleStatusCommand(conversationId, correlationId),
            "RECALL" => await HandleRecallCommand(conversationId, correlationId),
            "FORGET" => await HandleForgetCommand(conversationId, correlationId),
            "HELP" => await HandleHelpCommand(conversationId, correlationId),
            _ => Ok(new { status = "unknown_command", command = command.Name, correlationId })
        };

        // Record command in conversation memory
        if (conversationId != null)
        {
            var memoryEntry = new AgentMemoryEntry
            {
                Id = correlationId,
                ConversationId = conversationId,
                UserAadId = userAadId,
                UserDisplayName = userDisplayName,
                Command = command.Name.ToUpperInvariant(),
                Args = command.Args,
                Success = result is OkObjectResult,
                Summary = BuildCommandSummary(command, attachments),
                CorrelationId = correlationId,
                Timestamp = DateTime.UtcNow
            };

            // Extract case/bank/koreId context from command args
            ExtractContextFromCommand(command, memoryEntry);

            await _memoryStore.RecordCommandAsync(memoryEntry);
        }

        return result;
    }

    private static string BuildCommandSummary(BotCommand command, List<TeamsMessageAttachmentDto> attachments)
    {
        var commandText = $"/{command.Name} {string.Join(" ", command.Args)}".Trim();
        if (attachments.Count == 0)
        {
            return commandText;
        }

        var attachmentNames = attachments
            .Select(a => string.IsNullOrWhiteSpace(a.Name) ? "unnamed" : a.Name)
            .ToArray();

        return $"{commandText} [attachments: {string.Join(", ", attachmentNames)}]";
    }

    private static List<TeamsMessageAttachmentDto> ExtractAttachments(JsonElement activity)
    {
        var attachments = new List<TeamsMessageAttachmentDto>();
        if (!activity.TryGetProperty("attachments", out var attachmentsEl) || attachmentsEl.ValueKind != JsonValueKind.Array)
        {
            return attachments;
        }

        foreach (var attachment in attachmentsEl.EnumerateArray())
        {
            attachments.Add(new TeamsMessageAttachmentDto
            {
                Id = attachment.TryGetProperty("id", out var idEl) ? idEl.GetString() : null,
                Name = attachment.TryGetProperty("name", out var nameEl) ? nameEl.GetString() : null,
                ContentType = attachment.TryGetProperty("contentType", out var ctEl) ? ctEl.GetString() : null,
                ContentUrl = attachment.TryGetProperty("contentUrl", out var urlEl) ? urlEl.GetString() : null
            });
        }

        return attachments;
    }

    /// <summary>
    /// Extracts case ID, bank, and koreId context from command arguments
    /// to store in agent memory for contextual follow-up commands.
    /// </summary>
    private static void ExtractContextFromCommand(BotCommand command, AgentMemoryEntry entry)
    {
        var cmdName = command.Name.ToUpperInvariant();

        switch (cmdName)
        {
            case "TRACE" when command.Args.Length > 0 && Guid.TryParse(command.Args[0], out var traceGuid):
                entry.KoreId = traceGuid;
                break;
            case "CASE" when command.Args.Length > 0 && Guid.TryParse(command.Args[0], out var caseGuid):
                entry.CaseId = caseGuid;
                break;
            case "RELEASE" when command.Args.Length > 0 && Guid.TryParse(command.Args[0], out var releaseGuid):
                entry.CaseId = releaseGuid;
                break;
            case "ESCALATE" when command.Args.Length > 0 && Guid.TryParse(command.Args[0], out var escGuid):
                entry.CaseId = escGuid;
                if (command.Args.Length > 1)
                    entry.Bank = command.Args[1].ToUpperInvariant();
                break;
        }
    }

    private async Task<IActionResult> HandleInvokeActivity(JsonElement activity, Guid correlationId)
    {
        var invokeName = activity.TryGetProperty("name", out var nameElement)
            ? nameElement.GetString()
            : null;

        if (invokeName == "adaptiveCard/action")
        {
            var value = activity.TryGetProperty("value", out var valueElement)
                ? valueElement
                : default;

            if (value.ValueKind == JsonValueKind.Object
                && value.TryGetProperty("action", out var executeAction)
                && executeAction.ValueKind == JsonValueKind.Object
                && executeAction.TryGetProperty("type", out var executeType)
                && executeType.ValueKind == JsonValueKind.String
                && executeType.GetString() == "Action.Execute")
            {
                if (value.TryGetProperty("action", out var m365Action) && m365Action.ValueKind == JsonValueKind.Object
                    && m365Action.TryGetProperty("data", out var m365Data) && m365Data.ValueKind == JsonValueKind.Object
                    && m365Data.TryGetProperty("approvalType", out var approvalType)
                    && approvalType.ValueKind == JsonValueKind.String
                    && approvalType.GetString() == "m365")
                    return await HandleM365ApprovalInvokeAsync(m365Action, correlationId);

                if (!executeAction.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Object
                    || !executeAction.TryGetProperty("verb", out var verb) || verb.ValueKind != JsonValueKind.String
                    || !new[] { "approve", "reject" }.Contains(verb.GetString(), StringComparer.OrdinalIgnoreCase))
                    return Ok(new { statusCode = 400, type = "application/vnd.microsoft.error",
                        value = new { code = "BadRequest", message = "Invalid approval action" } });

                TeamsCardActionDto? decisionAction;
                try
                {
                    decisionAction = data.Deserialize<TeamsCardActionDto>();
                }
                catch (JsonException)
                {
                    _logger.LogWarning("Invalid approval invoke payload; correlationId={CorrelationId}", correlationId);
                    await _auditWriter.WriteRbacActionAsync(User.FindFirst("oid")?.Value ?? "UNAUTHENTICATED",
                        "", "VALID_APPROVAL_PAYLOAD", false, "webhook/invoke", correlationId);
                    return Ok(new { statusCode = 400, type = "application/vnd.microsoft.error",
                        value = new { code = "BadRequest", message = "Invalid approval payload" } });
                }
                if (decisionAction is null || !string.Equals(decisionAction.Action, verb.GetString(), StringComparison.OrdinalIgnoreCase))
                    return Ok(new { statusCode = 400, type = "application/vnd.microsoft.error",
                        value = new { code = "BadRequest", message = "Approval action mismatch" } });

                decisionAction.ActorAadId = User.FindFirst("oid")?.Value
                    ?? User.FindFirst("http://schemas.microsoft.com/identity/claims/objectidentifier")?.Value ?? "";
                var result = await HandleCardAction(decisionAction);
                if (result is OkObjectResult)
                {
                    var responseCard = _cardFactory.CreateSuccessCard("Decision recorded", decisionAction.CaseId,
                        decisionAction.CorrelationId.ToString());
                    return Ok(new { statusCode = 200, type = "application/vnd.microsoft.card.adaptive",
                        value = JsonSerializer.Deserialize<JsonElement>(responseCard) });
                }
                return Ok(new { statusCode = (result as ObjectResult)?.StatusCode ?? 400,
                    type = "application/vnd.microsoft.error",
                    value = new { code = "DecisionRejected", message = "Decision was not accepted" } });
            }

            if (value.ValueKind == JsonValueKind.Object)
            {
                var action = value.TryGetProperty("action", out var actionElement)
                    ? actionElement.Deserialize<TeamsCardActionDto>()
                    : null;

                if (action != null)
                {
                    return await HandleCardAction(action);
                }
            }
        }

        return Ok(new { status = "invoke_processed", invokeName, correlationId });
    }

    /// <summary>
    /// Handles universal M365 approval card invokes (approve / reject /
    /// request-changes) bound to the durable m365 approval engine. The caller
    /// identity was already verified upstream — the bot forwards a delegated
    /// Entra token and the actor oid was matched in HandleApprovalBridge.
    /// </summary>
    private async Task<IActionResult> HandleM365ApprovalInvokeAsync(JsonElement action, Guid correlationId)
    {
        static IActionResult Fail(int code, string message) => new OkObjectResult(new
        {
            statusCode = code, type = "application/vnd.microsoft.error",
            value = new { code = "M365Approval", message }
        });

        if (!action.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Object
            || !action.TryGetProperty("verb", out var verbEl) || verbEl.ValueKind != JsonValueKind.String)
            return Fail(400, "Invalid approval invoke payload");
        var verb = verbEl.GetString();
        var decision = verb switch
        {
            "approve" => 1, "reject" => 2, "request-changes" => 3, _ => 0,
        };
        if (decision == 0
            || !data.TryGetProperty("approvalId", out var idEl) || !Guid.TryParse(idEl.GetString(), out var requestId)
            || !data.TryGetProperty("correlationId", out var corrEl) || !Guid.TryParse(corrEl.GetString(), out var requestCorrelation)
            || !data.TryGetProperty("cardToken", out var tokenEl) || string.IsNullOrWhiteSpace(tokenEl.GetString()))
            return Fail(400, "Invalid approval invoke payload");

        var tokenCheck = _cardTokenSigner.VerifyToken(tokenEl.GetString()!, requestId, "m365-decision");
        if (!tokenCheck.IsValid)
        {
            await _auditWriter.WriteRbacActionAsync(User.FindFirst("oid")?.Value ?? "UNAUTHENTICATED",
                "", "M365_CARD_TOKEN", false, "webhook/invoke", correlationId);
            return Fail(403, "Card does not match a persisted approval request");
        }
        if (requestCorrelation != correlationId && requestCorrelation != Guid.Empty)
            correlationId = requestCorrelation;

        var actorId = data.TryGetProperty("actorAadId", out var actorEl) && actorEl.ValueKind == JsonValueKind.String
            ? actorEl.GetString()! : User.FindFirst("oid")?.Value
                ?? User.FindFirst("http://schemas.microsoft.com/identity/claims/objectidentifier")?.Value ?? "";
        var actorName = data.TryGetProperty("actorDisplayName", out var nameEl) && nameEl.ValueKind == JsonValueKind.String
            ? nameEl.GetString()! : User.FindFirst("name")?.Value ?? actorId;
        var comment = data.TryGetProperty("comment", out var commentEl) && commentEl.ValueKind == JsonValueKind.String
            ? commentEl.GetString() : null;

        try
        {
            var result = await _m365ApprovalService.RecordDecisionAsync(
                requestId, actorId, actorName, decision, comment, correlationId, HttpContext.RequestAborted);
            var refreshToken = await _cardTokenSigner.GenerateTokenAsync(requestId, "m365-decision", correlationId);
            var refreshCard = _cardFactory.CreateM365StatusCard(result.Request, refreshToken);
            return Ok(new
            {
                statusCode = 200, type = "application/vnd.microsoft.card.adaptive",
                value = JsonSerializer.Deserialize<JsonElement>(refreshCard)
            });
        }
        catch (InvalidOperationException error)
        {
            return Fail(409, error.Message);
        }
        catch (ArgumentException error)
        {
            return Fail(400, error.Message);
        }
    }

    private Task<IActionResult> HandleConversationUpdate(JsonElement activity, Guid correlationId)
    {
        _logger.LogInformation("Conversation update received, correlation: {CorrelationId}", correlationId);
        return Task.FromResult<IActionResult>(Ok(new { status = "conversation_updated", correlationId }));
    }

    private async Task<IActionResult> HandleTraceAction(TeamsCardActionDto action, Guid correlationId)
    {
        var caseDto = await _caseService.GetCaseAsync(action.CaseId);
        if (caseDto == null)
        {
            return NotFound(new { success = false, error = "Case not found", correlationId });
        }

        await _auditWriter.WriteCardActionAsync(
            action.CaseId,
            action.ActorAadId,
            action.ActorDisplayName,
            "TRACE",
            action.CardToken,
            true,
            correlationId,
            true);

        return Ok(new
        {
            success = true,
            action = "trace",
            caseId = action.CaseId,
            message = "Trace pack generation initiated",
            correlationId
        });
    }

    private async Task<IActionResult> HandleEscalateAction(TeamsCardActionDto action, Guid correlationId)
    {
        var caseDto = await _caseService.GetCaseAsync(action.CaseId);
        if (caseDto == null)
        {
            return NotFound(new { success = false, error = "Case not found", correlationId });
        }

        await _auditWriter.WriteCardActionAsync(
            action.CaseId,
            action.ActorAadId,
            action.ActorDisplayName,
            "ESCALATE",
            action.CardToken,
            true,
            correlationId,
            true);

        return Ok(new
        {
            success = true,
            action = "escalate",
            caseId = action.CaseId,
            targetBank = action.BankTarget,
            message = "Escalation pack routed to bank channel",
            correlationId
        });
    }

    private async Task<IActionResult> HandleApproveAction(TeamsCardActionDto action, Guid correlationId)
    {
        var rbacResult = await _rbacEvaluator.EvaluateAsync(
            action.ActorAadId,
            action.ActorGroups ?? Array.Empty<string>(),
            "APPROVER_TREASURY",
            "approve");

        if (!rbacResult.IsAuthorized)
        {
            rbacResult = await _rbacEvaluator.EvaluateAsync(
                action.ActorAadId,
                action.ActorGroups ?? Array.Empty<string>(),
                "APPROVER_COMPLIANCE",
                "approve");
        }

        if (!rbacResult.IsAuthorized)
        {
            await _auditWriter.WriteRbacActionAsync(
                action.ActorAadId,
                action.ActorDisplayName,
                "APPROVER_TREASURY or APPROVER_COMPLIANCE",
                false,
                "actions/approve",
                correlationId);

            return StatusCode(403, new { success = false, error = "Not authorized to approve", correlationId });
        }

        var decision = await _approvalService.RecordDecisionAsync(
            action.ApprovalId,
            action.ActorAadId,
            action.ActorDisplayName,
            rbacResult.MatchedRole,
            1,
            action.Reason,
            HttpContext.RequestAborted);

        var approval = await _approvalService.GetApprovalAsync(action.ApprovalId);

        await _auditWriter.WriteApprovalActionAsync(
            action.CaseId,
            action.ApprovalId,
            action.ActorAadId,
            action.ActorDisplayName,
            rbacResult.MatchedRole,
            "APPROVE",
            1,
            action.Reason,
            correlationId,
            true);

        return Ok(new
        {
            success = true,
            action = "approve",
            approvalId = action.ApprovalId,
            approvalStatus = approval?.StatusString,
            isFullyApproved = approval?.Status == 1,
            correlationId
        });
    }

    private async Task<IActionResult> HandleRejectAction(TeamsCardActionDto action, Guid correlationId)
    {
        var rbacResult = await _rbacEvaluator.EvaluateAsync(
            action.ActorAadId,
            action.ActorGroups ?? Array.Empty<string>(),
            "APPROVER_TREASURY",
            "reject");

        if (!rbacResult.IsAuthorized)
        {
            rbacResult = await _rbacEvaluator.EvaluateAsync(
                action.ActorAadId,
                action.ActorGroups ?? Array.Empty<string>(),
                "APPROVER_COMPLIANCE",
                "reject");
        }

        if (!rbacResult.IsAuthorized)
        {
            return StatusCode(403, new { success = false, error = "Not authorized to reject", correlationId });
        }

        await _approvalService.RecordDecisionAsync(
            action.ApprovalId,
            action.ActorAadId,
            action.ActorDisplayName,
            rbacResult.MatchedRole,
            2,
            action.Reason,
            HttpContext.RequestAborted);

        await _caseService.UpdateCaseStateAsync(
            action.CaseId,
            6,
            $"Rejected by {action.ActorDisplayName}: {action.Reason}",
            "Case closed - rejected");

        await _auditWriter.WriteApprovalActionAsync(
            action.CaseId,
            action.ApprovalId,
            action.ActorAadId,
            action.ActorDisplayName,
            rbacResult.MatchedRole,
            "REJECT",
            2,
            action.Reason,
            correlationId,
            true);

        return Ok(new
        {
            success = true,
            action = "reject",
            approvalId = action.ApprovalId,
            correlationId
        });
    }

    private async Task<IActionResult> HandleExecuteAction(TeamsCardActionDto action, Guid correlationId)
    {
        var rbacResult = await _rbacEvaluator.EvaluateAsync(
            action.ActorAadId,
            action.ActorGroups ?? Array.Empty<string>(),
            "SENTINEL_EXECUTOR",
            "execute");

        if (!rbacResult.IsAuthorized)
        {
            return StatusCode(403, new { success = false, error = "Not authorized to execute", correlationId });
        }

        var approval = await _approvalService.GetApprovalByCaseAsync(action.CaseId);
        if (approval == null || approval.Status != 1)
        {
            return BadRequest(new
            {
                success = false,
                error = "Execution requires dual approval",
                approvalStatus = approval?.StatusString ?? "No approval found",
                correlationId
            });
        }

        if (!string.IsNullOrEmpty(action.LickSignature))
        {
            var lickResult = await _lickVerifier.VerifySignatureAsync(
                action.LickSignature,
                action.CaseId,
                action.ActionName ?? "EXECUTE",
                action.KoreId,
                action.Uetr,
                DateTimeOffset.UtcNow,
                action.ActorAadId,
                HttpContext.RequestAborted);

            if (!lickResult.IsValid)
            {
                return BadRequest(new
                {
                    success = false,
                    error = "LICK signature verification failed",
                    lickError = lickResult.Error,
                    correlationId
                });
            }
        }

        await _caseService.UpdateCaseStateAsync(
            action.CaseId,
            4,
            $"Execution started by {action.ActorDisplayName}",
            "Sentinel action in progress");

        await _auditWriter.WriteExecutionActionAsync(
            action.CaseId,
            action.ActorAadId,
            action.ActorDisplayName,
            action.ActionName ?? "EXECUTE",
            action.ActionHash ?? string.Empty,
            true,
            null,
            correlationId,
            true);

        return Ok(new
        {
            success = true,
            action = "execute",
            caseId = action.CaseId,
            state = "EXECUTING",
            correlationId
        });
    }

    private async Task<IActionResult> HandleTraceCommand(BotCommand command, string? conversationId, Guid correlationId)
    {
        if (command.Args.Length == 0)
        {
            return BadRequest(new { success = false, error = "Usage: /trace <koreId|uetr>", correlationId });
        }

        var identifier = command.Args[0];
        TeamsCaseDto? caseDto = null;
        
        if (Guid.TryParse(identifier, out var guidId))
        {
            caseDto = await _caseService.FindCaseByKoreIdAsync(guidId);
            if (caseDto == null)
            {
                caseDto = await _caseService.FindCaseByUetrAsync(guidId);
            }
        }
        else
        {
            caseDto = await _caseService.FindCaseByTrnAsync(identifier);
        }

        if (caseDto == null)
        {
            return NotFound(new { success = false, error = $"No case found for identifier: {identifier}", correlationId });
        }

        return Ok(new
        {
            success = true,
            command = "trace",
            caseId = caseDto.Id,
            koreId = caseDto.KoreId,
            state = caseDto.StateString,
            correlationId
        });
    }

    private async Task<IActionResult> HandleEscalateCommand(BotCommand command, string? conversationId, Guid correlationId)
    {
        if (command.Args.Length < 2)
        {
            return BadRequest(new { success = false, error = "Usage: /escalate <caseId> <bank>", correlationId });
        }

        if (!Guid.TryParse(command.Args[0], out var caseId))
        {
            return BadRequest(new { success = false, error = "Invalid case ID format", correlationId });
        }

        var bank = command.Args[1].ToUpperInvariant();
        var caseDto = await _caseService.GetCaseAsync(caseId);

        if (caseDto == null)
        {
            return NotFound(new { success = false, error = "Case not found", correlationId });
        }

        return Ok(new
        {
            success = true,
            command = "escalate",
            caseId,
            bank,
            message = "Escalation initiated",
            correlationId
        });
    }

    private async Task<IActionResult> HandleReleaseCommand(BotCommand command, string? conversationId, Guid correlationId)
    {
        if (command.Args.Length == 0)
        {
            return BadRequest(new { success = false, error = "Usage: /release <caseId>", correlationId });
        }

        if (!Guid.TryParse(command.Args[0], out var caseId))
        {
            return BadRequest(new { success = false, error = "Invalid case ID format", correlationId });
        }

        var caseDto = await _caseService.GetCaseAsync(caseId);
        if (caseDto == null)
        {
            return NotFound(new { success = false, error = "Case not found", correlationId });
        }

        return Ok(new
        {
            success = true,
            command = "release",
            caseId,
            state = caseDto.StateString,
            correlationId
        });
    }

    private async Task<IActionResult> HandleCaseCommand(BotCommand command, string? conversationId, Guid correlationId)
    {
        if (command.Args.Length == 0)
        {
            return BadRequest(new { success = false, error = "Usage: /case <caseId>", correlationId });
        }

        if (!Guid.TryParse(command.Args[0], out var caseId))
        {
            return BadRequest(new { success = false, error = "Invalid case ID format", correlationId });
        }

        var caseDto = await _caseService.GetCaseAsync(caseId);
        if (caseDto == null)
        {
            return NotFound(new { success = false, error = "Case not found", correlationId });
        }

        return Ok(new
        {
            success = true,
            command = "case",
            caseId = caseDto.Id,
            koreId = caseDto.KoreId,
            bank = caseDto.Bank,
            state = caseDto.StateString,
            milestone = caseDto.CurrentMilestone,
            amount = caseDto.Amount,
            currency = caseDto.Currency,
            correlationId
        });
    }

    private async Task<IActionResult> HandleStatusCommand(string? conversationId, Guid correlationId)
    {
        var graphConfigured = !string.IsNullOrEmpty(_options.Graph.TenantId) &&
                              !string.IsNullOrEmpty(_options.Graph.ClientId);
        var graphTeamId = !string.IsNullOrEmpty(_options.Graph.TeamId);
        var sbConfigured = !string.IsNullOrEmpty(_options.ServiceBus.ConnectionString);
        var storageConfigured = !string.IsNullOrEmpty(_options.Storage.ConnectionString);
        var cardSecurityConfigured = !string.IsNullOrEmpty(_options.CardSecurity.HmacSecret);
        var channelRoutingConfigured = !string.IsNullOrEmpty(_options.ChannelRouting.OpsChannelId);

        // Test Graph API connectivity if configured
        var graphHealthy = false;
        if (graphConfigured && graphTeamId)
        {
            try
            {
                graphHealthy = await _teamsClient.IsHealthyAsync();
            }
            catch
            {
                graphHealthy = false;
            }
        }

        var statusLines = new[]
        {
            "KoreNet Teams Integration Status",
            "================================",
            $"Graph API:       {(graphConfigured ? "CONFIGURED" : "NOT CONFIGURED")} {(graphConfigured && graphHealthy ? "(connected)" : graphConfigured && !graphTeamId ? "(team ID missing, health check skipped)" : graphConfigured ? "(health check failed)" : "")}",
            $"  Tenant ID:     {(string.IsNullOrEmpty(_options.Graph.TenantId) ? "MISSING" : "set")}",
            $"  Client ID:     {(string.IsNullOrEmpty(_options.Graph.ClientId) ? "MISSING" : "set")}",
            $"  Team ID:       {(string.IsNullOrEmpty(_options.Graph.TeamId) ? "MISSING" : "set")}",
            "",
            $"Service Bus:     {(sbConfigured ? "CONFIGURED" : "NOT CONFIGURED")}",
            $"Storage:         {(storageConfigured ? "CONFIGURED" : "NOT CONFIGURED")}",
            $"Card Security:   {(cardSecurityConfigured ? "CONFIGURED" : "NOT CONFIGURED")}",
            $"Channel Routing: {(channelRoutingConfigured ? "CONFIGURED" : "NOT CONFIGURED")}",
            "",
            $"Integration:     {(_options.Enabled ? "ENABLED" : "DISABLED")}",
            $"Timestamp:       {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}"
        };

        var statusText = string.Join("\n", statusLines);

        _logger.LogInformation("Status command executed. Graph={GraphConfigured}, ServiceBus={SbConfigured}, Storage={StorageConfigured}, correlation: {CorrelationId}",
            graphConfigured, sbConfigured, storageConfigured, correlationId);

        return Ok(new
        {
            success = true,
            command = "status",
            message = statusText,
            configuration = new
            {
                graphApi = new { configured = graphConfigured, healthy = graphHealthy, teamId = graphTeamId },
                serviceBus = new { configured = sbConfigured },
                storage = new { configured = storageConfigured },
                cardSecurity = new { configured = cardSecurityConfigured },
                channelRouting = new { configured = channelRoutingConfigured },
                enabled = _options.Enabled
            },
            correlationId
        });
    }

    private async Task<IActionResult> HandleRecallCommand(string? conversationId, Guid correlationId)
    {
        if (string.IsNullOrEmpty(conversationId))
        {
            return Ok(new { success = true, command = "recall", message = "No conversation context available.", correlationId });
        }

        var memory = await _memoryStore.GetConversationMemoryAsync(conversationId);
        if (memory == null || memory.Entries.Count == 0)
        {
            return Ok(new
            {
                success = true,
                command = "recall",
                message = "No conversation history found. Start using commands and I'll remember the context.",
                correlationId
            });
        }

        var recentEntries = memory.Entries.Take(10).ToList();

        var recallLines = new List<string>
        {
            "Conversation Memory",
            "==================",
            $"Active Case:  {(memory.ActiveCaseId.HasValue ? memory.ActiveCaseId.Value.ToString() : "none")}",
            $"Active Bank:  {memory.ActiveBank ?? "none"}",
            $"Active KoreId: {(memory.ActiveKoreId.HasValue ? memory.ActiveKoreId.Value.ToString() : "none")}",
            $"Commands Run: {memory.CommandCount}",
            $"Session Start: {memory.CreatedAt:yyyy-MM-dd HH:mm:ss UTC}",
            "",
            "Recent Commands:"
        };

        foreach (var entry in recentEntries)
        {
            var status = entry.Success ? "OK" : "FAIL";
            recallLines.Add($"  [{entry.Timestamp:HH:mm:ss}] {entry.Summary} ({status}) - {entry.UserDisplayName}");
        }

        if (memory.KnownUsers.Count > 0)
        {
            recallLines.Add("");
            recallLines.Add("Users in Conversation:");
            foreach (var user in memory.KnownUsers)
            {
                recallLines.Add($"  {user.Value}");
            }
        }

        var recallText = string.Join("\n", recallLines);

        return Ok(new
        {
            success = true,
            command = "recall",
            message = recallText,
            memory = new
            {
                conversationId = memory.ConversationId,
                activeCaseId = memory.ActiveCaseId,
                activeBank = memory.ActiveBank,
                activeKoreId = memory.ActiveKoreId,
                commandCount = memory.CommandCount,
                recentCommands = recentEntries.Select(e => new
                {
                    command = e.Command,
                    args = e.Args,
                    success = e.Success,
                    caseId = e.CaseId,
                    bank = e.Bank,
                    user = e.UserDisplayName,
                    timestamp = e.Timestamp
                }),
                createdAt = memory.CreatedAt,
                lastActivityAt = memory.LastActivityAt
            },
            correlationId
        });
    }

    private async Task<IActionResult> HandleForgetCommand(string? conversationId, Guid correlationId)
    {
        if (string.IsNullOrEmpty(conversationId))
        {
            return Ok(new { success = true, command = "forget", message = "No conversation context to clear.", correlationId });
        }

        await _memoryStore.ClearConversationMemoryAsync(conversationId);

        _logger.LogInformation("Conversation memory cleared for {ConversationId}, correlation: {CorrelationId}",
            conversationId, correlationId);

        return Ok(new
        {
            success = true,
            command = "forget",
            message = "Conversation memory cleared. I've forgotten all previous context for this conversation.",
            correlationId
        });
    }

    private Task<IActionResult> HandleHelpCommand(string? conversationId, Guid correlationId)
    {
        var helpText = """
            KoreNet Teams Integration Commands:
            
            /trace <koreId|uetr> - Generate trace pack for a transaction
            /escalate <caseId> <bank> - Escalate case to bank channel
            /release <caseId> - Initiate release workflow
            /case <caseId> - View case details
            /status - Show Graph API, Service Bus, and integration config status
            /recall - Show conversation memory and recent command history
            /forget - Clear conversation memory for this chat
            /help - Show this help message
            
            The bot remembers your recent commands and active case/bank context
            within each conversation. Use /recall to see what's remembered.
            """;

        return Task.FromResult<IActionResult>(Ok(new
        {
            success = true,
            command = "help",
            message = helpText,
            correlationId
        }));
    }

    private static Guid GenerateSecureGuid()
    {
        using var rng = RandomNumberGenerator.Create();
        var bytes = new byte[16];
        rng.GetBytes(bytes);
        return new Guid(bytes);
    }

    private static BotCommand? ParseCommand(string text)
    {
        if (string.IsNullOrWhiteSpace(text) || !text.StartsWith('/'))
        {
            return null;
        }

        var parts = text.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length == 0)
        {
            return null;
        }

        return new BotCommand
        {
            Name = parts[0].TrimStart('/'),
            Args = parts.Skip(1).ToArray()
        };
    }

    private sealed class BotCommand
    {
        public string Name { get; set; } = string.Empty;
        public string[] Args { get; set; } = Array.Empty<string>();
    }
}

/// <summary>
/// DTO for Teams card action submissions.
/// </summary>
public class TeamsCardActionDto
{
    public string Action { get; set; } = string.Empty;
    public Guid CaseId { get; set; }
    public Guid ApprovalId { get; set; }
    public Guid KoreId { get; set; }
    public Guid? Uetr { get; set; }
    public string CardToken { get; set; } = string.Empty;
    public string ActorAadId { get; set; } = string.Empty;
    public string ActorDisplayName { get; set; } = string.Empty;
    public string[]? ActorGroups { get; set; }
    public string? BankTarget { get; set; }
    public string? Reason { get; set; }
    public string? LickSignature { get; set; }
    public string? ActionName { get; set; }
    public string? ActionHash { get; set; }
    public Guid CorrelationId { get; set; }
}
