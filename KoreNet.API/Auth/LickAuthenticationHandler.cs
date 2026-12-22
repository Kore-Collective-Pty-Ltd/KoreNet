using System;
using System.Security.Claims;
using System.Text;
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
        private readonly ILickKeyService _lickKeyService;

        public LickAuthenticationHandler(
            IOptionsMonitor<AuthenticationSchemeOptions> options,
            ILoggerFactory logger,
            System.Text.Encodings.Web.UrlEncoder encoder,
            ILickSigner lickSigner,
            ILickKeyService lickKeyService)
            : base(options, logger, encoder)
        {
            _lickSigner = lickSigner;
            _lickKeyService = lickKeyService;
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
            // Per-agent validation repair (2026-12-22): agents sign with their own
            // per-agent vault keys. ILickSigner.Verify only knows the universal key,
            // so per-agent posts passed the ingress middleware (which validates via
            // ILickKeyService) yet failed authorization here — uniform bare 401s.
            // Validate through the same multi-candidate service as the middleware;
            // ILickSigner remains as fallback for any signer the service cannot resolve.
            var signerId = Request.Headers["x-lick-signer"].FirstOrDefault()
                ?? Request.Headers["x-lick-agent"].FirstOrDefault()
                ?? "bryan-maiden";
            var valid = await _lickKeyService.ValidateLickSignatureAsync(
                body, sig, tsRaw, signerId, Request.HttpContext.RequestAborted);
            if (!valid)
                valid = _lickSigner.Verify(body, ts, sig);
            if (!valid)
                return AuthenticateResult.Fail("LICK signature verification failed.");

            var agent = Request.Headers["x-lick-agent"].FirstOrDefault()
                ?? Request.Headers["x-lick-variant"].FirstOrDefault()
                ?? "lick-service";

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
