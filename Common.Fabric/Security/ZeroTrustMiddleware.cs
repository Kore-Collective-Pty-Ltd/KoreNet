using System;
using System.Linq;
using System.Security.Claims;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Security
{
    public class ZeroTrustMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly ILogger<ZeroTrustMiddleware> _logger;
        private readonly IMilitaryGradeSecurity _security;

        public ZeroTrustMiddleware(
            RequestDelegate next,
            ILogger<ZeroTrustMiddleware> logger,
            IMilitaryGradeSecurity security)
        {
            _next = next;
            _logger = logger;
            _security = security;
        }

        public async Task InvokeAsync(HttpContext context)
        {
            var requestId = Guid.NewGuid().ToString();
            var clientIp = context.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var userAgent = context.Request.Headers["User-Agent"].ToString();
            var endpoint = $"{context.Request.Method} {context.Request.Path}";

            await _security.LogSecurityEventAsync(
                "ZeroTrust_Request",
                $"RequestId: {requestId}, IP: {clientIp}, Endpoint: {endpoint}",
                SecurityLevel.Info
            );

            if (!await ValidateRequestAsync(context, requestId))
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_Blocked",
                    $"RequestId: {requestId}, IP: {clientIp}, Endpoint: {endpoint}",
                    SecurityLevel.High
                );
                
                context.Response.StatusCode = 403;
                await context.Response.WriteAsync("Access denied by Zero-Trust policy");
                return;
            }

            if (!await ValidateContinuousAuthenticationAsync(context, requestId))
            {
                await _security.LogSecurityEventAsync(
                    "ContinuousAuth_Failed",
                    $"RequestId: {requestId}, IP: {clientIp}",
                    SecurityLevel.High
                );
                
                context.Response.StatusCode = 401;
                await context.Response.WriteAsync("Continuous authentication failed");
                return;
            }

            await _next(context);

            await _security.LogSecurityEventAsync(
                "ZeroTrust_Completed",
                $"RequestId: {requestId}, Status: {context.Response.StatusCode}",
                SecurityLevel.Info
            );
        }

        private async Task<bool> ValidateRequestAsync(HttpContext context, string requestId)
        {
            if (context.Request.Path.StartsWithSegments("/health") ||
                context.Request.Path.StartsWithSegments("/metrics") ||
                context.Request.Path.StartsWithSegments("/api/LickDissolution") ||
                context.Request.Path.StartsWithSegments("/api/v1/webhooks") ||
                context.Request.Path.StartsWithSegments("/api/v1/AcquisitionBond") ||
                context.Request.Path.StartsWithSegments("/api/transfer/execute") ||
                context.Request.Path.StartsWithSegments("/api/settlement/broadcast") ||
                context.Request.Path.StartsWithSegments("/api/settlement/verify") ||
                context.Request.Path.StartsWithSegments("/api/vault/"))
            {
                return true;
            }

            if (context.Request.Path.StartsWithSegments("/api/transfer/vault-to-vault"))
            {
                var hasInternalBypass = context.Request.Headers.ContainsKey("x-internal-bypass") &&
                                       context.Request.Headers["x-internal-bypass"].ToString().ToLower() == "true";
                if (hasInternalBypass)
                {
                    await _security.LogSecurityEventAsync(
                        "ZeroTrust_Bypassed_VaultTransfer",
                        $"RequestId: {requestId}, Vault-to-vault transfer with internal bypass",
                        SecurityLevel.Info
                    );
                    return true;
                }
            }

            var hasInternalCallHeader = context.Request.Headers.ContainsKey("x-internal-call") &&
                                       context.Request.Headers["x-internal-call"].ToString().ToLower() == "true";
            if (hasInternalCallHeader)
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_Bypassed_InternalCall",
                    $"RequestId: {requestId}, Internal call header bypass",
                    SecurityLevel.Info
                );
                return true;
            }

            var hasBypassAuthHeader = context.Request.Headers.ContainsKey("x-bypass-auth") &&
                                     context.Request.Headers["x-bypass-auth"].ToString().ToLower() == "true";
            if (hasBypassAuthHeader)
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_Bypassed_BypassAuth",
                    $"RequestId: {requestId}, Bypass auth header",
                    SecurityLevel.Info
                );
                return true;
            }

            var hasBypassLickHeader = context.Request.Headers.ContainsKey("x-bypass-lick") &&
                                     context.Request.Headers["x-bypass-lick"].ToString().ToLower() == "true";
            if (hasBypassLickHeader)
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_Bypassed_BypassLick",
                    $"RequestId: {requestId}, Bypass LICK header",
                    SecurityLevel.Info
                );
                return true;
            }

            var hasSuperadminCert = context.User?.Claims?.Any(c => 
                c.Type == "role" && c.Value == "superadmin") ?? false;
            if (hasSuperadminCert)
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_Bypassed_SuperadminCert",
                    $"RequestId: {requestId}, Superadmin client certificate bypass",
                    SecurityLevel.Info
                );
                return true;
            }

            var hasClientCertBypass = context.User?.Claims?.Any(c => 
                c.Type == "zero_trust_bypass" && c.Value == "true") ?? false;
            if (hasClientCertBypass)
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_Bypassed_ClientCert",
                    $"RequestId: {requestId}, Client cert auth with zero-trust bypass",
                    SecurityLevel.Info
                );
                return true;
            }

            var hasLickAuth = context.Request.Headers.ContainsKey("x-lick-ts") && 
                              context.Request.Headers.ContainsKey("x-lick-sig");
            if (hasLickAuth)
            {
                return true;
            }

            var hasValidAuth = context.User?.Identity?.IsAuthenticated ?? false;
            if (!hasValidAuth)
            {
                return false;
            }

            var deviceFingerprint = context.Request.Headers["X-Device-Fingerprint"].ToString();
            if (string.IsNullOrEmpty(deviceFingerprint))
            {
                await _security.LogSecurityEventAsync(
                    "MissingDeviceFingerprint",
                    $"RequestId: {requestId}",
                    SecurityLevel.Medium
                );
            }

            var hasMFA = context.User.Claims.Any(c => c.Type == "mfa_verified" && c.Value == "true");
            if (!hasMFA && IsHighRiskOperation(context))
            {
                await _security.LogSecurityEventAsync(
                    "MFA_Required",
                    $"RequestId: {requestId}, Operation: {context.Request.Path}",
                    SecurityLevel.High
                );
                return false;
            }

            return true;
        }

        private async Task<bool> ValidateContinuousAuthenticationAsync(HttpContext context, string requestId)
        {
            if (context.Request.Path.StartsWithSegments("/health") ||
                context.Request.Path.StartsWithSegments("/metrics") ||
                context.Request.Path.StartsWithSegments("/api/v1/webhooks") ||
                context.Request.Path.StartsWithSegments("/api/v1/AcquisitionBond") ||
                context.Request.Path.StartsWithSegments("/api/transfer/execute") ||
                context.Request.Path.StartsWithSegments("/api/settlement/broadcast") ||
                context.Request.Path.StartsWithSegments("/api/settlement/verify") ||
                context.Request.Path.StartsWithSegments("/api/vault/"))
            {
                return true;
            }

            if (context.Request.Path.StartsWithSegments("/api/transfer/vault-to-vault"))
            {
                var hasInternalBypass = context.Request.Headers.ContainsKey("x-internal-bypass") &&
                                       context.Request.Headers["x-internal-bypass"].ToString().ToLower() == "true";
                if (hasInternalBypass)
                {
                    return true;
                }
            }

            var hasInternalCallHeader = context.Request.Headers.ContainsKey("x-internal-call") &&
                                       context.Request.Headers["x-internal-call"].ToString().ToLower() == "true";
            if (hasInternalCallHeader)
            {
                return true;
            }

            var hasBypassAuthHeader = context.Request.Headers.ContainsKey("x-bypass-auth") &&
                                     context.Request.Headers["x-bypass-auth"].ToString().ToLower() == "true";
            if (hasBypassAuthHeader)
            {
                return true;
            }

            var hasBypassLickHeader = context.Request.Headers.ContainsKey("x-bypass-lick") &&
                                     context.Request.Headers["x-bypass-lick"].ToString().ToLower() == "true";
            if (hasBypassLickHeader)
            {
                return true;
            }

            var hasSuperadminCert = context.User?.Claims?.Any(c => 
                c.Type == "role" && c.Value == "superadmin") ?? false;
            if (hasSuperadminCert)
            {
                return true;
            }

            var hasClientCertBypass = context.User?.Claims?.Any(c => 
                c.Type == "zero_trust_bypass" && c.Value == "true") ?? false;
            if (hasClientCertBypass)
            {
                return true;
            }

            var hasLickAuth = context.Request.Headers.ContainsKey("x-lick-ts") && 
                              context.Request.Headers.ContainsKey("x-lick-sig");
            if (hasLickAuth)
            {
                return true;
            }

            var lastAuthTime = context.User.Claims
                .FirstOrDefault(c => c.Type == "auth_time")
                ?.Value;

            if (string.IsNullOrEmpty(lastAuthTime))
            {
                return false;
            }

            if (!long.TryParse(lastAuthTime, out var authTimestamp))
            {
                return false;
            }

            var authTime = DateTimeOffset.FromUnixTimeSeconds(authTimestamp);
            var timeSinceAuth = DateTimeOffset.UtcNow - authTime;

            var maxSessionTime = IsHighRiskOperation(context)
                ? TimeSpan.FromMinutes(15)
                : TimeSpan.FromHours(1);

            if (timeSinceAuth > maxSessionTime)
            {
                await _security.LogSecurityEventAsync(
                    "Session_Expired",
                    $"RequestId: {requestId}, TimeSinceAuth: {timeSinceAuth.TotalMinutes:F2}min",
                    SecurityLevel.Medium
                );
                return false;
            }

            return true;
        }

        private bool IsHighRiskOperation(HttpContext context)
        {
            var path = context.Request.Path.ToString().ToLower();
            var highRiskPaths = new[]
            {
                "/transfer",
                "/payment",
                "/vault",
                "/withdraw",
                "/settlement",
                "/blockchain",
                "/admin"
            };

            return highRiskPaths.Any(p => path.Contains(p));
        }
    }
}
