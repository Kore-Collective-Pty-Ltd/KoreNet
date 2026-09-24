using KorePaymentMirror.Module.Integration;
using Microsoft.AspNetCore.Mvc;

namespace KorePaymentMirror.Module.Controllers;

/// <summary>
/// Thin webhook surface for integration events from RailSync / APOStateService /
/// BlockchainMonitor. v2 follow-up replaces these with Azure Service Bus subscriptions.
/// </summary>
[ApiController]
[Route("api/v1/payment-mirror/integration")]
public class IntegrationController : ControllerBase
{
    private readonly RailSyncEgressListener _railSync;
    private readonly ApoSpendableTransitionListener _apo;
    private readonly BlockchainBurnListener _burn;

    public IntegrationController(
        RailSyncEgressListener railSync,
        ApoSpendableTransitionListener apo,
        BlockchainBurnListener burn)
    {
        _railSync = railSync;
        _apo = apo;
        _burn = burn;
    }

    [HttpPost("railsync/egress")]
    public async Task<IActionResult> RailSyncEgress([FromBody] RailSyncEgressEvent evt, CancellationToken ct)
        => Ok(await _railSync.OnEgressAsync(evt, ct));

    [HttpPost("apo/spendable")]
    public async Task<IActionResult> ApoSpendable([FromBody] ApoSpendableTransitionEvent evt, CancellationToken ct)
        => Ok(await _apo.OnSpendableAsync(evt, ct));

    [HttpPost("blockchain/burn-detected")]
    public async Task<IActionResult> BlockchainBurn([FromBody] BlockchainBurnDetectedEvent evt, CancellationToken ct)
        => Ok(await _burn.OnBurnDetectedAsync(evt, ct));
}
