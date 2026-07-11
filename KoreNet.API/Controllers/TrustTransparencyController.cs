using Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

public sealed record TrustTransparencyRequest(
    string CorrelationId,
    string CausationId,
    IReadOnlyList<TransparencyEvidenceItem> EvidenceItems);

[ApiController]
[Authorize]
[Route("api/v1/trust/transparency")]
public sealed class TrustTransparencyController : ControllerBase
{
    [HttpPost("catalogue")]
    public ActionResult<TrustTransparencyCatalogue> BuildCatalogue(
        [FromBody] TrustTransparencyRequest request,
        [FromServices] TrustTransparencyService service) =>
        Ok(service.BuildCatalogue(
            request.CorrelationId,
            request.CausationId,
            ResolveViewerRole(),
            request.EvidenceItems));

    private string ResolveViewerRole()
    {
        if (User.IsInRole("superadmin") || User.IsInRole("internal_audit")) return "internal-audit";
        if (User.IsInRole("regulator") || User.IsInRole("compliance")) return "regulator";
        if (User.IsInRole("partner")) return "partner";
        return "public";
    }
}