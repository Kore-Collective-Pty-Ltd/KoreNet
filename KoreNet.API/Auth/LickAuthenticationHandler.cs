using System;
using System.Security.Claims;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Primitives;
using Microsoft.Net.Http.Headers;

namespace KoreNet.API.Auth
{
    /// <summary>
    /// LICK HMAC authentication scheme (service/machine callers).
    ///
    /// Validates the X-Lick-Sig / X-Lick-Ts headers used across the fleet
    /// (see Common.Fabric.Security.ILickSigner): HMAC-SHA256 over
    /// "{canonicalBody}\n{timestamp}" with the configured LICK key and a
    /// bounded timestamp skew. On success issues a service principal with
    /// auth_method=lick — it carries no user permissions, so it can only
    /// satisfy endpoints that opt into this scheme.
    ///
    /// Additive like AgentApiKey: missing headers return NoResult so the
    /// JWT bearer scheme still gets its chance; a presented-but-invalid
    /// signature Fails this scheme only.
    /// </summary>
    public sealed class LickAuthenticationHandler
        : AuthenticationHandler<AuthenticationSchemeOptions>
    {
        public const string SchemeName = "Lick";

        private readonly ILickSigner _lickSigner;
        private readonly IFleetAgentLickKeyProvider? _fleetAgentKeys;

        public LickAuthenticationHandler(
            IOptionsMonitor<AuthenticationSchemeOptions> options,
            ILoggerFactory logger,
            System.Text.Encodings.Web.UrlEncoder encoder,
            ILickSigner lickSigner,
            IFleetAgentLickKeyProvider? fleetAgentKeys = null)
            : base(options, logger, encoder)
        {
            _lickSigner = lickSigner;
            _fleetAgentKeys = fleetAgentKeys;
        }

        protected override async Task<AuthenticateResult> HandleAuthenticateAsync()
        {
            var sig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var tsRaw = Request.Headers["x-lick-ts"].FirstOrDefault();
            if (string.IsNullOrEmpty(sig) || string.IsNullOrEmpty(tsRaw))
                return AuthenticateResult.NoResult();

            if (!long.TryParse(tsRaw, out var ts))
                return AuthenticateResult.Fail("LICK timestamp is not a unix-seconds integer.");

            var body = await ReadBodyAsync();
            var agent = Request.Headers["x-lick-agent"].FirstOrDefault()
                ?? Request.Headers["x-lick-variant"].FirstOrDefault()
                ?? "lick-service";

            // Fleet self-heartbeats are required to be per-agent signed. Resolve
            // the agent-specific key first; the legacy shared key remains only as
            // a migration fallback for services that have not yet been re-keyed.
            var perAgentKey = _fleetAgentKeys is null
                ? null
                : await _fleetAgentKeys.TryGetKeyAsync(agent, Request.HttpContext.RequestAborted);

            // Fleet heartbeat ingress is the per-agent attestation boundary.
            // For that route the path identity, signer identity and registry
            // identity must agree, and the legacy fleet-wide key is not a valid
            // fallback. Other pre-existing LICK callers retain the migration
            // fallback below until they are separately re-keyed.
            var pathParts = (Request.Path.Value ?? string.Empty).Split('/', StringSplitOptions.RemoveEmptyEntries);
            var isFleetHeartbeat = pathParts.Length == 6 &&
                string.Equals(pathParts[0], "api", StringComparison.OrdinalIgnoreCase) &&
                string.Equals(pathParts[1], "v1", StringComparison.OrdinalIgnoreCase) &&
                string.Equals(pathParts[2], "fleet", StringComparison.OrdinalIgnoreCase) &&
                string.Equals(pathParts[3], "agents", StringComparison.OrdinalIgnoreCase) &&
                string.Equals(pathParts[5], "heartbeat", StringComparison.OrdinalIgnoreCase);

            if (isFleetHeartbeat)
            {
                var pathAgent = Uri.UnescapeDataString(pathParts[4]);
                if (!string.Equals(pathAgent, agent, StringComparison.OrdinalIgnoreCase))
                    return AuthenticateResult.Fail("Fleet heartbeat signer identity does not match the path agent identity.");
                if (perAgentKey is null)
                    return AuthenticateResult.Fail("Fleet heartbeat requires a resolvable per-agent LICK key.");
            }

            if (perAgentKey is not null)
            {
                var skewSeconds = int.TryParse(
                    Environment.GetEnvironmentVariable("LICK_TIMESTAMP_SKEW_SECS"), out var configuredSkew)
                    ? configuredSkew
                    : 120;
                var delta = Math.Abs(DateTimeOffset.UtcNow.ToUnixTimeSeconds() - ts);
                if (delta > skewSeconds)
                    return AuthenticateResult.Fail("Per-agent LICK timestamp is outside the allowed skew.");

                var canonical = LickHmac.Canonicalize(body);
                var expected = LickHmac.ComputeHexHmac(canonical, tsRaw, perAgentKey);
                if (!LickHmac.EqualsSig(expected, sig))
                    return AuthenticateResult.Fail("Per-agent LICK signature verification failed.");
            }
            else if (!isFleetHeartbeat && !_lickSigner.Verify(body, ts, sig))
            {
                return AuthenticateResult.Fail("LICK signature verification failed.");
            }

            var identity = new ClaimsIdentity(SchemeName);
            identity.AddClaim(new Claim(ClaimTypes.Name, agent));
            identity.AddClaim(new Claim("auth_method", "lick-hmac"));
            identity.AddClaim(new Claim("service_name", agent));
            identity.AddClaim(new Claim(ClaimTypes.Role, "service"));

            return AuthenticateResult.Success(
                new AuthenticationTicket(new ClaimsPrincipal(identity), SchemeName));
        }

        private async Task<string> ReadBodyAsync()
        {
            if (Request.ContentLength is null or 0 ||
                !HttpMethods.IsPost(Request.Method) &&
                !HttpMethods.IsPut(Request.Method) &&
                !HttpMethods.IsPatch(Request.Method))
            {
                return string.Empty;
            }

            Request.EnableBuffering();
            using var reader = new StreamReader(Request.Body, Encoding.UTF8, leaveOpen: true);
            var body = await reader.ReadToEndAsync();
            Request.Body.Position = 0;
            return body;
        }
    }
}
