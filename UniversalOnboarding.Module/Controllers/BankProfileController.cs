using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Bank onboarding profile + integration provenance API (§18, §59).
/// Actor identity flows via X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api/onboarding/bank")]
public class BankProfileController : ControllerBase
{
    private readonly BankProfileService _svc;
    private readonly ILogger<BankProfileController> _logger;

    public BankProfileController(BankProfileService svc, ILogger<BankProfileController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>PUT /onboarding/bank/{id}/profile — create or update the bank profile (§18).</summary>
    [HttpPut("{id}/profile")]
    public Task<IActionResult> PutProfile(string id, [FromBody] BankProfilePayload body, CancellationToken ct)
        => Guard(async () => Ok(ProfileView(await _svc.UpsertProfileAsync(id, body, Actor, ct))));

    /// <summary>GET /onboarding/bank/{id}/profile — fetch the bank profile.</summary>
    [HttpGet("{id}/profile")]
    public Task<IActionResult> GetProfile(string id, CancellationToken ct)
        => Guard(async () =>
        {
            var profile = await _svc.GetProfileAsync(id, ct);
            return profile is null ? NotFound() : Ok(ProfileView(profile));
        });

    /// <summary>POST /onboarding/bank/{id}/provenance — record provenance for one integration (§59).</summary>
    [HttpPost("{id}/provenance")]
    public Task<IActionResult> PostProvenance(string id, [FromBody] ProvenanceBody body, CancellationToken ct)
        => Guard(async () => Ok(await _svc.RecordProvenanceAsync(id, body.IntegrationKey,
            new BankProfileService.ProvenanceInput(
                body.Owner, body.HostingLocation, body.Endpoint, body.AuthMethod,
                body.Environment, body.Provenance, body.AuthoritativeParty,
                body.VerificationMethod, body.VerifiedAt),
            Actor, ct)));

    /// <summary>GET /onboarding/bank/{id}/provenance — list provenance records.</summary>
    [HttpGet("{id}/provenance")]
    public Task<IActionResult> ListProvenance(string id, CancellationToken ct)
        => Guard(async () => Ok(await _svc.ListProvenanceAsync(id, ct)));

    /// <summary>GET /onboarding/bank/{id}/provenance/summary — totals + unverified production keys.</summary>
    [HttpGet("{id}/provenance/summary")]
    public Task<IActionResult> ProvenanceSummary(string id, CancellationToken ct)
        => Guard(async () => Ok(await _svc.ProvenanceSummaryAsync(id, ct)));

    public record ProvenanceBody(
        string IntegrationKey, string? Owner, string? HostingLocation, string? Endpoint,
        string? AuthMethod, string? Environment, string? Provenance,
        string? AuthoritativeParty, string? VerificationMethod, DateTime? VerifiedAt);

    private async Task<IActionResult> Guard(Func<Task<IActionResult>> work)
    {
        try { return await work(); }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex) { return Conflict(new { error = ex.Message }); }
    }

    private static JsonElement J(string json) => JsonSerializer.Deserialize<JsonElement>(json);

    private static object ProfileView(BankProfileEntity p) => new
    {
        p.ProfileId,
        p.OnboardingId,
        p.LegalName,
        p.LicenceNumber,
        p.Regulator,
        p.Bic,
        p.Lei,
        jurisdictions = J(p.JurisdictionsJson),
        clearingIds = J(p.ClearingIdsJson),
        rtgsMemberships = J(p.RtgsMembershipsJson),
        correspondents = J(p.CorrespondentsJson),
        nostroAccounts = J(p.NostroAccountsJson),
        vostroAccounts = J(p.VostroAccountsJson),
        branches = J(p.BranchesJson),
        currencies = J(p.CurrenciesJson),
        products = J(p.ProductsJson),
        contacts = J(p.ContactsJson),
        p.CreatedAt,
        p.UpdatedAt
    };
}
