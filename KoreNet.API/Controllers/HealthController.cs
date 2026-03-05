using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class HealthController : ControllerBase
    {
        private readonly ILogger<HealthController> _logger;

        public HealthController(ILogger<HealthController> logger)
        {
            _logger = logger;
        }

        [HttpGet]
        [AllowAnonymous]
        public IActionResult Get()
        {
            return Ok(new
            {
                status = "healthy",
                timestamp = DateTime.UtcNow,
                service = "KoreNet API"
            });
        }

        [HttpGet("zerotrust")]
        [Authorize(Policy = "ZeroTrust")]
        public IActionResult ZeroTrust()
        {
            var user = User;
            var claims = user.Claims.Select(c => new { c.Type, c.Value }).ToList();
            
            _logger.LogInformation("Zero-Trust health check accessed successfully");
            
            return Ok(new
            {
                status = "authenticated",
                timestamp = DateTime.UtcNow,
                message = "Zero-Trust authentication successful",
                authentication = new
                {
                    hasJwt = user.HasClaim(c => c.Type == "roles"),
                    hasCertificate = user.HasClaim(c => c.Type == "client_cert_auth"),
                    userName = user.Identity?.Name,
                    isAuthenticated = user.Identity?.IsAuthenticated ?? false
                },
                claims = claims
            });
        }

    }
}
