using Common.Fabric.Services;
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
    public partial class WalletController : ControllerBase
    {
    private readonly ILogger<WalletController> _logger;
    private readonly IUniversalLickService _lickService;
    private readonly IUniversalVisibilityService _visibilityService;

        private readonly IWalletService _wallets;

        public WalletController(IWalletService wallets, ILogger<WalletController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

        _logger = logger;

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

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Wallet",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "Wallet",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Wallet",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    
    }
}
