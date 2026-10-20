using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// KoreNet Universal Library API — one surface over the canonical
/// library-of-libraries (§56): catalogue queries, canonical-URI resolution,
/// universal search, capability graph, party-type assembly, tenant truth-state
/// transitions, gap detection, coverage and the machine-readable export (§58).
/// Actor identity flows via X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api/library")]
public class UniversalLibraryController : ControllerBase
{
    private readonly UniversalLibraryService _svc;
    private readonly ILogger<UniversalLibraryController> _logger;

    public UniversalLibraryController(UniversalLibraryService svc, ILogger<UniversalLibraryController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    // ---------- catalogue ----------

    /// <summary>GET /library/objects?type=PRODUCT&amp;category=payments&amp;limit=500 — catalogue browse.</summary>
    [HttpGet("objects")]
    public async Task<IActionResult> Objects(
        [FromQuery] string? type, [FromQuery] string? category,
        [FromQuery] int limit, CancellationToken ct)
        => Ok(await _svc.ListAsync(type, category, limit <= 0 ? 500 : limit, ct));

    /// <summary>GET /library/object?canonicalId=KORE://PRODUCT/CRM — resolve one object.</summary>
    [HttpGet("object")]
    public async Task<IActionResult> Object([FromQuery] string canonicalId, CancellationToken ct)
        => Ok(UniversalLibraryService.ToNode(await _svc.GetAsync(canonicalId, ct)));

    /// <summary>GET /library/children?canonicalId=KORE://PRODUCT/NPS — direct children.</summary>
    [HttpGet("children")]
    public async Task<IActionResult> Children([FromQuery] string canonicalId, CancellationToken ct)
        => Ok(await _svc.ChildrenAsync(canonicalId, ct));

    /// <summary>GET /library/{type-group}/{code} — convenience product/add-on detail pages (§53–§54).</summary>
    [HttpGet("detail")]
    public async Task<IActionResult> Detail([FromQuery] string canonicalId, CancellationToken ct)
    {
        var obj = await _svc.GetAsync(canonicalId, ct);
        var children = await _svc.ChildrenAsync(canonicalId, ct);
        return Ok(new
        {
            @object = UniversalLibraryService.ToNode(obj),
            children = children.Select(UniversalLibraryService.ToNode)
        });
    }

    // ---------- type-group shortcuts ----------

    [HttpGet("products")] public Task<IActionResult> Products(CancellationToken ct) => Typed("PRODUCT", ct);
    [HttpGet("modules")] public Task<IActionResult> Modules(CancellationToken ct) => Typed("MODULE", ct);
    [HttpGet("features")] public Task<IActionResult> Features(CancellationToken ct) => Typed("FEATURE", ct);
    [HttpGet("addons")] public Task<IActionResult> Addons(CancellationToken ct) => Typed("ADDON", ct);
    [HttpGet("party-types")] public Task<IActionResult> PartyTypes(CancellationToken ct) => Typed("PARTY_TYPE", ct);
    [HttpGet("templates")] public Task<IActionResult> Templates(CancellationToken ct) => Typed("TEMPLATE", ct);
    [HttpGet("roles")] public Task<IActionResult> Roles(CancellationToken ct) => Typed("ROLE", ct);
    [HttpGet("courses")] public Task<IActionResult> Courses(CancellationToken ct) => Typed("COURSE", ct);
    [HttpGet("specialties")] public Task<IActionResult> Specialties(CancellationToken ct) => Typed("SPECIALTY", ct);
    [HttpGet("certifications")] public Task<IActionResult> Certifications(CancellationToken ct) => Typed("CERTIFICATION", ct);
    [HttpGet("exams")] public Task<IActionResult> Exams(CancellationToken ct) => Typed("EXAM", ct);
    [HttpGet("connectors")] public Task<IActionResult> Connectors(CancellationToken ct) => Typed("CONNECTOR", ct);
    [HttpGet("workflows")] public Task<IActionResult> Workflows(CancellationToken ct) => Typed("WORKFLOW", ct);
    [HttpGet("runbooks")] public Task<IActionResult> Runbooks(CancellationToken ct) => Typed("RUNBOOK", ct);
    [HttpGet("playbooks")] public Task<IActionResult> Playbooks(CancellationToken ct) => Typed("PLAYBOOK", ct);
    [HttpGet("policies")] public Task<IActionResult> Policies(CancellationToken ct) => Typed("POLICY", ct);
    [HttpGet("controls")] public Task<IActionResult> Controls(CancellationToken ct) => Typed("CONTROL", ct);
    [HttpGet("dashboards")] public Task<IActionResult> Dashboards(CancellationToken ct) => Typed("DASHBOARD", ct);
    [HttpGet("data-objects")] public Task<IActionResult> DataObjects(CancellationToken ct) => Typed("DATA_OBJECT", ct);
    [HttpGet("country-packs")] public Task<IActionResult> CountryPacks(CancellationToken ct) => Typed("COUNTRY_PACK", ct);
    [HttpGet("regulatory-packs")] public Task<IActionResult> RegulatoryPacks(CancellationToken ct) => Typed("REGULATORY_PACK", ct);

    private async Task<IActionResult> Typed(string type, CancellationToken ct)
        => Ok(await _svc.ListAsync(type, null, 2000, ct));

    // ---------- search / graph / questions ----------

    /// <summary>GET /library/search?q=RTGS — universal search with graph-neighbour expansion.</summary>
    [HttpGet("search")]
    public async Task<IActionResult> Search([FromQuery] string q, CancellationToken ct)
        => Ok((await _svc.SearchAsync(q, ct))
            .Select(h => new
            {
                @object = UniversalLibraryService.ToNode(h.Object),
                h.Score, h.Related, h.MatchOn
            }));

    /// <summary>GET /library/graph?canonicalId=…&amp;depth=2 — capability graph neighbourhood.</summary>
    [HttpGet("graph")]
    public async Task<IActionResult> Graph(
        [FromQuery] string canonicalId, [FromQuery] int depth, CancellationToken ct)
        => Ok(await _svc.GraphAsync(canonicalId, depth <= 0 ? 1 : depth, ct));

    /// <summary>GET /library/questions?partyType=central-bank — dynamic capability questionnaire (§27).</summary>
    [HttpGet("questions")]
    public async Task<IActionResult> Questions([FromQuery] string? partyType, CancellationToken ct)
        => Ok(await _svc.QuestionsAsync(partyType, ct));

    // ---------- assembly ----------

    /// <summary>POST /library/assemble — bounded recommendation: party type + template +
    /// questionnaire answers → products/modules/features/add-ons/roles/academy/controls +
    /// desired-state fragment. Read-only; nothing is provisioned here.</summary>
    [HttpPost("assemble")]
    public async Task<IActionResult> Assemble([FromBody] AssembleBody body, CancellationToken ct)
    {
        var plan = await _svc.AssembleAsync(body.PartyType, body.Template, body.Answers, ct);
        return Ok(plan);
    }

    // ---------- tenant capability truth states ----------

    /// <summary>POST /library/select — record SELECTED capabilities for an onboarding (fail-closed on unknown ids).</summary>
    [HttpPost("select")]
    public async Task<IActionResult> Select([FromBody] SelectBody body, CancellationToken ct)
        => Ok(await _svc.SelectAsync(body.OnboardingId, body.TenantId, body.CanonicalIds, Actor, ct));

    /// <summary>POST /library/capabilities/{id}/transition — advance truth state;
    /// DEPLOYED/CONNECTED/ACTIVE require evidence refs, ACTIVE requires verified=true.</summary>
    [HttpPost("capabilities/{id:guid}/transition")]
    public async Task<IActionResult> Transition(
        Guid id, [FromBody] TransitionBody body, CancellationToken ct)
        => Ok(await _svc.TransitionAsync(id, body.State, body.Evidence, Actor, ct));

    /// <summary>GET /library/capabilities/{onboardingId} — tenant capability states.</summary>
    [HttpGet("capabilities/{onboardingId}")]
    public async Task<IActionResult> Capabilities(string onboardingId, CancellationToken ct)
        => Ok(await _svc.TenantCapabilitiesAsync(onboardingId, ct));

    // ---------- governance ----------

    /// <summary>GET /library/gaps — §59 gap report with remediation guidance.</summary>
    [HttpGet("gaps")]
    public async Task<IActionResult> Gaps(CancellationToken ct)
        => Ok(await _svc.GapsAsync(ct));

    /// <summary>GET /library/coverage — §60 universal library dashboard stats.</summary>
    [HttpGet("coverage")]
    public async Task<IActionResult> Coverage(CancellationToken ct)
        => Ok(await _svc.CoverageAsync(ct));

    /// <summary>POST /library/seed — re-run the idempotent catalogue upsert (admin).</summary>
    [HttpPost("seed")]
    public async Task<IActionResult> Seed(CancellationToken ct)
        => Ok(await _svc.SeedAsync(Actor, ct));

    /// <summary>GET /library/export — machine-readable library bundle (§58).</summary>
    [HttpGet("export")]
    public async Task<IActionResult> Export(CancellationToken ct)
        => Ok(await _svc.ExportAsync(ct));

    public record AssembleBody(string PartyType, string? Template, JsonObject? Answers);
    public record SelectBody(string OnboardingId, string? TenantId, List<string> CanonicalIds);
    public record TransitionBody(string State, JsonObject? Evidence);
}
