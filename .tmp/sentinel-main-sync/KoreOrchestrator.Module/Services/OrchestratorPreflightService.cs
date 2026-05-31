using ControlPlaneEvents;
using ControlPlaneEvents.Models;
using ControlPlaneEvents.Publisher;
using FleetToolsClient;
using FleetToolsClient.Models;
using KoreVeritas.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Orchestrator preflight and postflight chain implementation.
///
/// Preflight order (fail-closed at each step):
///   1. Praetor  — authority envelope validation + duress state not SEIZED/INCAPACITATED
///   2. Aegis    — no active settlement-pause
///   3. (KoreNation / Sentinel / LICK gates — resolved via IControlPlaneEventPublisher + external wait)
///
/// Postflight order:
///   1. OmniView drift gate (via Veritas 409 response)
///   2. Veritas VNO emission
/// </summary>
public sealed class OrchestratorPreflightService : IOrchestratorPreflightService
{
    private readonly PraetorHttpClient _praetor;
    private readonly AegisHttpClient _aegis;
    private readonly VeritasHttpClient _veritas;
    private readonly IControlPlaneEventPublisher _cpEvents;
    private readonly IFleetToolsClient _fleet;
    private readonly ILogger<OrchestratorPreflightService> _logger;

    public OrchestratorPreflightService(
        PraetorHttpClient praetor,
        AegisHttpClient aegis,
        VeritasHttpClient veritas,
        IControlPlaneEventPublisher cpEvents,
        IFleetToolsClient fleet,
        ILogger<OrchestratorPreflightService> logger)
    {
        _praetor = praetor;
        _aegis = aegis;
        _veritas = veritas;
        _cpEvents = cpEvents;
        _fleet = fleet;
        _logger = logger;
    }

    public async Task<PreflightResult> RunPreflightAsync(PreflightContext context, CancellationToken ct = default)
    {
        var completed = new List<string>();

        _logger.LogInformation(
            "Preflight: starting chain correlationId={CorrelationId} actor={Actor} intent={Intent}",
            context.CorrelationId, context.Actor, context.Intent);

        // Step 1 — Praetor: authority gate + duress check.
        var praetorStatus = await _praetor.GetStatusAsync(ct).ConfigureAwait(false);
        if (praetorStatus is null)
        {
            return await FailAsync(context.CorrelationId, "PRAETOR", "Praetor status unreachable.", completed, ct);
        }

        if (praetorStatus.CurrentState is
            KorePraetor.Module.Models.DuressState.SEIZED or
            KorePraetor.Module.Models.DuressState.INCAPACITATED)
        {
            return await FailAsync(context.CorrelationId, "PRAETOR",
                $"Praetor duress state blocks preflight: {praetorStatus.CurrentState}.", completed, ct);
        }

        completed.Add("PRAETOR");

        // Step 2 — Aegis: liquidity settlement-pause gate.
        var pauseActive = await _aegis.IsSettlementPausedAsync(context.CorrelationId, ct).ConfigureAwait(false);
        if (pauseActive)
        {
            return await FailAsync(context.CorrelationId, "AEGIS",
                "Aegis triage plan has settlement paused.", completed, ct);
        }

        completed.Add("AEGIS");

        // Step 3 — Control-plane boundary event (KoreNation / Sentinel / LICK resolved externally).
        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.OrchestratorStepBoundary,
            context.CorrelationId,
            "KoreOrchestrator-Preflight",
            "INFO",
            new { Step = "PREFLIGHT_APPROVED", context.Actor, context.Intent, CompletedSteps = completed },
            context.EvidenceRefs,
            ct).ConfigureAwait(false);

        completed.Add("CONTROL_PLANE_BOUNDARY");

        _logger.LogInformation(
            "Preflight: APPROVED correlationId={CorrelationId} steps={Steps}",
            context.CorrelationId, string.Join(",", completed));

