using KoreVirtualCardManager.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreVirtualCardManager.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/cards")]
public class VirtualCardController : ControllerBase
{
    private readonly IVirtualCardService _svc;
    public VirtualCardController(IVirtualCardService svc) { _svc = svc; }

    [AllowAnonymous]
    [HttpGet("health")]
    public async Task<IActionResult> Health() => Ok(await _svc.GetHealthAsync());

    [HttpPost]
    public async Task<IActionResult> Create([FromBody] CreateCardRequest req) => Ok(await _svc.CreateCardAsync(req));

    [HttpGet("{cardId}")]
    public async Task<IActionResult> Get(string cardId) => Ok(await _svc.GetCardAsync(cardId));

    [HttpGet]
    public async Task<IActionResult> List([FromQuery] CardQuery q) => Ok(await _svc.ListCardsAsync(q));

    [HttpPatch("{cardId}")]
    public async Task<IActionResult> Update(string cardId, [FromBody] CardUpdate upd) => Ok(await _svc.UpdateCardAsync(cardId, upd));

    [HttpPost("{cardId}/activate")]
    public async Task<IActionResult> Activate(string cardId) => Ok(await _svc.ActivateCardAsync(cardId));

    [HttpPost("{cardId}/deactivate")]
    public async Task<IActionResult> Deactivate(string cardId) => Ok(await _svc.DeactivateCardAsync(cardId));

    [HttpPost("{cardId}/freeze")]
    public async Task<IActionResult> Freeze(string cardId, [FromQuery] string reason) => Ok(await _svc.FreezeCardAsync(cardId, reason));

    [HttpPost("{cardId}/unfreeze")]
    public async Task<IActionResult> Unfreeze(string cardId) => Ok(await _svc.UnfreezeCardAsync(cardId));

    [HttpPost("{cardId}/cancel")]
    public async Task<IActionResult> Cancel(string cardId, [FromQuery] string reason) => Ok(await _svc.CancelCardAsync(cardId, reason));

    [HttpGet("{cardId}/details")]
    public async Task<IActionResult> Details(string cardId) => Ok(await _svc.GetCardDetailsAsync(cardId));

    [HttpGet("{cardId}/balance")]
    public async Task<IActionResult> Balance(string cardId) => Ok(await _svc.GetBalanceAsync(cardId));

    [HttpGet("{cardId}/limits")]
    public async Task<IActionResult> Limits(string cardId) => Ok(await _svc.GetSpendingLimitsAsync(cardId));

    [HttpPut("{cardId}/limits")]
    public async Task<IActionResult> SetLimits(string cardId, [FromBody] SpendingLimits limits) => Ok(await _svc.SetSpendingLimitsAsync(cardId, limits));

    [HttpGet("{cardId}/transactions")]
    public async Task<IActionResult> Transactions(string cardId, [FromQuery] TransactionQuery q) => Ok(await _svc.GetCardTransactionsAsync(cardId, q));

    [HttpPost("authorize")]
    public async Task<IActionResult> Authorize([FromBody] AuthorizationRequest req) => Ok(await _svc.AuthorizeTransactionAsync(req));

    [HttpPost("{cardId}/load")]
    public async Task<IActionResult> Load(string cardId, [FromBody] LoadFundsRequest req) => Ok(await _svc.LoadFundsAsync(cardId, req));

    [HttpPost("{cardId}/unload")]
    public async Task<IActionResult> Unload(string cardId, [FromBody] UnloadFundsRequest req) => Ok(await _svc.UnloadFundsAsync(cardId, req));
}
