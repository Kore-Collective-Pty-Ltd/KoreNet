using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.Options;

namespace Teams.Integration.Module.Services;

/// <summary>
/// Service-to-service authentication for the universal M365 approval engine.
/// The KoreNet façade (api.korenet.cloud) presents the shared agent key in the
/// X-Agent-Auth-Key header — the same credential the M365 plugin vault already
/// issues for agent tool calls. Missing configuration fails closed.
/// </summary>
public static class M365AgentServiceAuthentication
{
    public const string Scheme = "M365AgentKey";
    public const string Policy = "M365AgentService";
    public const string HeaderName = "X-Agent-Auth-Key";

    public static IServiceCollection AddM365AgentServiceAuthentication(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddAuthentication().AddScheme<AuthenticationSchemeOptions, M365AgentKeyHandler>(
            Scheme, _ => { });
        services.AddAuthorization(options => options.AddPolicy(Policy, policy =>
        {
            policy.AddAuthenticationSchemes(Scheme,
                Microsoft.AspNetCore.Authentication.JwtBearer.JwtBearerDefaults.AuthenticationScheme);
            policy.RequireAuthenticatedUser();
        }));
        return services;
    }

    private sealed class M365AgentKeyHandler(
        IOptionsMonitor<AuthenticationSchemeOptions> options,
        ILoggerFactory logger,
        UrlEncoder encoder,
        IConfiguration configuration)
        : AuthenticationHandler<AuthenticationSchemeOptions>(options, logger, encoder)
    {
        protected override Task<AuthenticateResult> HandleAuthenticateAsync()
        {
            var configured = configuration["Teams:M365Approvals:AgentAuthKey"]
                ?? configuration["KORENET_AGENT_AUTH_KEY"];
            if (string.IsNullOrWhiteSpace(configured))
                return Task.FromResult(AuthenticateResult.Fail("M365 agent service authentication is not configured"));
            var presented = Request.Headers[HeaderName].ToString().Trim();
            if (presented.Length == 0)
                return Task.FromResult(AuthenticateResult.NoResult());
            var expected = SHA256.HashData(Encoding.UTF8.GetBytes(configured));
            var actual = SHA256.HashData(Encoding.UTF8.GetBytes(presented));
            if (!CryptographicOperations.FixedTimeEquals(expected, actual))
                return Task.FromResult(AuthenticateResult.Fail("Invalid agent service key"));
            var identity = new ClaimsIdentity(M365AgentServiceAuthentication.Scheme);
            identity.AddClaim(new Claim("agent_service", "korenet-api"));
            identity.AddClaim(new Claim(ClaimTypes.Name, "korenet-agent-service"));
            return Task.FromResult(AuthenticateResult.Success(
                new AuthenticationTicket(new ClaimsPrincipal(identity), M365AgentServiceAuthentication.Scheme)));
        }
    }
}
