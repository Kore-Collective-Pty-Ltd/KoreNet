using KoreNet.OmegaEngine.Omega777;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

public sealed record Omega777RouteActivationBody(
    ScopedReleaseDecision Decision,
    RouteApprovalConditions Conditions,
    string? CorrelationId);

/// <summary>
/// Omega777 control surface. Route activation (operator and automated callers
/// alike) goes only through <see cref="RouteActivationService"/>, which
/// verifies the signed scoped GO against the running release. Reads expose
/// route state, open assurance findings and instructions awaiting bank
/// evidence. Nothing here transmits a payment.
/// </summary>
[ApiController]
[Route("api/v1/omega777")]
[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
public sealed class Omega777Controller(
    RouteActivationService activation,
    RouteAssuranceMonitor assurance,
    IRouteRegistry routes,
    IRouteFindingStore findings,
    RecoverableInstructionDispatcher dispatcher) : ControllerBase
{
    [HttpPost("routes/{routeId}/activate")]
    public async Task<IActionResult> Activate(string routeId, [FromBody] Omega777RouteActivationBody body, CancellationToken ct)
    {
        var requestedBy = User.Identity?.Name ?? "unknown";
        var decision = await activation.ActivateAsync(new RouteActivationRequest(
            routeId, requestedBy, ExecutionPath.Operator,
            string.IsNullOrWhiteSpace(body.CorrelationId) ? HttpContext.TraceIdentifier : body.CorrelationId,
            body.Conditions, body.Decision), ct);
        return decision.Allowed ? Ok(decision) : StatusCode(StatusCodes.Status403Forbidden, decision);
    }

    [HttpGet("routes/{routeId}")]
    public async Task<IActionResult> GetRoute(string routeId, CancellationToken ct) => Ok(new
    {
        route = await routes.GetAsync(routeId, ct),
        openFindings = await findings.GetOpenAsync(routeId, ct),
        reactivationRequirements = await assurance.ReactivationRequirementsAsync(routeId, ct),
    });

    [HttpGet("instructions/pending-reconciliation")]
    public async Task<IActionResult> PendingReconciliation(CancellationToken ct) =>
        Ok((await dispatcher.PendingReconciliationAsync(ct)).Select(InstructionTrace.From));
}
