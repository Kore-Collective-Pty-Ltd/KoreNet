using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Teams.CardProgramGates;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Teams.Integration.Module.Services;

namespace Teams.Integration.Module.Controllers;

/// <summary>
/// KoreOne card-program approval gates (Gate A: BIN production go-live,
/// Gate B: card activation) and their approval dashboard. Decisions are made
/// only on the M365 approval card by the accountable authority; this façade
/// never records a decision and refuses execution until the gate's own
/// approval and technical requirements are verified.
/// </summary>
[ApiController]
[Route("api/teams/card-program-gates/{programId}")]
[Authorize(Policy = M365AgentServiceAuthentication.Policy)]
public sealed class CardProgramGatesController(
    ICardProgramApprovalGateService gates,
    ICardProgramEvidenceRegister evidenceRegister,
    ITeamsClient teamsClient,
    IConfiguration configuration,
    ILogger<CardProgramGatesController> logger) : ControllerBase
{
    /// <summary>Current evidence register entries for the program.</summary>
    [HttpGet("evidence-register")]
    public Task<IActionResult> GetEvidenceRegisterAsync(string programId, CancellationToken cancellationToken)
        => Run(async () => Ok(await evidenceRegister.ListCurrentAsync(programId, cancellationToken)));

    /// <summary>
    /// EVIDENCE_UPLOADED → VALIDATE_EVIDENCE → UPDATE_REGISTER for one requirement,
    /// then re-evaluates readiness. Recording evidence never grants approval.
    /// </summary>
    [HttpPost("{gate}/evidence-register")]
    public Task<IActionResult> RecordEvidenceAsync(string programId, string gate,
        [FromBody] RecordEvidenceCommand command, CancellationToken cancellationToken)
        => WithGate(gate, kind => Run(async () =>
        {
            var correlationId = CorrelationId();
            var entry = await evidenceRegister.RecordEvidenceAsync(kind, programId, command, Actor(), correlationId, cancellationToken);
            var readiness = await gates.EvaluateReadinessAsync(kind, programId, correlationId, cancellationToken);
            return Ok(new { entry, readiness });
        }));

    /// <summary>Records the BIN production configuration under approval and re-evaluates Gate A.</summary>
    [HttpPut("bin-configuration")]
    public Task<IActionResult> RecordBinConfigurationAsync(string programId,
        [FromBody] RecordBinConfigurationRequest request, CancellationToken cancellationToken)
        => Run(async () =>
        {
            var correlationId = CorrelationId();
            var entry = await evidenceRegister.RecordBinConfigurationAsync(programId, request.Configuration,
                request.EvidenceReference, Actor(), correlationId, cancellationToken);
            var readiness = await gates.EvaluateReadinessAsync(CardProgramGateKind.BinGoLive, programId, correlationId, cancellationToken);
            return Ok(new { entry, readiness });
        });

    /// <summary>Records the activation batch manifest (tokenised references only) and re-evaluates Gate B.</summary>
    [HttpPut("activation-manifest")]
    public Task<IActionResult> RecordActivationManifestAsync(string programId,
        [FromBody] RecordActivationManifestRequest request, CancellationToken cancellationToken)
        => Run(async () =>
        {
            var correlationId = CorrelationId();
            var entry = await evidenceRegister.RecordActivationManifestAsync(programId, request.Manifest,
                request.EvidenceReference, Actor(), correlationId, cancellationToken);
            var readiness = await gates.EvaluateReadinessAsync(CardProgramGateKind.CardActivation, programId, correlationId, cancellationToken);
            return Ok(new { entry, readiness });
        });

    private string Actor()
        => User.FindFirst("oid")?.Value ?? "agent:" + (User.FindFirst("agent_service")?.Value ?? "unknown");

    /// <summary>Both approval panels: BIN GO-LIVE APPROVAL and CARD ACTIVATION APPROVAL.</summary>
    [HttpGet("dashboard")]
    public Task<IActionResult> GetDashboardAsync(string programId, CancellationToken cancellationToken)
        => Run(async () => Ok(await gates.GetDashboardAsync(programId, cancellationToken)));

    /// <summary>Posts the dashboard as an Adaptive Card to the approvals channel.</summary>
    [HttpPost("dashboard/publish")]
    public Task<IActionResult> PublishDashboardAsync(string programId, CancellationToken cancellationToken)
        => Run(async () =>
        {
            var teamId = configuration["Teams:M365Approvals:TeamId"];
            var channelId = configuration["Teams:M365Approvals:ChannelId"];
            if (string.IsNullOrWhiteSpace(teamId) || string.IsNullOrWhiteSpace(channelId))
                return StatusCode(503, new { error = "Teams approvals channel is not configured" });
            var dashboard = await gates.GetDashboardAsync(programId, cancellationToken);
            var post = await teamsClient.PostAdaptiveCardAsync(teamId, channelId,
                CardProgramDashboardCard.Render(dashboard), $"KoreOne approval gates — {dashboard.ProgramId}",
                cancellationToken);
            return post.Success
                ? Ok(new { delivered = true, messageId = post.MessageId, webUrl = post.WebUrl })
                : StatusCode(502, new { delivered = false, error = post.Error ?? "Teams card post failed" });
        });

    /// <summary>Runs one automated workflow pass (evaluate → request → verify → execute when approved).</summary>
    [HttpPost("advance")]
    public Task<IActionResult> AdvanceAsync(string programId, CancellationToken cancellationToken)
        => Run(async () => Ok(await gates.AdvanceAsync(programId, CorrelationId(), cancellationToken)));

    /// <summary>Re-evaluates readiness and seals an immutable readiness report.</summary>
    [HttpPost("{gate}/evaluate")]
    public Task<IActionResult> EvaluateAsync(string programId, string gate, CancellationToken cancellationToken)
        => WithGate(gate, kind => Run(async () =>
            Ok(await gates.EvaluateReadinessAsync(kind, programId, CorrelationId(), cancellationToken))));

    /// <summary>REQUEST APPROVAL — raises the durable M365 approval and Teams card.</summary>
    [HttpPost("{gate}/request-approval")]
    public Task<IActionResult> RequestApprovalAsync(string programId, string gate, CancellationToken cancellationToken)
        => WithGate(gate, kind => Run(async () =>
            Ok(await gates.RequestApprovalAsync(kind, programId, CorrelationId(), cancellationToken))));

    /// <summary>VIEW APPROVAL — the gate panel including the approval integrity record.</summary>
    [HttpGet("{gate}/approval")]
    public Task<IActionResult> GetApprovalAsync(string programId, string gate, CancellationToken cancellationToken)
        => WithGate(gate, kind => Run(async () => Ok(await gates.GetPanelAsync(kind, programId, cancellationToken))));

    /// <summary>REFRESH DECISION — pulls the authoritative decision and re-validates the binding.</summary>
    [HttpPost("{gate}/refresh")]
    public Task<IActionResult> RefreshAsync(string programId, string gate, CancellationToken cancellationToken)
        => WithGate(gate, kind => Run(async () =>
            Ok(await gates.RefreshDecisionAsync(kind, programId, CorrelationId(), cancellationToken))));

    /// <summary>VIEW EVIDENCE — the sealed readiness report and its integrity check.</summary>
    [HttpGet("{gate}/evidence")]
    public Task<IActionResult> GetEvidenceAsync(string programId, string gate, CancellationToken cancellationToken)
        => WithGate(gate, kind => Run(async () => Ok(await gates.GetEvidenceAsync(kind, programId, cancellationToken))));

    /// <summary>VIEW AUDIT TRAIL — the hash-chained approval audit trail.</summary>
    [HttpGet("{gate}/audit")]
    public Task<IActionResult> GetAuditAsync(string programId, string gate, CancellationToken cancellationToken)
        => WithGate(gate, kind => Run(async () => Ok(await gates.GetAuditTrailAsync(kind, programId, cancellationToken))));

    /// <summary>
    /// Executes BIN go-live or card activation through the authorized route.
    /// Refused (409) unless this gate's own approval is valid and bound to the
    /// current configuration.
    /// </summary>
    [HttpPost("{gate}/execute")]
    public Task<IActionResult> ExecuteAsync(string programId, string gate, CancellationToken cancellationToken)
        => WithGate(gate, kind => Run(async () =>
        {
            var result = await gates.ExecuteAsync(kind, programId, Actor(), CorrelationId(), cancellationToken);
            return result.Refused ? Conflict(result) : Ok(result);
        }));

    private Guid CorrelationId()
        => Guid.TryParse(Request.Headers["X-Correlation-Id"].FirstOrDefault(), out var id) && id != Guid.Empty
            ? id : Guid.NewGuid();

    private Task<IActionResult> WithGate(string gate, Func<CardProgramGateKind, Task<IActionResult>> action)
        => CardProgramGateNames.TryParse(gate, out var kind)
            ? action(kind)
            : Task.FromResult<IActionResult>(BadRequest(new { error = "gate must be BIN_GO_LIVE or CARD_ACTIVATION" }));

    private async Task<IActionResult> Run(Func<Task<IActionResult>> action)
    {
        try
        {
            return await action();
        }
        catch (CardProgramGateBlockedException error)
        {
            return Conflict(new { error = error.Message, blockers = error.Blockers });
        }
        catch (ArgumentException error)
        {
            return BadRequest(new { error = error.Message });
        }
        catch (InvalidOperationException error)
        {
            logger.LogWarning("Card program gate request rejected; reason={Reason}", error.Message);
            return Conflict(new { error = error.Message });
        }
    }
}

/// <summary>BIN production configuration document plus the reference of its source evidence.</summary>
public sealed class RecordBinConfigurationRequest
{
    public string EvidenceReference { get; set; } = string.Empty;
    public BinProductionConfiguration Configuration { get; set; } = new();
}

/// <summary>Activation batch manifest plus the reference of its source evidence.</summary>
public sealed class RecordActivationManifestRequest
{
    public string EvidenceReference { get; set; } = string.Empty;
    public CardActivationBatchManifest Manifest { get; set; } = new();
}
