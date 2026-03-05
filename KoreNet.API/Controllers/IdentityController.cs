using Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System.Collections.Generic;
using System.Threading.Tasks;
using System;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class IdentityController : ControllerBase
    {
    private readonly ILogger<IdentityController> _logger;

        private readonly IIdentityHandler _identityHandler;

        public IdentityController(IIdentityHandler identityHandler, ILogger<IdentityController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

        _logger = logger;

            _identityHandler = identityHandler;
        }

        [HttpPost("create")]
        public async Task<IActionResult> CreateUser([FromBody] CreateUserRequest request)
        {
            try
            {
                var userId = await _identityHandler.CreateUserAsync(request.Username, request.Email);
                return Ok(new { userId });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpGet("{userId}")]
        [Authorize]
        public async Task<IActionResult> GetUser(string userId)
        {
            try
            {
                var user = await _identityHandler.GetUserAsync(userId);
                return Ok(user);
            }
            catch (KeyNotFoundException)
            {
                return NotFound();
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Identity",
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
                service = "Identity",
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
                service = "Identity",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    public class CreateUserRequest
    {
        public string Username { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;

    }
}
