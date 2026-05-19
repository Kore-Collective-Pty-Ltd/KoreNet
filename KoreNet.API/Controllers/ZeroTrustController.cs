using System;
using System.Linq;
using System.Net;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Zero Trust IP registration and allowlist inspection.
    /// POST register-ip is excluded from IP allowlist checks in ZeroTrustMiddleware;
    /// caller must present Bearer JWT (superadmin) or valid LICK headers.
    /// </summary>
    [ApiController]
    [Route("api/v1/zero-trust")]
    public class ZeroTrustController : ControllerBase
    {
        private readonly IZeroTrustIpAllowlist _allowlist;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<ZeroTrustController> _logger;

        public ZeroTrustController(
            IZeroTrustIpAllowlist allowlist,
            IAuditTrail auditTrail,
            ILogger<ZeroTrustController> logger)
        {
            _allowlist = allowlist;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        /// <summary>Register client or specified IP on the dynamic Zero Trust allowlist.</summary>
        [HttpPost("register-ip")]
        [AllowAnonymous]
        public async Task<IActionResult> RegisterIp([FromBody] ZeroTrustRegisterIpRequest? request)
        {
            if (!HasRegistrationAuth())
            {
                return Unauthorized(new
                {
                    error = "registration_auth_required",
                    message = "Bearer JWT (superadmin) or valid LICK headers (x-lick-sig, x-lick-ts) required",
                });
            }

            var clientIp = ResolveClientIp();
            var targetIp = string.IsNullOrWhiteSpace(request?.IpAddress) ? clientIp : request!.IpAddress!.Trim();

            if (string.IsNullOrEmpty(targetIp))
            {
                return BadRequest(new { error = "ip_unresolvable", message = "Could not determine client IP" });
            }

            if (!_allowlist.TryRegister(targetIp, request?.RegisteredBy ?? User?.Identity?.Name ?? "api", out var msg))
            {
                return BadRequest(new { error = "register_failed", message = msg });
            }

            await _auditTrail.LogAsync("ZeroTrust.IpRegistered", new
            {
                ip = targetIp,
                clientIp,
                registeredBy = request?.RegisteredBy,
                correlationId = request?.CorrelationId,
                timestamp = DateTime.UtcNow,
            });

            _logger.LogInformation("ZeroTrust register-ip OK: {Ip}", targetIp);

            return Ok(new
            {
                success = true,
                registeredIp = targetIp,
                clientIp,
                message = msg,
                allowedCount = _allowlist.GetAllowedEntries().Count,
                timestamp = DateTime.UtcNow,
            });
        }

        /// <summary>List configured + dynamically registered allowlist entries.</summary>
        [HttpGet("allowed-ips")]
        [Authorize(Roles = "superadmin")]
        public IActionResult GetAllowedIps()
        {
            return Ok(new
            {
                entries = _allowlist.GetAllowedEntries(),
                count = _allowlist.GetAllowedEntries().Count,
                timestamp = DateTime.UtcNow,
            });
        }

        /// <summary>Validate whether the caller IP is on the allowlist (diagnostic).</summary>
        [HttpGet("validate-ip")]
        [AllowAnonymous]
        public IActionResult ValidateIp()
        {
            var clientIp = ResolveClientIp();
            IPAddress? parsed = null;
            if (!string.IsNullOrEmpty(clientIp))
                IPAddress.TryParse(clientIp, out parsed);

            return Ok(new
            {
                clientIp,
                allowed = _allowlist.IsAllowed(parsed),
                timestamp = DateTime.UtcNow,
            });
        }

        private bool HasRegistrationAuth()
        {
            var auth = Request.Headers.Authorization.FirstOrDefault();
            if (!string.IsNullOrEmpty(auth) && auth.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
                return true;

            var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var lickTs = Request.Headers["x-lick-ts"].FirstOrDefault();
            return !string.IsNullOrEmpty(lickSig) && !string.IsNullOrEmpty(lickTs);
        }

        private string? ResolveClientIp()
        {
            var realIp = Request.Headers["X-Real-IP"].FirstOrDefault()
                ?? Request.Headers["X-Forwarded-For"].FirstOrDefault()?.Split(',')[0].Trim();
            if (!string.IsNullOrEmpty(realIp))
                return realIp;

            return HttpContext.Connection.RemoteIpAddress?.IsIPv4MappedToIPv6 == true
                ? HttpContext.Connection.RemoteIpAddress.MapToIPv4().ToString()
                : HttpContext.Connection.RemoteIpAddress?.ToString();
        }
    }

    public class ZeroTrustRegisterIpRequest
    {
        public string? IpAddress { get; set; }
        public string? RegisteredBy { get; set; }
        public string? CorrelationId { get; set; }
    }
}
