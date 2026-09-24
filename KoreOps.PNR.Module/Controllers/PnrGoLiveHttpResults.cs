using KoreOps.PNR.Module.Models;
using Microsoft.AspNetCore.Mvc;

namespace KoreOps.PNR.Module.Controllers;

internal static class PnrGoLiveHttpResults
{
  public static IActionResult FromArmingResult(PnrGoLiveArmingResult result) =>
    result.Success
      ? new OkObjectResult(result)
      : new ObjectResult(result) { StatusCode = result.Halted ? 503 : 403 };
}
