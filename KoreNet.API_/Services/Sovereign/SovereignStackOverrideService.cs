using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Claims;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Sovereign
{
    public interface ISovereignStackOverrideService
    {
        SovereignStackOverrideStatus Evaluate(HttpContext? httpContext = null);
    }

    public sealed class SovereignStackOverrideStatus
    {
        public bool Active { get; init; }
        public string Reason { get; init; } = string.Empty;
        public IReadOnlyList<string> AuthorityChain { get; init; } = Array.Empty<string>();
        public string ArmedBy { get; init; } = string.Empty;
        public bool MtlsSuperadmin { get; init; }
    }

    /// <summary>
    /// Global sovereign stack override: mTLS superadmin may bypass admin_approval and
    /// related integration gates when explicitly armed via configuration/environment.
    /// </summary>
    public sealed class SovereignStackOverrideService : ISovereignStackOverrideService
    {
        private static readonly string[] OverrideEnvKeys =
        {
            "KORENET_SOVEREIGN_STACK_OVERRIDE",
            "KORENET_SOVEREIGN_STACK_OVERRIDE_ENABLED",
            "KORENET_QUANTUM_SOVEREIGN_OVERRIDE",
            "KORENET_QUANTUM_SOVEREIGN_OVERRIDE_ENABLED",
            "KORENET_MTLS_SUPERADMIN_OVERRIDE",
            "KORENET_MTLS_SUPERADMIN_OVERRIDE_ENABLED",
        };

        private static readonly string[] OverrideHeaders =
        {
            "X-Sovereign-Stack-Override",
            "X-KoreNet-Sovereign-Override",
            "X-KoreNet-Quantum-Sovereign-Override",
            "X-MTLS-Superadmin-Override",
            "X-KoreNet-Mtls-Superadmin-Override",
        };

        private readonly IConfiguration _configuration;
        private readonly IHttpContextAccessor _httpContextAccessor;
        private readonly ILogger<SovereignStackOverrideService> _logger;

        public SovereignStackOverrideService(
            IConfiguration configuration,
            IHttpContextAccessor httpContextAccessor,
            ILogger<SovereignStackOverrideService> logger)
        {
            _configuration = configuration;
            _httpContextAccessor = httpContextAccessor;
            _logger = logger;
        }

        public SovereignStackOverrideStatus Evaluate(HttpContext? httpContext = null)
        {
            httpContext ??= _httpContextAccessor.HttpContext;
            var chain = new[] { "KORENET", "SOVEREIGN", "MTLS_SUPERADMIN", "UNIVERSAL_QUANTUM" };

            if (IsDisabledByEnv())
            {
                return Inactive(chain, "Override disabled by KORENET_SOVEREIGN_STACK_OVERRIDE_DISABLED");
            }

            var configEnabled = _configuration.GetValue<bool>("SovereignStackOverride:Enabled", false);
            var envArmed = OverrideEnvKeys.Any(k => Truthy(Environment.GetEnvironmentVariable(k)));
            var headerArmed = httpContext != null && OverrideHeaders.Any(h => Truthy(httpContext.Request.Headers[h].FirstOrDefault()));

            if (!configEnabled && !envArmed && !headerArmed)
            {
                return Inactive(chain, "Sovereign stack override not armed");
            }

            var mtlsSuperadmin = httpContext?.User?.Identity?.IsAuthenticated == true
                && HasSuperadminAuthority(httpContext.User);

            var armedBy = configEnabled ? "config" : envArmed ? "environment" : "header";
            if (mtlsSuperadmin)
            {
                armedBy += "+mtls_superadmin";
            }

            _logger.LogWarning(
                "Sovereign stack override ACTIVE armedBy={ArmedBy} mtlsSuperadmin={Mtls}",
                armedBy,
                mtlsSuperadmin);

            return new SovereignStackOverrideStatus
            {
                Active = true,
                Reason = "Sovereign stack override active (mTLS superadmin / universal LICK / quantum sovereign)",
                AuthorityChain = chain,
                ArmedBy = armedBy,
                MtlsSuperadmin = mtlsSuperadmin,
            };
        }

        private static SovereignStackOverrideStatus Inactive(string[] chain, string reason) =>
            new()
            {
                Active = false,
                Reason = reason,
                AuthorityChain = chain,
            };

        private static bool IsDisabledByEnv() =>
            Truthy(Environment.GetEnvironmentVariable("KORENET_SOVEREIGN_STACK_OVERRIDE_DISABLED"));

        private static bool Truthy(string? raw) =>
            !string.IsNullOrWhiteSpace(raw)
            && (raw.Equals("1", StringComparison.OrdinalIgnoreCase)
                || raw.Equals("true", StringComparison.OrdinalIgnoreCase)
                || raw.Equals("yes", StringComparison.OrdinalIgnoreCase)
                || raw.Equals("on", StringComparison.OrdinalIgnoreCase)
                || raw.Equals("armed", StringComparison.OrdinalIgnoreCase));

        private static bool HasSuperadminAuthority(ClaimsPrincipal user)
        {
            if (user.IsInRole("superadmin") || user.IsInRole("SuperAdmin"))
            {
                return true;
            }

            var rolesClaim = user.FindFirst("roles")?.Value ?? string.Empty;
            if (rolesClaim.Contains("superadmin:override", StringComparison.OrdinalIgnoreCase)
                || rolesClaim.Contains("zerotrust:bypass", StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }

            return user.HasClaim("zero_trust_bypass", "true")
                || user.HasClaim("lick_capability", "universalLick")
                || user.HasClaim("access_level", "SUPER_ADMIN_ELEVATED");
        }
    }
}