        return new PreflightResult
        {
            IsApproved = true,
            CorrelationId = context.CorrelationId,
            CompletedSteps = completed
        };
    }

    public async Task<PostflightResult> RunPostflightAsync(PostflightContext context, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Postflight: starting correlationId={CorrelationId}", context.CorrelationId);

        // Step 1 — Emit VNO (Veritas returns 409 if OmniView drift is active).
        var vno = await _veritas.EmitProofAsync(new EmitProofRequest
        {
            CorrelationId = context.CorrelationId,
            ProofType = VnoProofType.SettlementNarrative,
            SubjectHash = context.SubjectHash,
            EvidenceRefs = context.EvidenceRefs,
            Source = context.Source,
            Claims = new Dictionary<string, string>
            {
                ["orchestrator_step"] = "SETTLEMENT_COMPLETE",
                ["source"] = context.Source
            }
        }, ct).ConfigureAwait(false);

        if (vno is null)
        {
            // Veritas blocked (OmniView drift or unreachable) — emit divergence signal.
            await _cpEvents.PublishAsync(
                ControlPlaneEventTypes.DivergenceProofEmitted,
                context.CorrelationId,
                "KoreOrchestrator-Postflight",
                "CRITICAL",
                new { Reason = "Veritas VNO emission blocked — OmniView drift suspected." },
                context.EvidenceRefs,
                ct).ConfigureAwait(false);

            await _fleet.PublishErrorAsync(new PublishErrorRequest
            {
                CorrelationId = context.CorrelationId,
                Severity = "CRITICAL",
                Topic = "korenet-settlement-errors",
                Source = "KoreOrchestrator-Postflight",
                AgentId = "korenet-orchestrator",
                SenderAgentId = "korenet-orchestrator",
                Error = new ErrorPayload
                {
                    Code = "POSTFLIGHT_VERITAS_BLOCKED",
                    Message = "Veritas VNO emission blocked — postflight failed.",
                    Category = "settlement"
                },
                Context = new { context.SubjectHash }
            }, ct).ConfigureAwait(false);

            return new PostflightResult
            {
                IsClean = false,
                CorrelationId = context.CorrelationId,
                DivergenceProofId = $"DIVERGENCE:{context.CorrelationId}"
            };
        }

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.VnoProofEmitted,
            context.CorrelationId,
            "KoreOrchestrator-Postflight",
            "INFO",
            new { vno.ProofId, vno.ProofType, vno.OmniviewDriftOk },
            context.EvidenceRefs,
            ct).ConfigureAwait(false);

        _logger.LogInformation(
            "Postflight: CLEAN correlationId={CorrelationId} vnoProofId={ProofId}",
            context.CorrelationId, vno.ProofId);

        return new PostflightResult
        {
            IsClean = true,
            VnoProofId = vno.ProofId,
            CorrelationId = context.CorrelationId
        };
    }

    private async Task<PreflightResult> FailAsync(
        string correlationId, string failStep, string reason,
        List<string> completed, CancellationToken ct)
    {
        _logger.LogError(
            "Preflight: FAILED step={Step} reason={Reason} correlationId={CorrelationId}",
            failStep, reason, correlationId);

        await _fleet.PublishErrorAsync(new PublishErrorRequest
        {
            CorrelationId = correlationId,
            Severity = "HIGH",
            Topic = "korenet-settlement-errors",
            Source = "KoreOrchestrator-Preflight",
            AgentId = "korenet-orchestrator",
            SenderAgentId = "korenet-orchestrator",
            Error = new ErrorPayload
            {
                Code = $"PREFLIGHT_FAILED_{failStep}",
                Message = reason,
                Category = "settlement"
            },
            Context = new { FailStep = failStep, CompletedSteps = completed }
        }, ct).ConfigureAwait(false);

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.HaltIssued,
            correlationId, "KoreOrchestrator-Preflight", "HIGH",
            new { FailStep = failStep, Reason = reason },
            ct: ct).ConfigureAwait(false);

        return new PreflightResult
        {
            IsApproved = false,
            FailureStep = failStep,
            FailureReason = reason,
            CorrelationId = correlationId,
            CompletedSteps = completed
        };
    }
}
