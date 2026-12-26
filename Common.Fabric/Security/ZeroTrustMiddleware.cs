using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using System.Security.Claims;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Security
{
    /// <summary>
    /// Enforcement posture for the nginx <c>auth_request</c> sovereign-gate subrequest.
    /// </summary>
    public enum ZeroTrustGateProbeMode
    {
        /// <summary>Legacy: admit every gate probe unconditionally. Retained only for emergency rollback.</summary>
        Bypass = 0,

        /// <summary>Validate the probe and log what would be denied, but still admit it.</summary>
        Audit = 1,

        /// <summary>Validate the probe and deny when it fails.</summary>
        Enforce = 2,
    }

    public class ZeroTrustMiddleware
    {
        private const string GateProbePath = "/api/v1/fleet/zero-trust/validate";

        private readonly RequestDelegate _next;
        private readonly ILogger<ZeroTrustMiddleware> _logger;
        private readonly IMilitaryGradeSecurity _security;
        private readonly string[] _trustedCidrs;
        private readonly bool _universalMtlsEnabled;
        private readonly HashSet<string> _superadminFingerprints;
        private readonly bool _enabled;
        private readonly DateTime? _disabledUntil;
        private readonly IZeroTrustIpAllowlist? _ipAllowlist;
        private readonly ZeroTrustGateProbeMode _gateProbeMode;

        public ZeroTrustMiddleware(
            RequestDelegate next,
            ILogger<ZeroTrustMiddleware> logger,
            IMilitaryGradeSecurity security,
            IConfiguration configuration,
            IZeroTrustIpAllowlist? ipAllowlist = null)
        {
            _next = next;
            _logger = logger;
            _security = security;
            _ipAllowlist = ipAllowlist;
            _trustedCidrs = configuration.GetSection("ZeroTrust:TrustedCIDRs").Get<string[]>()
                ?? new[] { "10.224.0.0/16", "10.0.0.0/16", "10.244.0.0/16" };
            _universalMtlsEnabled = configuration.GetValue<bool>("ZeroTrust:UniversalMtlsEnabled", true);
            _enabled = configuration.GetValue<bool>("ZeroTrust:Enabled", true);
            _gateProbeMode = Enum.TryParse<ZeroTrustGateProbeMode>(
                configuration.GetValue<string>("ZeroTrust:GateProbeMode"), ignoreCase: true, out var probeMode)
                ? probeMode
                : ZeroTrustGateProbeMode.Audit;

            var disabledUntilRaw = configuration.GetValue<string>("ZeroTrust:DisabledUntil");
            if (!string.IsNullOrEmpty(disabledUntilRaw)
                && DateTime.TryParse(disabledUntilRaw, null, System.Globalization.DateTimeStyles.RoundtripKind, out var parsedUntil))
            {
                _disabledUntil = parsedUntil.ToUniversalTime();
            }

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
            var requestId = Guid.NewGuid().ToString("N");

            // Respect [AllowAnonymous] — standard ASP.NET Core auth-middleware convention.
            // Endpoints decorated with [AllowAnonymous] must never be blocked by ZeroTrust;
            // UseAuthorization() downstream already handles policy enforcement for non-anonymous callers.
            var endpoint = context.GetEndpoint();
            if (endpoint?.Metadata.GetMetadata<IAllowAnonymous>() != null)
            {
                _logger.LogDebug(
                    "ZeroTrust SKIPPED for [AllowAnonymous] endpoint. RequestId: {RequestId}, Path: {Path}",
                    requestId, context.Request.Path);
                await _next(context);
                return;
            }

            // Honour kill-switch: Enabled=false OR DisabledUntil future timestamp
            if (!_enabled || (_disabledUntil.HasValue && DateTime.UtcNow < _disabledUntil.Value))
            {
                _logger.LogWarning(
                    "ZeroTrust BYPASSED (disabled). DisabledUntil: {Until}, RequestId: {RequestId}, Path: {Path}",
                    _disabledUntil?.ToString("u") ?? "permanent",
                    requestId, context.Request.Path);
                await _next(context);
                return;
            }

            var isValid = await ValidateRequestAsync(context, requestId);

            // Staged rollout for the sovereign-gate probe. Under Bypass/Audit a failing
            // probe is still admitted so the gate cannot black-hole live traffic before
            // the denial volume has been reviewed.
            if (!isValid && IsSovereignGateProbe(context) && _gateProbeMode != ZeroTrustGateProbeMode.Enforce)
            {
                if (_gateProbeMode == ZeroTrustGateProbeMode.Audit)
                {
                    var auditIp = context.Request.Headers["X-Real-IP"].FirstOrDefault()
                                  ?? context.Request.Headers["X-Forwarded-For"].FirstOrDefault()?.Split(',')[0].Trim()
                                  ?? context.Connection.RemoteIpAddress?.ToString();
                    _logger.LogWarning(
                        "ZeroTrust gate probe WOULD BE DENIED under Enforce. RequestId: {RequestId}, ClientIp: {ClientIp}, OriginalUri: {OriginalUri}",
                        requestId, auditIp, context.Request.Headers["X-Original-URI"].FirstOrDefault());
                    await _security.LogSecurityEventAsync(
                        "ZeroTrust_GateProbeAudit",
                        $"RequestId: {requestId}, ClientIp: {auditIp}, OriginalUri: {context.Request.Headers["X-Original-URI"].FirstOrDefault()}",
                        SecurityLevel.High
                    );
                }

                isValid = true;
            }

            if (!isValid)
            {
                _logger.LogWarning("ZeroTrust request validation failed. RequestId: {RequestId}, Path: {Path}",
                    requestId, context.Request.Path);
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_RequestDenied",
                    $"RequestId: {requestId}, Path: {context.Request.Path}",
                    SecurityLevel.High
                );
                context.Response.StatusCode = StatusCodes.Status403Forbidden;
                await context.Response.WriteAsync("{\"error\":\"Access denied by zero-trust policy\"}");
                return;
            }

            var isContinuousAuthValid = await ValidateContinuousAuthenticationAsync(context, requestId);
            if (!isContinuousAuthValid)
            {
                _logger.LogWarning("ZeroTrust continuous authentication failed. RequestId: {RequestId}, Path: {Path}",
                    requestId, context.Request.Path);
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_ContinuousAuthFailed",
                    $"RequestId: {requestId}, Path: {context.Request.Path}",
                    SecurityLevel.High
                );
                context.Response.StatusCode = StatusCodes.Status401Unauthorized;
                await context.Response.WriteAsync("{\"error\":\"Re-authentication required\"}");
                return;
            }

            await _next(context);
        }

        private bool IsInTrustedCidr(IPAddress clientIp)
        {
            if (clientIp == null) return false;
            var ipBytes = clientIp.GetAddressBytes();
            if (clientIp.IsIPv4MappedToIPv6)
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

        private static bool IsFleetGovernancePath(HttpContext context)
        {
            var path = context.Request.Path;
            if (path.StartsWithSegments("/api/v1/fleet/health") ||
                path.StartsWithSegments("/api/v1/fleet/governance"))
            {
                return true;
            }

            if (HttpMethods.IsPost(context.Request.Method) &&
                path.StartsWithSegments("/api/v1/fleet/agents") &&
                path.Value?.Contains("/heartbeat", StringComparison.OrdinalIgnoreCase) == true)
            {
                return true;
            }

            return false;
        }

        private static bool IsSovereignOperationsHealthPath(HttpContext context)
        {
            if (SovereignStackOverridePolicy.IsSovereignStackHealthPath(context))
                return true;

            var path = context.Request.Path;
            if (!HttpMethods.IsGet(context.Request.Method))
                return false;

            return path.StartsWithSegments("/api/v1/sovereign/emergency-payroll/corridor/status") ||
                   path.StartsWithSegments("/api/v1/universal-accounts/health") ||
                   path.StartsWithSegments("/api/v1/universal-accounts/readiness") ||
                   SovereignStackOverridePolicy.IsUniversalLedgerBridgeHealthPath(path);
        }

        private static bool IsSovereignFailGateOperationsPath(HttpContext context) =>
            SovereignStackOverridePolicy.AllowsFailGateOperations(context);

        private static bool IsAdminConsolePath(HttpContext context)
        {
            var path = context.Request.Path;
            return path.StartsWithSegments("/api/v1/admin") ||
                   path.StartsWithSegments("/api/v1/usermanagement") ||
                   path.StartsWithSegments("/api/v1/approvals") ||
                   path.StartsWithSegments("/api/dashboard");
        }

        private static bool IsSovereignGateProbe(HttpContext context) =>
            context.Request.Path.StartsWithSegments(GateProbePath)
            && HttpMethods.IsGet(context.Request.Method);

        private static bool IsReadOnlyAgentHubPrincipal(HttpContext context)
        {
            var identity = context.User?.Identity as ClaimsIdentity;
            if (identity?.IsAuthenticated != true ||
                !string.Equals(identity.AuthenticationType, "AgentApiKey", StringComparison.Ordinal))
            {
                return false;
            }

            var endpointAcceptsAgentApiKey = context.GetEndpoint()?.Metadata
                .GetOrderedMetadata<IAuthorizeData>()
                .Any(data => (data.AuthenticationSchemes ?? string.Empty)
                    .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                    .Contains("AgentApiKey", StringComparer.Ordinal)) == true;

            return endpointAcceptsAgentApiKey &&
                   context.User.HasClaim("auth_method", "agent-api-key") &&
                   context.User.HasClaim(ClaimTypes.Role, "agent-hub-readonly") &&
                   context.User.HasClaim("permission", "hub.read");
        }

        private async Task<bool> ValidateRequestAsync(HttpContext context, string requestId)
        {
            if (context.Request.Path.StartsWithSegments("/api/v1/zero-trust/register-ip") &&
                HttpMethods.IsPost(context.Request.Method))
            {
                return true;
            }

            // The nginx auth_request subrequest is deliberately NOT short-circuited here.
            // It previously returned true whenever nginx stamped X-Zero-Trust-Probe, and again
            // on the connection IP - which on a subrequest is always the ingress controller pod,
            // inside a trusted CIDR. Either check admitted every request the gate was meant to
            // guard. Validation now proceeds normally so the probe is judged on the ORIGINAL
            // caller via X-Real-IP / X-Forwarded-For, as the endpoint contract requires.

            if (context.Request.Path.StartsWithSegments("/api/v1/zero-trust/validate-ip") &&
                HttpMethods.IsGet(context.Request.Method))
            {
                return true;
            }

            if (IsReadOnlyAgentHubPrincipal(context))
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_AgentHubReadOnly",
                    $"RequestId: {requestId}, authenticated AgentApiKey principal, path: {context.Request.Path}",
                    SecurityLevel.Info
                );
                return true;
            }

            if (TeamsEmbedStaticPathPolicy.IsAllowed(context) ||
                IsFleetGovernancePath(context) ||
                IsSovereignOperationsHealthPath(context) ||
                IsSovereignFailGateOperationsPath(context) ||
                (IsAdminConsolePath(context) && (context.User?.Identity?.IsAuthenticated ?? false)) ||
                context.Request.Path.StartsWithSegments("/health") ||
                context.Request.Path.StartsWithSegments("/ready") ||
                context.Request.Path.StartsWithSegments("/live") ||
                context.Request.Path.StartsWithSegments("/metrics") ||
                context.Request.Path.StartsWithSegments("/api/LickDissolution") ||
                context.Request.Path.StartsWithSegments("/api/v1/webhooks") ||
                context.Request.Path.StartsWithSegments("/api/v1/AcquisitionBond") ||
                context.Request.Path.StartsWithSegments("/api/v1/fx"))
            {
                return true;
            }

            // Allow requests from trusted cluster CIDRs (AKS internal pod/node traffic)
            // Also check X-Real-IP / X-Forwarded-For set by nginx ingress for external clients
            var clientIp = context.Connection.RemoteIpAddress;
            var realIpHeader = context.Request.Headers["X-Real-IP"].FirstOrDefault()
                            ?? context.Request.Headers["X-Forwarded-For"].FirstOrDefault()?.Split(',')[0].Trim();
            if (!string.IsNullOrEmpty(realIpHeader) && IPAddress.TryParse(realIpHeader, out var forwardedIp))
            {
                clientIp = forwardedIp;
            }
            if (clientIp != null && IsInTrustedCidr(clientIp))
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_TrustedCIDR",
                    $"RequestId: {requestId}, IP: {clientIp} in trusted CIDR, path: {context.Request.Path}",
                    SecurityLevel.Info
                );
                return true;
            }

            if (clientIp != null && _ipAllowlist != null && _ipAllowlist.IsAllowed(clientIp))
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_AllowedIP",
                    $"RequestId: {requestId}, IP: {clientIp} on allowlist, path: {context.Request.Path}",
                    SecurityLevel.Info
                );
                return true;
            }

            // Universal mTLS restricted to superadmin certificates only
            if (_universalMtlsEnabled)
            {
                var clientCert = context.Connection.ClientCertificate;
                if (clientCert != null)
                {
                    var thumbprint = clientCert.Thumbprint?.ToUpperInvariant() ?? "";
                    if (_superadminFingerprints.Contains(thumbprint))
                    {
                        if (clientCert.NotAfter >= DateTime.UtcNow)
                        {
                            await _security.LogSecurityEventAsync(
                                "ZeroTrust_SuperadminMtls",
                                $"RequestId: {requestId}, Subject: {clientCert.Subject}, Thumbprint: {thumbprint}",
                                SecurityLevel.Info
                            );
                            return true;
                        }
                        await _security.LogSecurityEventAsync(
                            "ZeroTrust_ExpiredSuperadminCert",
                            $"RequestId: {requestId}, Subject: {clientCert.Subject}, Expired: {clientCert.NotAfter}",
                            SecurityLevel.High
                        );
                    }
                    else
                    {
                        await _security.LogSecurityEventAsync(
                            "ZeroTrust_UntrustedCert",
                            $"RequestId: {requestId}, Subject: {clientCert.Subject}, Thumbprint: {thumbprint} not in superadmin list",
                            SecurityLevel.High
                        );
                    }
                }
            }

            // PRODUCTION: All client-controlled bypass headers have been removed for security
            // Vault-to-vault transfers now require proper authentication (LICK, JWT, or client cert)
            // x-internal-bypass, x-internal-call, x-bypass-auth, x-bypass-lick headers are no longer accepted

            var hasSuperadminCert= context.User?.Claims?.Any(c =>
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

            // Service agent certificates (e.g. Devin agent) are standard trusted identities
            var hasServiceAgentCert = context.User?.Claims?.Any(c =>
                c.Type == "role" && c.Value == "service-agent") ?? false;
            if (hasServiceAgentCert)
            {
                await _security.LogSecurityEventAsync(
                    "ZeroTrust_ServiceAgent_Authenticated",
                    $"RequestId: {requestId}, Service agent client certificate authenticated",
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
            // Machine callers (ServiceAuth service keys, LICK HMAC, webhook
            // signatures, portal sessions) cannot perform interactive MFA — the
            // per-service credential is the strong-auth factor. Exempt them from
            // the MFA leg; they remain bound by their scheme-scoped authorization
            // policies downstream. AgentApiKey is handled only for endpoints that
            // opt into its scheme above.
            var isMachinePrincipal = context.User.Claims.Any(c =>
                c.Type == "auth_method" &&
                (c.Value == "service-key" || c.Value == "lick-hmac"
                 || c.Value == "webhook-signature" || c.Value == "portal-session")) ||
                IsAppOnlyMachinePrincipal(context.User);
            if (!hasMFA && !isMachinePrincipal && IsHighRiskOperation(context))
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
            if (IsReadOnlyAgentHubPrincipal(context))
            {
                return true;
            }

            // The gate probe carries the caller's public IP in X-Real-IP, so the
            // trusted-CIDR check below can never pass for real external traffic.
            // Honour the same staged rollout as ValidateRequestAsync.
            if (IsSovereignGateProbe(context) && _gateProbeMode != ZeroTrustGateProbeMode.Enforce)
            {
                return true;
            }

            if (TeamsEmbedStaticPathPolicy.IsAllowed(context) ||
                IsFleetGovernancePath(context) ||
                IsSovereignOperationsHealthPath(context) ||
                IsSovereignFailGateOperationsPath(context) ||
                (IsAdminConsolePath(context) && (context.User?.Identity?.IsAuthenticated ?? false)) ||
                context.Request.Path.StartsWithSegments("/health") ||
                context.Request.Path.StartsWithSegments("/ready") ||
                context.Request.Path.StartsWithSegments("/live") ||
                context.Request.Path.StartsWithSegments("/metrics") ||
                context.Request.Path.StartsWithSegments("/api/LickDissolution") ||
                context.Request.Path.StartsWithSegments("/api/v1/webhooks") ||
                context.Request.Path.StartsWithSegments("/api/v1/AcquisitionBond") ||
                context.Request.Path.StartsWithSegments("/api/v1/fx"))
            {
                return true;
            }

            // Allow requests from trusted cluster CIDRs (AKS internal pod/node traffic)
            // Also check X-Real-IP / X-Forwarded-For set by nginx ingress for external clients
            var clientIp = context.Connection.RemoteIpAddress;
            var realIpHeader = context.Request.Headers["X-Real-IP"].FirstOrDefault()
                            ?? context.Request.Headers["X-Forwarded-For"].FirstOrDefault()?.Split(',')[0].Trim();
            if (!string.IsNullOrEmpty(realIpHeader) && IPAddress.TryParse(realIpHeader, out var forwardedIp))
            {
                clientIp = forwardedIp;
            }
            if (clientIp != null && IsInTrustedCidr(clientIp))
            {
                return true;
            }

            // Universal mTLS restricted to superadmin certificates only
            if (_universalMtlsEnabled && context.Connection.ClientCertificate != null)
            {
                var thumbprint = context.Connection.ClientCertificate.Thumbprint?.ToUpperInvariant() ?? "";
                if (_superadminFingerprints.Contains(thumbprint)
                    && context.Connection.ClientCertificate.NotAfter >= DateTime.UtcNow)
                {
                    return true;
                }
            }

            // PRODUCTION: All client-controlled bypass headers have been removed for security
            // Vault-to-vault transfers now require proper authentication (LICK, JWT, or client cert)
            // x-internal-bypass, x-internal-call, x-bypass-auth, x-bypass-lick headers are no longer accepted

            var hasSuperadminCert = context.User?.Claims?.Any(c =>
                c.Type == "role" && c.Value == "superadmin") ?? false;
            if (hasSuperadminCert)
            {
                return true;
            }

            // Service agent certificates (e.g. Devin agent) are standard trusted identities
            var hasServiceAgentCert = context.User?.Claims?.Any(c =>
                c.Type == "role" && c.Value == "service-agent") ?? false;
            if (hasServiceAgentCert)
            {
                return true;
            }

            var hasClientCertBypass = context.User?.Claims?.Any(c =>
                c.Type == "zero_trust_bypass" && c.Value == "true") ?? false;
            if (hasClientCertBypass)
            {
                return true;
            }

            var isAppOnlyMachinePrincipal = IsAppOnlyMachinePrincipal(context.User);
            if (isAppOnlyMachinePrincipal)
            {
                var expiryValue = context.User?.Claims
                    .FirstOrDefault(c => c.Type == "exp")
                    ?.Value;
                if (long.TryParse(expiryValue, out var expiryTimestamp))
                {
                    var expiresAt = DateTimeOffset.FromUnixTimeSeconds(expiryTimestamp);
                    if (expiresAt > DateTimeOffset.UtcNow)
                    {
                        return true;
                    }

                    await _security.LogSecurityEventAsync(
                        "Session_Expired",
                        $"RequestId: {requestId}, machine credential expired at {expiresAt:O}",
                        SecurityLevel.Medium
                    );
                    return false;
                }
            }

            // Machine principals (ServiceAuth service keys, LICK HMAC, webhook
            // signatures, portal sessions) authenticate per-request — there is no
            // session and no auth_time claim. The credential itself is the
            // continuous proof; exempt them from session-age evaluation so removing
            // the Program.cs money-path UseWhen exclusions does not 401 every
            // service-to-service call. AgentApiKey is handled only for endpoints
            // that opt into its scheme above.
            var isMachinePrincipal = context.User?.Claims?.Any(c =>
                c.Type == "auth_method" &&
                (c.Value == "service-key" || c.Value == "lick-hmac"
                 || c.Value == "webhook-signature" || c.Value == "portal-session")) ?? false;
            if (isMachinePrincipal)
            {
                return true;
            }

            var isAppOnlyMachinePrincipal = IsAppOnlyMachinePrincipal(context.User);
            if (isAppOnlyMachinePrincipal)
            {
                var expiryValue = context.User?.Claims
                    .FirstOrDefault(c => c.Type == "exp")
                    ?.Value;
                if (long.TryParse(expiryValue, out var expiryTimestamp))
                {
                    var expiresAt = DateTimeOffset.FromUnixTimeSeconds(expiryTimestamp);
                    if (expiresAt > DateTimeOffset.UtcNow)
                    {
                        return true;
                    }

                    await _security.LogSecurityEventAsync(
                        "Session_Expired",
                        $"RequestId: {requestId}, machine credential expired at {expiresAt:O}",
                        SecurityLevel.Medium
                    );
                    return false;
                }
            }

            var lastAuthTime = context.User?.Claims
                .FirstOrDefault(c => c.Type == "auth_time")
                ?.Value;
            if (string.IsNullOrEmpty(lastAuthTime) && isAppOnlyMachinePrincipal)
            {
                lastAuthTime = context.User?.Claims
                    .FirstOrDefault(c => c.Type == "iat")
                    ?.Value;
            }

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

        private static bool IsAppOnlyMachinePrincipal(ClaimsPrincipal? user)
        {
            if (user?.Identity?.IsAuthenticated != true)
                return false;
            if (user.HasClaim("idtyp", "app"))
                return true;
            var hasClientCredentialIdentity = user.Claims.Any(c => c.Type == "appid" || c.Type == "azp");
            var hasDelegatedScopes = user.Claims.Any(c => c.Type == "scp");
            return hasClientCredentialIdentity && !hasDelegatedScopes;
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
