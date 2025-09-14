using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Models;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("wallets")]
    public class WalletController : ControllerBase
    {
        private readonly IWalletService _wallets;

        public WalletController(IWalletService wallets)
        {
            _wallets = wallets;
        }

        [HttpPost]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> Create([FromBody] WalletCreateRequest req, CancellationToken ct)
        {
            try
            {
                var idem = Request.Headers["x-idempotency-key"].ToString();
                var w = await _wallets.CreateAsync(req, string.IsNullOrWhiteSpace(idem) ? null : idem, ct);
                Response.Headers["Location"] = $"/wallets/{w.Id}";
                return Created($"/wallets/{w.Id}", w);
            }
            catch (ArgumentException ex)
            {
                return UnprocessableEntity(new { code = "VALIDATION_ERROR", message = ex.Message, errors = new[] { new { field = "addressOrLabel", message = ex.Message, code = "invalid" } } });
            }
        }

        [HttpGet]
        [Authorize(Policy = "KoreVaultRead")]
        public async Task<IActionResult> List([FromQuery] int page = 1, [FromQuery] int perPage = 25, [FromQuery] WalletChain? chain = null, [FromQuery] WalletStatus? status = null, CancellationToken ct = default)
        {
            var res = await _wallets.ListAsync(page, perPage, chain, status, ct);
            return Ok(res);
        }

        [HttpGet("{walletId:guid}")]
        [Authorize(Policy = "KoreVaultRead")]
        public async Task<IActionResult> Get([FromRoute] Guid walletId, CancellationToken ct)
        {
            var w = await _wallets.GetAsync(walletId, ct);
            if (w == null) return NotFound(new { code = "WALLET_NOT_FOUND", message = "Wallet not found" });
            return Ok(w);
        }

        [HttpPatch("{walletId:guid}")]
        [Authorize(Policy = "KoreVaultWrite")]
        public async Task<IActionResult> Patch([FromRoute] Guid walletId, [FromBody] WalletPatchRequest req, CancellationToken ct)
        {
            try
            {
                var w = await _wallets.PatchAsync(walletId, req, ct);
                if (w == null) return NotFound(new { code = "WALLET_NOT_FOUND", message = "Wallet not found" });
                return Ok(w);
            }
            catch (ArgumentException ex)
            {
                return UnprocessableEntity(new { code = "VALIDATION_ERROR", message = ex.Message, errors = new[] { new { field = "addressOrLabel", message = ex.Message, code = "invalid" } } });
            }
        }
    }
}
