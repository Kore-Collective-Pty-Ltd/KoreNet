using System;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Auth
{
    /// <summary>
    /// Portal-session authentication scheme for the BondPortal client surface
    /// (service-auth contract class H, docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md).
    ///
    /// BondPortalController's POST api/v1/bond-portal/authenticate issues a signed
    /// session token (NOT a JWT and not an opaque cache key):
    ///
    ///   base64url("clientId|expiryUnixSeconds") + "." + base64url(HMACSHA256(payload))
    ///
    /// signed with the first configured of: BondPortal:SessionKey,
    /// BOND_PORTAL_SESSION_KEY env, Lick:HmacKey, LICK__HmacKey,
    /// KORE_LICK_HMAC_KEY env, LICK_HMAC_KEY env — the exact chain the
    /// controller's GetSessionSigningKey() uses, so this handler validates the
    /// same credentials the portal already hands out.
    ///
    /// Clients present it via "X-Portal-Session: &lt;token&gt;" (canonical) or
    /// "Authorization: Bearer &lt;token&gt;". A Bearer value is only treated as a
    /// portal candidate when it has exactly one '.' separator (payload.sig); JWTs
    /// (three segments) and other Bearer material are ignored so the JwtBearer
    /// and AgentApiKey schemes keep their chance — additive, never blocking.
    ///
    /// Result semantics mirror AgentApiKey/Lick:
    ///   no token present             -> NoResult (another scheme may still win)
    ///   Bearer token not portal-shaped -> NoResult
    ///   malformed/invalid/expired    -> Fail (this scheme only)
    ///   signing key not configured   -> Fail (fail closed, never silently pass)
    ///
    /// CSRF/origin guard (contract: "authenticated session + per-action
    /// CSRF/origin check"): for mutating HTTP methods, when
    /// BondPortal:AllowedOrigins (or top-level CorsOrigins) is configured, a
    /// present Origin/Referer that is not on the allow-list Fails. Absent
    /// headers pass (non-browser clients) but the missing configuration is
    /// logged once — owners should set the allow-list in production.
    ///
    /// On success issues a portal principal: name = clientId from the token,
    /// auth_method=portal-session, role portal-client, plus the fixed bond:*
    /// permission set the authenticate endpoint advertises.
    /// </summary>
    public sealed class BondPortalSessionAuthenticationHandler
        : AuthenticationHandler<AuthenticationSchemeOptions>
    {
        public const string SchemeName = "BondPortal";

        // Permissions BondPortalController.AuthenticateClient grants to a
        // korechain-client session; re-issued as claims so future per-action
        // authorization can RequireClaim on them. "bond:*" values cannot satisfy
        // any existing permission-claim policy (transfers/korevault/sentinel use
        // their own namespaces).
        private static readonly string[] PortalPermissions =
        {
            "bond:search", "bond:view", "bond:call", "bond:claim",
            "bond:drawdown", "bond:cede", "bond:verify", "bond:tokenize",
            "bond:trade", "bond:return", "bond:print"
        };

        private static int _missingAllowedOriginsLogged;

        private readonly string _signingKey;
        private readonly string[] _allowedOrigins;

        public BondPortalSessionAuthenticationHandler(
            IOptionsMonitor<AuthenticationSchemeOptions> options,
            ILoggerFactory logger,
            UrlEncoder encoder,
            IConfiguration configuration)
            : base(options, logger, encoder)
        {
            // Mirrors BondPortalController.GetSessionSigningKey() exactly.
            _signingKey = configuration["BondPortal:SessionKey"]
                ?? Environment.GetEnvironmentVariable("BOND_PORTAL_SESSION_KEY")
                ?? configuration["Lick:HmacKey"]
                ?? configuration["LICK__HmacKey"]
                ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
                ?? string.Empty;

            var origins = configuration["BondPortal:AllowedOrigins"]
                ?? configuration["CorsOrigins"];
            _allowedOrigins = string.IsNullOrWhiteSpace(origins)
                ? Array.Empty<string>()
                : origins.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        }

        protected override Task<AuthenticateResult> HandleAuthenticateAsync()
        {
            var token = ExtractPortalToken();
            if (token is null)
                return Task.FromResult(AuthenticateResult.NoResult());

            if (string.IsNullOrEmpty(_signingKey))
                return Task.FromResult(AuthenticateResult.Fail(
                    "[BOND_PORTAL_SESSION_MISCONFIGURED] Portal session signing key is not configured."));

            if (!IsAllowedOriginForMutation())
                return Task.FromResult(AuthenticateResult.Fail(
                    "Request origin is not an allowed bond-portal origin."));

            var parts = token.Split('.');
            if (parts.Length != 2)
                return Task.FromResult(AuthenticateResult.Fail("Invalid portal session token."));

            byte[] payloadBytes;
            byte[] providedSignature;
            try
            {
                payloadBytes = Base64UrlDecode(parts[0]);
                providedSignature = Base64UrlDecode(parts[1]);
            }
            catch (FormatException)
            {
                return Task.FromResult(AuthenticateResult.Fail("Invalid portal session token."));
            }

            byte[] expectedSignature;
            using (var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_signingKey)))
            {
                expectedSignature = hmac.ComputeHash(payloadBytes);
            }

            if (providedSignature.Length != expectedSignature.Length ||
                !CryptographicOperations.FixedTimeEquals(providedSignature, expectedSignature))
            {
                return Task.FromResult(AuthenticateResult.Fail("Invalid portal session token."));
            }

            string payload;
            try
            {
                payload = Encoding.UTF8.GetString(payloadBytes);
            }
            catch
            {
                return Task.FromResult(AuthenticateResult.Fail("Invalid portal session token."));
            }

            var segments = payload.Split('|');
            if (segments.Length != 2 ||
                string.IsNullOrWhiteSpace(segments[0]) ||
                !long.TryParse(segments[1], out var expiryUnix))
            {
                return Task.FromResult(AuthenticateResult.Fail("Invalid portal session token."));
            }

            if (DateTimeOffset.UtcNow.ToUnixTimeSeconds() > expiryUnix)
                return Task.FromResult(AuthenticateResult.Fail("Portal session expired."));

            var clientId = segments[0];
            var identity = new ClaimsIdentity(SchemeName);
            identity.AddClaim(new Claim(ClaimTypes.Name, clientId));
            identity.AddClaim(new Claim("auth_method", "portal-session"));
            identity.AddClaim(new Claim(ClaimTypes.Role, "portal-client"));
            identity.AddClaim(new Claim("portal_client_id", clientId));
            foreach (var permission in PortalPermissions)
            {
                identity.AddClaim(new Claim("scope", permission));
                identity.AddClaim(new Claim("permission", permission));
            }

            return Task.FromResult(AuthenticateResult.Success(
                new AuthenticationTicket(new ClaimsPrincipal(identity), SchemeName)));
        }

        /// <summary>
        /// X-Portal-Session first (explicit opt-in to this scheme), then a
        /// Bearer value that is portal-shaped (exactly one '.'). Anything else
        /// returns null so other schemes stay in play.
        /// </summary>
        private string? ExtractPortalToken()
        {
            var session = Request.Headers["X-Portal-Session"].ToString().Trim();
            if (!string.IsNullOrEmpty(session))
                return session;

            var authorization = Request.Headers["Authorization"].ToString();
            const string bearerPrefix = "Bearer ";
            if (string.IsNullOrWhiteSpace(authorization) ||
                !authorization.StartsWith(bearerPrefix, StringComparison.OrdinalIgnoreCase))
            {
                return null;
            }

            var bearer = authorization[bearerPrefix.Length..].Trim();
            // Portal tokens are payload.sig (2 segments). JWTs are 3 segments —
            // leave those (and anything else) to the Bearer/AgentApiKey schemes.
            return bearer.Split('.').Length == 2 ? bearer : null;
        }

        /// <summary>
        /// For mutating verbs, enforce BondPortal:AllowedOrigins when configured.
        /// Origin is checked first; Referer is the fallback for older browsers.
        /// No configured allow-list -> does not block (logged once for owners).
        /// </summary>
        private bool IsAllowedOriginForMutation()
        {
            if (!HttpMethods.IsPost(Request.Method) &&
                !HttpMethods.IsPut(Request.Method) &&
                !HttpMethods.IsPatch(Request.Method) &&
                !HttpMethods.IsDelete(Request.Method))
            {
                return true;
            }

            if (_allowedOrigins.Length == 0)
            {
                if (Interlocked.Exchange(ref _missingAllowedOriginsLogged, 1) == 0)
                {
                    Logger.LogWarning(
                        "[BOND_PORTAL_ORIGINS_UNCONFIGURED] BondPortal:AllowedOrigins is not set; " +
                        "the portal-session CSRF/origin check is inactive for mutating requests.");
                }
                return true;
            }

            var origin = Request.Headers["Origin"].ToString();
            if (string.IsNullOrWhiteSpace(origin))
            {
                var referer = Request.Headers["Referer"].ToString();
                if (Uri.TryCreate(referer, UriKind.Absolute, out var refererUri))
                    origin = refererUri.GetLeftPart(UriPartial.Authority);
            }

            // No browser-supplied origin at all (curl/service client) -> allow.
            if (string.IsNullOrWhiteSpace(origin))
                return true;

            origin = origin.TrimEnd('/');
            foreach (var allowed in _allowedOrigins)
            {
                if (string.Equals(origin, allowed.TrimEnd('/'), StringComparison.OrdinalIgnoreCase))
                    return true;
            }
            return false;
        }

        private static byte[] Base64UrlDecode(string data)
        {
            var base64 = data.Replace('-', '+').Replace('_', '/');
            switch (base64.Length % 4)
            {
                case 2: base64 += "=="; break;
                case 3: base64 += "="; break;
                case 0: break;
                default: throw new FormatException("Invalid base64url length");
            }
            return Convert.FromBase64String(base64);
        }
    }
}
