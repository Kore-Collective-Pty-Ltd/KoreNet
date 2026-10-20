using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ModelBinding;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Credential Factory API (§48) — issue, approve, rotate, revoke, list and
/// sweep credential requests; issue-all derives the credential set from a DSM.
///
/// NEVER-STORE-SECRETS INVARIANT: responses carry env-scoped kv:// Key Vault /
/// Workload Identity references only — no endpoint accepts, returns or logs
/// secret material. Actor identity flows via the X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api/credentials")]
public class CredentialFactoryController : ControllerBase
{
    private readonly CredentialFactoryService _svc;

    public CredentialFactoryController(CredentialFactoryService svc) => _svc = svc;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record IssueBody(
        string OnboardingId, string CredType, string Subject,
        string? Purpose, string? Environment);

    public record RevokeBody(string? Reason);

    /// <summary>
    /// POST api/credentials/issue — issue one credential for an onboarding.
    /// Approval-gated types (signing_cert always; service_principal in
    /// production) are parked as REQUESTED with needsApproval=true — no
    /// keyvault_ref is minted until approve.
    /// </summary>
    [HttpPost("issue")]
    public async Task<IActionResult> Issue([FromBody] IssueBody body, CancellationToken ct)
    {
        try
        {
            var outcome = await _svc.IssueAsync(
                body.OnboardingId, body.CredType, body.Subject,
                body.Purpose ?? string.Empty, body.Environment ?? "production",
                Actor, approvedBy: null, ct);
            var r = outcome.Request;
            return Created($"/api/credentials/{r.RequestId}", new
            {
                r.RequestId, r.OnboardingId, r.CredType, r.Subject, r.Purpose,
                r.Environment, r.State, r.KeyVaultRef, r.IssuedAt, r.ExpiresAt,
                r.RotationDue, r.RequestedBy, r.CorrelationId,
                needsApproval = outcome.NeedsApproval
            });
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
    }

    /// <summary>POST api/credentials/{id}/approve — approver (X-Kore-Actor) releases a gated REQUESTED request to ISSUED.</summary>
    [HttpPost("{id:guid}/approve")]
    public async Task<IActionResult> Approve(Guid id, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.ApproveAsync(id, Actor, ct));
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { error = ex.Message });
        }
    }

    /// <summary>POST api/credentials/{id}/rotate — mint a new kv:// version segment; rotation_due rolls forward.</summary>
    [HttpPost("{id:guid}/rotate")]
    public async Task<IActionResult> Rotate(Guid id, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.RotateAsync(id, Actor, ct));
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { error = ex.Message });
        }
    }

    /// <summary>POST api/credentials/{id}/revoke — terminal revocation; the vault ref is retained for evidence.</summary>
    [HttpPost("{id:guid}/revoke")]
    public async Task<IActionResult> Revoke(Guid id,
        [FromBody(EmptyBodyBehavior = EmptyBodyBehavior.Allow)] RevokeBody? body,
        CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.RevokeAsync(id, Actor, body?.Reason, ct));
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { error = ex.Message });
        }
    }

    /// <summary>
    /// POST api/credentials/dsm/{dsmId}/issue-all — derive the credential set
    /// from the DSM and issue it: non-gated types issue immediately, gated
    /// types land as REQUESTED. Idempotent per (credType, subject).
    /// </summary>
    [HttpPost("dsm/{dsmId:guid}/issue-all")]
    public async Task<IActionResult> IssueForDsm(Guid dsmId, CancellationToken ct)
    {
        try
        {
            var manifest = await _svc.IssueForDsmAsync(dsmId, Actor, ct);
            return Ok(new
            {
                issued = manifest.Issued,
                pendingApproval = manifest.PendingApproval,
                keyVaultRefs = manifest.KeyVaultRefs
            });
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { error = ex.Message });
        }
    }

    /// <summary>GET api/credentials/{onboardingId} — all credential requests for an onboarding (or tenantId).</summary>
    [HttpGet("{onboardingId}")]
    public async Task<IActionResult> List(string onboardingId, CancellationToken ct)
        => Ok(await _svc.ListAsync(onboardingId, ct));

    /// <summary>POST api/credentials/sweep — expiry/rotation hygiene: EXPIRED past expires_at; ROTATING past rotation_due.</summary>
    [HttpPost("sweep")]
    public async Task<IActionResult> Sweep(CancellationToken ct)
        => Ok(await _svc.ExpirySweepAsync(Actor, ct));
}
