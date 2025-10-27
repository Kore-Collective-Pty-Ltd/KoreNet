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

            var remoteIp = GetClientIpAddress(context);
            
            if (remoteIp == null)
            {
                _logger.LogWarning("Zero-Trust: Unable to determine client IP address");
                context.Response.StatusCode = StatusCodes.Status403Forbidden;
                await context.Response.WriteAsync("Access denied: Unable to determine client IP");
                return;
            }

            var remoteIpString = remoteIp.ToString();
            
            if (!_allowedIPs.Contains(remoteIpString))
            {
                _logger.LogWarning(
                    "Zero-Trust: Access denied for IP {RemoteIP}. Allowed IPs: {AllowedIPs}",
                    remoteIpString,
                    string.Join(", ", _allowedIPs));
                
                context.Response.StatusCode = StatusCodes.Status403Forbidden;
                await context.Response.WriteAsync($"Access denied: IP {remoteIpString} is not whitelisted");
                return;
            }

            _logger.LogInformation(
                "Zero-Trust: Access granted for whitelisted IP {RemoteIP}",
                remoteIpString);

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
