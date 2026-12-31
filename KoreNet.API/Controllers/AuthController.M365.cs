using System;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Auth;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Microsoft 365 (Entra ID) single sign-on for the VIP / universal portal
    /// (korenet.vip). Adds an OAuth2 authorization-code flow ALONGSIDE the existing
    /// email/password login — nothing existing is changed. On a verified sign-in the
    /// standard KoreNet session JWT is minted via the controller's existing
    /// <c>GenerateSessionToken</c>, then handed to the SPA in the redirect URL fragment
    /// (the VIP frontend stores JWTs in localStorage) and also set as the
    /// <c>korenet_auth</c> cookie for same-domain consumers.
    /// </summary>
    public partial class AuthController
    {
        private const string M365DefaultReturn = "https://korenet.vip";

        /// <summary>Begins Microsoft 365 sign-in (redirects to Entra).</summary>
        [HttpGet("login/m365")]
        [AllowAnonymous]
        public IActionResult LoginM365([FromQuery] string? returnUrl)
        {
            if (!M365LoginFlow.IsConfigured(_configuration))
                return StatusCode(StatusCodes.Status503ServiceUnavailable,
                    new { success = false, error = "m365_not_configured", detail = "Set AzureAd:* / MicrosoftGraph-* (tenant, client id, secret) on the deployment." });

            var redirectUri = BuildM365CallbackUri();
            var state = M365LoginFlow.SafeReturnUrl(returnUrl, M365DefaultReturn);
            var authorizeUrl = M365LoginFlow.BuildAuthorizeUrl(_configuration, redirectUri, state);
            if (authorizeUrl is null)
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "m365_not_configured" });

            // The same device may have both an operator and a tenant account.
            return Redirect(authorizeUrl + "&prompt=select_account");
        }

        /// <summary>Entra redirects back here with an authorization code.</summary>
        [HttpGet("callback/m365")]
        [AllowAnonymous]
        public async Task<IActionResult> CallbackM365(
            [FromQuery] string? code,
            [FromQuery] string? state,
            [FromQuery] string? error,
            [FromServices] IHttpClientFactory httpClientFactory,
            CancellationToken cancellationToken)
        {
            if (!string.IsNullOrEmpty(error) || string.IsNullOrWhiteSpace(code))
            {
                _logger.LogWarning("M365 sign-in returned error or no code: {Error}", error);
                return M365FailurePage("Microsoft sign-in was cancelled or failed.");
            }

            var redirectUri = BuildM365CallbackUri();
            var http = httpClientFactory.CreateClient();
            var identity = await M365LoginFlow.ExchangeCodeAsync(_configuration, http, code!, redirectUri, cancellationToken);
            if (identity is null)
            {
                _logger.LogWarning("M365 code exchange failed");
                return M365FailurePage("Could not complete Microsoft sign-in.");
            }

            if (!M365LoginFlow.IsTenantAllowed(_configuration, identity))
            {
                _logger.LogWarning("M365 sign-in rejected: tenant {Tenant} not allowed for {Email}", identity.TenantId, identity.Email);
                await SafeAuditAsync("LOGIN_M365_TENANT_REJECTED", new { identity.Email, identity.TenantId });
                return M365FailurePage("This Microsoft account's organization is not authorized for KoreNet.");
            }

            var userId = $"M365-{identity.Upn}";
            var token = GenerateSessionToken(userId, identity.Email);

            Response.Cookies.Append("korenet_auth", token, new CookieOptions
            {
                HttpOnly = true,
                Secure = true,
                SameSite = SameSiteMode.Lax,
                Path = "/",
                MaxAge = TimeSpan.FromDays(7)
            });

            await SafeAuditAsync("LOGIN_M365_SUCCESS", new { identity.Email, identity.TenantId, userId });
            _logger.LogInformation("M365 sign-in succeeded for {Email}", identity.Email);

            // Hand the token to the SPA in the URL fragment (the VIP frontend reads it
            // from window.location.hash and stores it in localStorage). Fragments are not
            // sent to servers/proxies or written to access logs.
            var returnUrl = M365LoginFlow.SafeReturnUrl(state, M365DefaultReturn);
            var separator = returnUrl.Contains('#') ? '&' : '#';
            var redirect = $"{returnUrl}{separator}m365_token={Uri.EscapeDataString(token)}&m365_email={Uri.EscapeDataString(identity.Email)}";
            return Redirect(redirect);
        }

        private string BuildM365CallbackUri()
        {
            var proto = Request.Headers["X-Forwarded-Proto"].FirstOrDefault() ?? Request.Scheme;
            var host = Request.Headers["X-Forwarded-Host"].FirstOrDefault() ?? Request.Host.Value;
            return $"{proto}://{host}/api/Auth/callback/m365";
        }

        private async Task SafeAuditAsync(string action, object data)
        {
            try { await _auditTrail.LogAsync(action, data); }
            catch (Exception ex) { _logger.LogWarning(ex, "Failed to write audit event {Action}", action); }
        }

        private IActionResult M365FailurePage(string message)
        {
            var safe = System.Net.WebUtility.HtmlEncode(message);
            var html = $"<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>Sign-in failed</title></head>" +
                       $"<body style=\"font-family:sans-serif;text-align:center;padding:60px\">" +
                       $"<h2>Microsoft sign-in failed</h2><p>{safe}</p>" +
                       $"<p><a href=\"/\">Return to sign in</a></p></body></html>";
            return Content(html, "text/html");
        }
    }
}
