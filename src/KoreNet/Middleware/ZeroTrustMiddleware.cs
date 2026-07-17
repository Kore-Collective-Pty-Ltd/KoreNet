using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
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
        private readonly string[] _trustedCidrs;
        private readonly bool _universalMtlsEnabled;
        private readonly HashSet<string> _superadminFingerprints;

        public ZeroTrustMiddleware(
            RequestDelegate next,
            IConfiguration configuration,
            ILogger<ZeroTrustMiddleware> logger)
        {
            _next = next;
            _logger = logger;
            _enabled = configuration.GetValue<bool>("ZeroTrust:Enabled", false);
            _allowedIPs = configuration.GetSection("ZeroTrust:AllowedIPs").Get<string[]>() ?? Array.Empty<string>();
            _trustedCidrs = configuration.GetSection("ZeroTrust:TrustedCIDRs").Get<string[]>()
                ?? new[] { "10.224.0.0/16", "10.0.0.0/16", "10.244.0.0/16" };
            _universalMtlsEnabled = configuration.GetValue<bool>("ZeroTrust:UniversalMtlsEnabled", true);

            _superadminFingerprints = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var trustedCerts = configuration.GetSection("ZeroTrust:mTLS:TrustedCertificates").GetChildren();
            foreach (var cert in trustedCerts)
            {
                var role = cert["role"];
                var fingerprint = cert["fingerprint"];
                if (string.Equals(role, "superadmin", StringComparison.OrdinalIgnoreCase)
                    && !string.IsNullOrEmpty(fingerprint))
                {
                    _superadminFingerprints.Add(fingerprint.Replace(":", "").ToUpperInvariant());
                }
            }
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

            // Allow requests from trusted cluster CIDRs (AKS internal pod/node traffic)
            if (IsInTrustedCidr(clientIp))
            {
                await _next(context);
                return;
            }

            // Universal mTLS restricted to superadmin certificates only
            if (_universalMtlsEnabled)
            {
                var clientCert = context.Connection.ClientCertificate;
                if (clientCert != null)
                {
                    var thumbprint = clientCert.Thumbprint?.ToUpperInvariant() ?? "";
                    if (_superadminFingerprints.Contains(thumbprint) && clientCert.NotAfter >= DateTime.UtcNow)
                    {
                        _logger.LogInformation("ZeroTrust: Superadmin mTLS authenticated {Subject} for {Path}",
                            clientCert.Subject, context.Request.Path);
                        await _next(context);
                        return;
                    }
                    _logger.LogWarning("ZeroTrust: Client cert {Subject} ({Thumbprint}) not in superadmin list for {Path}",
                        clientCert.Subject, thumbprint, context.Request.Path);
                }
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

        private bool IsInTrustedCidr(IPAddress clientIp)
        {
            if (clientIp == null) return false;
            var ipBytes = clientIp.GetAddressBytes();
            if (clientIp.IsIPv6MappedToIPv4)
                ipBytes = clientIp.MapToIPv4().GetAddressBytes();

            foreach (var cidr in _trustedCidrs)
            {
                var parts = cidr.Split('/');
                if (parts.Length != 2) continue;
                if (!IPAddress.TryParse(parts[0], out var network)) continue;
                if (!int.TryParse(parts[1], out var prefixLen)) continue;

                var netBytes = network.GetAddressBytes();
                if (netBytes.Length != ipBytes.Length) continue;

                var match = true;
                var bitsLeft = prefixLen;
                for (int i = 0; i < netBytes.Length && bitsLeft > 0; i++)
                {
                    var mask = (byte)(bitsLeft >= 8 ? 0xFF : (0xFF << (8 - bitsLeft)));
                    if ((ipBytes[i] & mask) != (netBytes[i] & mask))
                    {
                        match = false;
                        break;
                    }
                    bitsLeft -= 8;
                }
                if (match) return true;
            }
            return false;
        }
    }
}
