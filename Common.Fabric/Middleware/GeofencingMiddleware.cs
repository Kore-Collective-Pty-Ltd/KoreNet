using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging;
using Common.Fabric.Configuration;
using System.Net;

namespace Common.Fabric.Middleware
{
    public class GeofencingMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly IOptionsMonitor<GovernanceOptions> _governanceOptions;
        private readonly ILogger<GeofencingMiddleware> _logger;

        public GeofencingMiddleware(
            RequestDelegate next,
            IOptionsMonitor<GovernanceOptions> governanceOptions,
            ILogger<GeofencingMiddleware> logger)
        {
            _next = next;
            _governanceOptions = governanceOptions;
            _logger = logger;
        }

        public async Task InvokeAsync(HttpContext context)
        {
            var governance = _governanceOptions.CurrentValue;

            if (governance.Risk.Geofencing.Any())
            {
                var clientIp = GetClientIpAddress(context);
                var countryCode = await GetCountryCodeFromIp(clientIp);

                if (!string.IsNullOrEmpty(countryCode) && !governance.Risk.Geofencing.Contains(countryCode))
                {
                    _logger.LogWarning("Request blocked due to geofencing. IP: {ClientIp}, Country: {CountryCode}", clientIp, countryCode);
                    context.Response.StatusCode = 403;
                    await context.Response.WriteAsync("Access denied due to geographic restrictions");
                    return;
                }
            }

            await _next(context);
        }

        private string GetClientIpAddress(HttpContext context)
        {
            var ipAddress = context.Request.Headers["CF-Connecting-IP"].FirstOrDefault() ??
                           context.Request.Headers["X-Forwarded-For"].FirstOrDefault() ??
                           context.Connection.RemoteIpAddress?.ToString();

            return ipAddress ?? "unknown";
        }

        private async Task<string> GetCountryCodeFromIp(string ipAddress)
        {
            return await Task.FromResult("US"); // Default for demo
        }
    }
}
