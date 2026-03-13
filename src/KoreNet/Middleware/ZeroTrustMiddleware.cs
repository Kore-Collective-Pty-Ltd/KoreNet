using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Linq;
using System.Net;
using System.Threading.Tasks;

namespace KoreNet.Middleware
{
    public class ZeroTrustMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly ILogger<ZeroTrustMiddleware> _logger;
        private readonly bool _enabled;
        private readonly string[] _allowedIPs;

        public ZeroTrustMiddleware(
            RequestDelegate next,
            IConfiguration configuration,
            ILogger<ZeroTrustMiddleware> logger)
        {
            _next = next;
            _logger = logger;
            _enabled = configuration.GetValue<bool>("ZeroTrust:Enabled", false);
            _allowedIPs = configuration.GetSection("ZeroTrust:AllowedIPs").Get<string[]>() ?? Array.Empty<string>();
        }

        public async Task InvokeAsync(HttpContext context)
        {
            if (!_enabled)
            {
                await _next(context);
                return;
            }

            // Skip health/metrics endpoints
            if (context.Request.Path.StartsWithSegments("/health") ||
                context.Request.Path.StartsWithSegments("/metrics"))
            {
                await _next(context);
                return;
            }

            var clientIp = GetClientIpAddress(context);
            if (clientIp == null)
            {
                _logger.LogWarning("ZeroTrust: Unable to determine client IP address for {Path}",
                    context.Request.Path);
                context.Response.StatusCode = StatusCodes.Status403Forbidden;
                return;
            }

            // Validate IP allowlist if configured
            if (_allowedIPs.Length > 0)
            {
                var ipString = clientIp.ToString();
                if (!_allowedIPs.Contains(ipString))
                {
                    _logger.LogWarning("ZeroTrust: IP {ClientIp} not in allowlist for {Path}",
                        ipString, context.Request.Path);
                    context.Response.StatusCode = StatusCodes.Status403Forbidden;
                    return;
                }
            }

            // Validate authentication
            var isAuthenticated = context.User?.Identity?.IsAuthenticated ?? false;
            if (!isAuthenticated)
            {
                _logger.LogWarning("ZeroTrust: Unauthenticated request from {ClientIp} to {Path}",
                    clientIp, context.Request.Path);
                context.Response.StatusCode = StatusCodes.Status401Unauthorized;
                return;
            }

            await _next(context);
        }

        private IPAddress? GetClientIpAddress(HttpContext context)
        {
            var forwardedFor = context.Request.Headers["X-Forwarded-For"].FirstOrDefault();
            if (!string.IsNullOrEmpty(forwardedFor))
            {
                var ips = forwardedFor.Split(',', StringSplitOptions.RemoveEmptyEntries);
                if (ips.Length > 0 && IPAddress.TryParse(ips[0].Trim(), out var forwardedIp))
                {
                    return forwardedIp;
                }
            }

            var realIp = context.Request.Headers["X-Real-IP"].FirstOrDefault();
            if (!string.IsNullOrEmpty(realIp) && IPAddress.TryParse(realIp, out var parsedRealIp))
            {
                return parsedRealIp;
            }

            return context.Connection.RemoteIpAddress;
        }
    }
}
