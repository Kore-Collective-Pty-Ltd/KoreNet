namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// The final outbound execution boundary. Every path that can cause
/// transmission — operator, API, scheduled, retry, recovery — must obtain an
/// allowed authorization here immediately before the bank transport is called.
/// </summary>
public interface IOutboundExecutionGate
{
    Task<OutboundAuthorization> AuthorizeAsync(OutboundInstruction instruction, CancellationToken ct = default);

    /// <summary>Returns cumulative mandate usage for an instruction that was definitively not transmitted.</summary>
    Task ReleaseAsync(string? mandateId, string instructionId, CancellationToken ct = default);
}

/// <summary>
/// Composes OmegaSupreme (route activated by a scoped GO bound to the running
/// release), OmegaAssurance (no open route-critical finding) and OmegaSovereign
/// (current institutional mandate). Controls short-circuit in that order so a
/// cumulative mandate reservation is taken only when everything else passed.
/// Release approval alone never authorises transmission.
/// </summary>
public sealed class Omega777OutboundExecutionGate(
    IRuntimeReleaseIdentity runtime,
    IRouteRegistry routes,
    IReleaseDecisionStore decisions,
    ReleaseAuthorityVerifier verifier,
    IRouteFindingStore findings,
    MandateEnforcer mandates,
    IOmega777AuditSink audit,
    TimeProvider? clock = null) : IOutboundExecutionGate
{
    private readonly TimeProvider _clock = clock ?? TimeProvider.System;

    public async Task<OutboundAuthorization> AuthorizeAsync(OutboundInstruction instruction, CancellationToken ct = default)
    {
        var now = _clock.GetUtcNow();
        var decisionsTaken = new List<ControlDecision>();
        string? mandateId = null;

        async Task<OutboundAuthorization> Finish(bool allowed)
        {
            var failed = decisionsTaken.FirstOrDefault(d => !d.Allowed);
            await audit.RecordAsync(new Omega777AuditRecord(
                instruction.InstructionId, instruction.CorrelationId, instruction.Path, instruction.RouteId,
                allowed, failed?.Control ?? "Omega777.OutboundGate", failed?.Reason ?? "all controls satisfied",
                now, allowed ? null : "korenet-payment-errors"), ct);
            return new OutboundAuthorization(allowed, decisionsTaken, allowed ? mandateId : null);
        }

        var validity = Validate(instruction);
        decisionsTaken.Add(validity);
        if (!validity.Allowed) return await Finish(false);

        var route = await routes.GetAsync(instruction.RouteId, ct);
        if (route is null || route.State == RouteState.Inactive)
        {
            decisionsTaken.Add(ControlDecision.Deny(Omega777Controls.SupremeRouteActivation,
                $"route {instruction.RouteId} has not been activated by a scoped GO"));
            return await Finish(false);
        }

        var open = await findings.GetOpenAsync(instruction.RouteId, ct);
        if (route.State == RouteState.Suspended || open.Count > 0)
        {
            decisionsTaken.Add(ControlDecision.Deny(Omega777Controls.AssuranceRouteCondition,
                route.SuspensionReason
                ?? $"open assurance finding: {string.Join(", ", open.Select(f => f.FailedCondition))}"));
            return await Finish(false);
        }
        decisionsTaken.Add(ControlDecision.Allow(Omega777Controls.AssuranceRouteCondition));

        if (!string.Equals(route.ReleaseDigest, runtime.ReleaseDigest, StringComparison.Ordinal)
            || !string.Equals(route.Environment, runtime.Environment, StringComparison.Ordinal))
        {
            decisionsTaken.Add(ControlDecision.Deny(Omega777Controls.SupremeReleaseBinding,
                "route activation does not cover the running release digest and environment"));
            return await Finish(false);
        }

        var release = verifier.VerifyForRoute(await decisions.GetAsync(route.DecisionId, ct), runtime, instruction.RouteId, now);
        decisionsTaken.Add(release);
        if (!release.Allowed) return await Finish(false);

        var mandate = await mandates.AuthorizeAsync(instruction, now, ct);
        decisionsTaken.Add(mandate.Decision);
        mandateId = mandate.MandateId;
        return await Finish(mandate.Decision.Allowed);
    }

    public Task ReleaseAsync(string? mandateId, string instructionId, CancellationToken ct = default) =>
        mandateId is null ? Task.CompletedTask : mandates.ReleaseAsync(mandateId, instructionId, ct);

    private static ControlDecision Validate(OutboundInstruction i)
    {
        const string control = Omega777Controls.InstructionValidity;
        if (string.IsNullOrWhiteSpace(i.InstructionId)) return ControlDecision.Deny(control, "instruction id (TRN) required");
        if (string.IsNullOrWhiteSpace(i.CorrelationId)) return ControlDecision.Deny(control, "correlationId required");
        if (string.IsNullOrWhiteSpace(i.RouteId) || string.IsNullOrWhiteSpace(i.Rail))
            return ControlDecision.Deny(control, "route and rail required");
        if (i.Amount <= 0m) return ControlDecision.Deny(control, "amount must be positive");
        if (i.Currency is not { Length: 3 } || !i.Currency.All(char.IsAsciiLetterUpper))
            return ControlDecision.Deny(control, "currency must be an ISO 4217 code");
        return ControlDecision.Allow(control);
    }
}
