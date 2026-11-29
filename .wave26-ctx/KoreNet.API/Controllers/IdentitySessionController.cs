using System;
using System.Collections.Generic;
using System.IdentityModel.Tokens.Jwt;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Auth;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.IdentityModel.Tokens;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sovereign credential broker — the server side of the Benjii orchestrator's
    /// per-session credential exchange.
    ///
    /// After the operator signs in with Microsoft 365 (MSAL public client), the
    /// desktop app POSTs the user's Entra access token here to mint their
    /// per-session sovereign credentials:
    ///   - fleet JWT   (validated by every KoreNet service via JwtValidationOptions)
    ///   - LICK HMAC key (feeds the app's lick_sign so signed calls verify server-side)
    ///   - mTLS client cert (optional; issued off the Key Vault CA when configured)
    ///
    /// Contract (matches apps/benjii-orchestrator/electron/auth/credentials.ts):
    ///   POST /api/v1/identity/session
    ///   Authorization: Bearer &lt;Entra access token&gt;
    ///   body: { upn, tenantId }
    ///   200: { jwt, lickKey, mtls?: { certPem, keyPem, caPem }, expiresAt, upn }
    ///
    /// Doctrine / security:
    ///   - FAIL-CLOSED. The incoming token is proven by calling Microsoft Graph
    ///     /me with it (the app requests Graph scopes); a non-2xx Graph response
    ///     rejects the exchange. No credential is minted for an unproven caller.
    ///   - Tenant allow-list enforced FAIL-CLOSED (BROKER_ALLOWED_TENANT_ID, defaulting to
    ///     the sovereign KoreNet tenant — never fail-open to any Entra tenant).
    ///   - The fleet JWT is HMAC-signed with the SAME key + issuer + audience +
    ///     kid that Common.Fabric JwtValidationOptions validates with, so the
    ///     minted token is accepted by the fleet. Signing key is resolved from
    ///     Key Vault / env only (never hardcoded) — fail-closed if absent.
    ///   - The LICK key is read from Key Vault / env only. Never fabricated.
    ///   - mTLS issuance is OPT-IN and guarded; the app accepts a partial response
    ///     (jwt + lick) and shows mTLS as unavailable until the CA is wired.
    ///   - No secret is ever logged.
    /// </summary>
    [ApiController]
    [Route("api/v1/identity")]
    public sealed class IdentitySessionController : ControllerBase
    {
        private const string GraphMeUrl = "https://graph.microsoft.com/v1.0/me";

        // LICK key env chain — mirrors benjii.config.json lick.keyEnv and the
        // desktop app's LICK_ENV_KEYS so client and server share one key.
        private static readonly string[] LickKeyEnv =
        {
            "KORE_LICK_HMAC_KEY", "LICK_HMAC_KEY", "KORENET_LICK_KEY", "UNIVERSAL_LICK_HMAC_KEY",
        };

        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<IdentitySessionController> _logger;

        public IdentitySessionController(
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            ILogger<IdentitySessionController> logger)
        {
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
            _logger = logger;
        }

        public sealed class SessionRequest
        {
            public string? Upn { get; set; }
            public string? TenantId { get; set; }
        }

        [AllowAnonymous]
        [HttpPost("session")]
        public async Task<IActionResult> MintSession([FromBody] SessionRequest? request, CancellationToken ct)
        {
            var correlationId = Guid.NewGuid().ToString();

            // 1. Extract the caller's Entra access token from the Authorization header.
            var authHeader = Request.Headers["Authorization"].ToString();
            if (string.IsNullOrWhiteSpace(authHeader) ||
                !authHeader.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
            {
                return Unauthorized(new { success = false, error = "missing bearer token", correlationId });
            }

            var entraToken = authHeader.Substring("Bearer ".Length).Trim();
            if (entraToken.Length == 0)
            {
                return Unauthorized(new { success = false, error = "empty bearer token", correlationId });
            }

            // 2. Prove the token by calling Microsoft Graph /me with it. A 2xx means
            //    Entra issued this token to a real, currently-valid signed-in user.
            GraphMe? me;
            try
            {
                me = await VerifyViaGraphAsync(entraToken, ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(
                    "identity.session graph verification error correlationId={CorrelationId} error={Error}",
                    correlationId, ex.Message);
                return StatusCode(502, new { success = false, error = "identity verification unavailable", correlationId });
            }

            if (me is null)
            {
                _logger.LogWarning(
                    "identity.session rejected: Entra token failed Graph /me proof correlationId={CorrelationId}",
                    correlationId);
                return Unauthorized(new { success = false, error = "SOVEREIGN IDENTITY INVALID - token not accepted by Microsoft Graph", correlationId });
            }

            // 3. Enforce the tenant allow-list — FAIL-CLOSED. The allow-list defaults to the
            //    sovereign KoreNet tenant when BROKER_ALLOWED_TENANT_ID is not configured, so the
            //    check is ALWAYS active (never fail-open to any Entra tenant). A caller whose
            //    tenant cannot be resolved from the token, or does not match, is rejected.
            const string DefaultKoreNetTenant = "c44685be-fd01-4433-a3b6-c46d3e11b82c";
            var allowedTenant = _configuration["BROKER_ALLOWED_TENANT_ID"]
                                ?? Environment.GetEnvironmentVariable("BROKER_ALLOWED_TENANT_ID");
            if (string.IsNullOrWhiteSpace(allowedTenant))
            {
                allowedTenant = DefaultKoreNetTenant;
            }

            if (string.IsNullOrWhiteSpace(me.TenantId) ||
                !string.Equals(me.TenantId, allowedTenant, StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogWarning(
                    "identity.session rejected: tenant {Tenant} not on allow-list (fail-closed) correlationId={CorrelationId}",
                    string.IsNullOrWhiteSpace(me.TenantId) ? "<unresolved>" : me.TenantId, correlationId);
                return StatusCode(403, new { success = false, error = "tenant not authorized", correlationId });
            }

            var upn = me.Upn ?? request?.Upn;
            if (string.IsNullOrWhiteSpace(upn))
            {
                return Unauthorized(new { success = false, error = "no resolvable user principal name", correlationId });
            }

            // 4. Mint the fleet JWT — same key/issuer/audience/kid the fleet validates with.
            var expiresAt = DateTime.UtcNow.AddHours(GetSessionHours());
            string fleetJwt;
            try
            {
                fleetJwt = MintFleetJwt(upn!, me.ObjectId, expiresAt);
            }
            catch (Exception ex)
            {
                // Fail-closed: no signing key => no token (never a hardcoded default).
                _logger.LogError(
                    "identity.session fleet JWT minting failed (fail-closed) correlationId={CorrelationId} error={Error}",
                    correlationId, ex.Message);
                return StatusCode(500, new { success = false, error = "fleet credential signing unavailable", correlationId });
            }

            // 5. Provision the LICK key from Key Vault / env (never fabricated).
            var lickKey = FirstEnv(LickKeyEnv);

            // 6. mTLS issuance is opt-in (config-gated). Issued off the fleet issuing CA
            //    when BROKER_MTLS_CA_CERT_PEM/_KEY_PEM (or *_FILE) are configured; otherwise
            //    omitted. The app accepts a partial (jwt + lick) response and surfaces mTLS
            //    as unavailable until the CA is wired. Fail-closed: never fabricated.
            object? mtls = TryIssueMtls(upn!, expiresAt, correlationId);

            _logger.LogInformation(
                "identity.session minted upn={Upn} jwt=true lick={HasLick} mtls={HasMtls} correlationId={CorrelationId}",
                upn, lickKey is not null, mtls is not null, correlationId);

            return Ok(new
            {
                success = true,
                jwt = fleetJwt,
                lickKey,
                mtls,
                expiresAt = expiresAt.ToString("o"),
                upn,
                correlationId,
            });
        }

        private double GetSessionHours()
        {
            var raw = _configuration["BROKER_SESSION_HOURS"] ?? Environment.GetEnvironmentVariable("BROKER_SESSION_HOURS");
            return double.TryParse(raw, out var h) && h > 0 && h <= 24 ? h : 8;
        }

        private sealed record GraphMe(string? Upn, string? ObjectId, string? TenantId);

        private async Task<GraphMe?> VerifyViaGraphAsync(string entraToken, CancellationToken ct)
        {
            var client = _httpClientFactory.CreateClient();
            client.Timeout = TimeSpan.FromSeconds(10);
            using var req = new HttpRequestMessage(HttpMethod.Get, GraphMeUrl);
            req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", entraToken);
            using var res = await client.SendAsync(req, ct);
            if (!res.IsSuccessStatusCode)
            {
                return null;
            }

            using var stream = await res.Content.ReadAsStreamAsync(ct);
            using var doc = await System.Text.Json.JsonDocument.ParseAsync(stream, cancellationToken: ct);
            var root = doc.RootElement;
            string? upn = root.TryGetProperty("userPrincipalName", out var u) ? u.GetString() : null;
            string? oid = root.TryGetProperty("id", out var i) ? i.GetString() : null;

            // Resolve the tenant from the token claims (tid) without trusting the client body.
            string? tid = null;
            try
            {
                var handler = new JwtSecurityTokenHandler();
                if (handler.CanReadToken(entraToken))
                {
                    var jwt = handler.ReadJwtToken(entraToken);
                    tid = jwt.Claims.FirstOrDefaultValue("tid");
                }
            }
            catch
            {
                /* tenant remains unknown; allow-list check will fail-closed if configured */
            }

            return new GraphMe(upn, oid, tid);
        }

        private string MintFleetJwt(string upn, string? objectId, DateTime expiresUtc)
        {
            var opts = new JwtValidationOptions
            {
                Issuer = _configuration["JWT:Issuer"] ?? "korenet.cloud",
                Audience = _configuration["JWT:Audience"] ?? "api.korenet.cloud",
                SecretKey = _configuration["JWT:SecretKey"] ?? string.Empty,
            };

            // ResolveSecret throws (fail-closed) when no key is configured anywhere.
            var secret = JwtValidationOptions.ResolveSecret(opts);
            var keyBytes = JwtValidationOptions.GetKeyBytes(secret);
            var signingKey = new SymmetricSecurityKey(keyBytes)
            {
                KeyId = JwtValidationOptions.DeriveKeyId(keyBytes),
            };
            var creds = new SigningCredentials(signingKey, SecurityAlgorithms.HmacSha256);

            var claims = new List<Claim>
            {
                new(JwtRegisteredClaimNames.Sub, upn),
                new(JwtRegisteredClaimNames.UniqueName, upn),
                new("upn", upn),
                new("purpose", "fleet-session"),
                new("aud_fleet", "korenet-fleet"),
                new(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString()),
            };
            if (!string.IsNullOrWhiteSpace(objectId))
            {
                claims.Add(new Claim("oid", objectId!));
            }

            var token = new JwtSecurityToken(
                issuer: opts.Issuer,
                audience: opts.Audience,
                claims: claims,
                notBefore: DateTime.UtcNow,
                expires: expiresUtc,
                signingCredentials: creds);
            token.Header["kid"] = signingKey.KeyId;

            return new JwtSecurityTokenHandler().WriteToken(token);
        }

        /// <summary>
        /// Issues a short-lived client mTLS certificate for the operator, signed by the
        /// fleet issuing CA, when the CA material is configured. Fail-closed: returns null
        /// (never fabricates) when the CA is not configured or issuance fails. The issued
        /// private key is returned once in this response and is not persisted server-side.
        /// CA material sources (inline PEM, base64, or a file path):
        ///   BROKER_MTLS_CA_CERT_PEM / BROKER_MTLS_CA_CERT_FILE   (issuing CA certificate)
        ///   BROKER_MTLS_CA_KEY_PEM  / BROKER_MTLS_CA_KEY_FILE    (issuing CA private key)
        /// </summary>
        private object? TryIssueMtls(string upn, DateTime expiresUtc, string correlationId)
        {
            var caCertPem = ReadPem("BROKER_MTLS_CA_CERT_PEM", "BROKER_MTLS_CA_CERT_FILE");
            var caKeyPem = ReadPem("BROKER_MTLS_CA_KEY_PEM", "BROKER_MTLS_CA_KEY_FILE");
            if (string.IsNullOrWhiteSpace(caCertPem) || string.IsNullOrWhiteSpace(caKeyPem))
            {
                return null; // CA not configured -> mTLS unavailable (fail-closed, not fabricated)
            }

            try
            {
                using var caCert = X509Certificate2.CreateFromPem(caCertPem, caKeyPem);

                using var clientKey = RSA.Create(2048);
                var subject = new X500DistinguishedName($"CN={upn}, O=KoreNet, OU=Benjii Orchestrator");
                // Fully-qualify: KoreNet.API.Controllers also declares a DTO named CertificateRequest
                // (OnboardingController), which would otherwise shadow the X509 type in this namespace.
                var req = new System.Security.Cryptography.X509Certificates.CertificateRequest(subject, clientKey, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);

                // Client-auth certificate: not a CA, digital signature + key encipherment, clientAuth EKU.
                req.CertificateExtensions.Add(new X509BasicConstraintsExtension(false, false, 0, false));
                req.CertificateExtensions.Add(new X509KeyUsageExtension(
                    X509KeyUsageFlags.DigitalSignature | X509KeyUsageFlags.KeyEncipherment, false));
                req.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(
                    new OidCollection { new Oid("1.3.6.1.5.5.7.3.2") /* clientAuth */ }, false));
                req.CertificateExtensions.Add(new X509SubjectKeyIdentifierExtension(req.PublicKey, false));

                var notBefore = DateTimeOffset.UtcNow.AddMinutes(-5);
                var notAfter = new DateTimeOffset(expiresUtc, TimeSpan.Zero);
                var serial = new byte[16];
                RandomNumberGenerator.Fill(serial);

                using var issued = req.Create(caCert, notBefore, notAfter, serial);

                var certPem = ExportCertPem(issued);
                var keyPem = clientKey.ExportPkcs8PrivateKeyPem();
                var caPem = ExportCertPem(caCert);

                return new { certPem, keyPem, caPem };
            }
            catch (Exception ex)
            {
                _logger.LogWarning(
                    "identity.session mTLS issuance failed (fail-closed; returning partial creds) correlationId={CorrelationId} error={Error}",
                    correlationId, ex.Message);
                return null;
            }
        }

        private static string ExportCertPem(X509Certificate2 cert)
        {
            return new string(PemEncoding.Write("CERTIFICATE", cert.RawData));
        }

        /// <summary>Reads a PEM from an inline env/config var (raw PEM or base64) or a file-path var.</summary>
        private string? ReadPem(string inlineKey, string fileKey)
        {
            var inline = _configuration[inlineKey] ?? Environment.GetEnvironmentVariable(inlineKey);
            if (!string.IsNullOrWhiteSpace(inline))
            {
                inline = inline.Trim();
                if (inline.Contains("-----BEGIN"))
                {
                    return inline;
                }

                try { return System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(inline)); }
                catch { return null; }
            }

            var file = _configuration[fileKey] ?? Environment.GetEnvironmentVariable(fileKey);
            if (!string.IsNullOrWhiteSpace(file))
            {
                try { return System.IO.File.ReadAllText(file.Trim()); }
                catch { return null; }
            }

            return null;
        }

        private string? FirstEnv(string[] keys)
        {
            foreach (var k in keys)
            {
                var fromConfig = _configuration[k];
                if (!string.IsNullOrWhiteSpace(fromConfig))
                {
                    return fromConfig.Trim();
                }

                var fromEnv = Environment.GetEnvironmentVariable(k);
                if (!string.IsNullOrWhiteSpace(fromEnv))
                {
                    return fromEnv.Trim();
                }
            }

            return null;
        }
    }

    internal static class ClaimEnumerableExtensions
    {
        public static string? FirstOrDefaultValue(this IEnumerable<Claim> claims, string type)
        {
            foreach (var c in claims)
            {
                if (string.Equals(c.Type, type, StringComparison.OrdinalIgnoreCase))
                {
                    return c.Value;
                }
            }

            return null;
        }
    }
}
