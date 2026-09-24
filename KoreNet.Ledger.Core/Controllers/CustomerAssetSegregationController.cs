using KoreNet.Ledger.Core.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.Ledger.Core.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/ledger/verify/segregation")]
public sealed class CustomerAssetSegregationController : ControllerBase
{
    [HttpPost]
    public ActionResult<CustomerAssetSegregationReport> Verify(
        [FromBody] CustomerAssetSegregationRequest request,
        [FromServices] CustomerAssetSegregationVerifier verifier) => Ok(verifier.Verify(request));
}