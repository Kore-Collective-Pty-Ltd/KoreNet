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

        /// <summary>
        /// Returns the client IP address using the connection's RemoteIpAddress.
        ///
        /// This deliberately does NOT read X-Forwarded-For or X-Real-IP headers
        /// because those are client-spoofable and would allow an attacker to bypass
        /// the IP allowlist. If the service runs behind a reverse proxy, configure
        /// ASP.NET Core's ForwardedHeadersMiddleware with KnownProxies/KnownNetworks
        /// so that RemoteIpAddress is rewritten to the real client IP by a trusted
        /// middleware layer before this one runs.
        /// </summary>
        private IPAddress? GetClientIpAddress(HttpContext context)
        {
            return context.Connection.RemoteIpAddress;
        }
    }
}
