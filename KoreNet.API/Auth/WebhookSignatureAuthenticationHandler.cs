using System.IO;
using System.Security.Claims;
using System.Text;
using System.Text.Encodings.Web;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Auth;

/// <summary>
/// Authenticates callers presenting a valid fleet webhook signature
/// (X-Webhook-Signature: sha256=&lt;hex(hmac-sha256(secret, raw-body))&gt;),
/// verified against GENESIS_WEBHOOK_SECRET resolved via
/// <see cref="WebhookSecretResolver"/> (env → config → Key Vault).
///
/// Exists so webhook-signed machine callers — Logic App control-plane
/// responders like la-settlement-stall, which send ONLY the signature and no
/// Bearer/AgentApiKey/ServiceAuth credential — produce a principal for policy
/// evaluation. Scheme named explicitly by the WebhookSignedOrMachine policy;
/// it is not in MachineOrUser's scheme list, so the signature path cannot
/// widen every machine-accepted surface — only ToolsController accepts it.
///
/// [RequireWebhookSignature] on the action remains the enforcement point for
/// the signature itself; this handler only makes the same verified signature
/// legible to the authorization system.
/// </summary>
public sealed class WebhookSignatureAuthenticationHandler
    : AuthenticationHandler<AuthenticationSchemeOptions>
{
    public const string SchemeName = "WebhookSignature";
    private const string EnvVar = "GENESIS_WEBHOOK_SECRET";
    private const string ConfigKey = "GENESIS_WEBHOOK_SECRET";
    private const string VaultSecretName = "GENESIS-WEBHOOK-SECRET";

    private readonly IConfiguration _configuration;

    public WebhookSignatureAuthenticationHandler(
        IOptionsMonitor<AuthenticationSchemeOptions> options,
        ILoggerFactory logger,
        UrlEncoder encoder,
        IConfiguration configuration)
        : base(options, logger, encoder)
    {
        _configuration = configuration;
    }

    protected override async Task<AuthenticateResult> HandleAuthenticateAsync()
    {
        var signature = Request.Headers[global::Common.Fabric.Security.WebhookSignature.HeaderName]
            .ToString();
        if (string.IsNullOrWhiteSpace(signature))
            return AuthenticateResult.NoResult();

        var secret = await WebhookSecretResolver.ResolveAsync(
            EnvVar, ConfigKey, VaultSecretName, _configuration, Logger,
            Request.HttpContext.RequestAborted);
        if (string.IsNullOrEmpty(secret))
            return AuthenticateResult.Fail(
                "[WEBHOOK_SIGNATURE_MISCONFIGURED] GENESIS_WEBHOOK_SECRET is not provisioned.");

        Request.EnableBuffering();
        string body;
        using (var reader = new StreamReader(
            Request.Body, Encoding.UTF8, detectEncodingFromByteOrderMarks: false,
            leaveOpen: true))
        {
            body = await reader.ReadToEndAsync();
        }
        Request.Body.Position = 0;

        if (!global::Common.Fabric.Security.WebhookSignature.Verify(body, signature, secret))
            return AuthenticateResult.Fail("Invalid webhook signature.");

        var identity = new ClaimsIdentity(SchemeName);
        identity.AddClaim(new Claim(ClaimTypes.Name, "logic-apps-webhook"));
        identity.AddClaim(new Claim("auth_method", "webhook-signature"));
        identity.AddClaim(new Claim("service_name", "logic-apps-tools-bridge"));
        identity.AddClaim(new Claim(ClaimTypes.Role, "service"));

        return AuthenticateResult.Success(
            new AuthenticationTicket(new ClaimsPrincipal(identity), SchemeName));
    }
}
