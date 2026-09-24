using System.Security.Claims;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;

namespace Teams.Integration.Module.Services;

public static class TeamsApprovalAuthentication
{
    public const string Scheme = "TeamsApprovalEntra";
    public const string Policy = "TeamsApprovalDelegated";

    public static IServiceCollection AddTeamsApprovalAuthentication(this IServiceCollection services, IConfiguration configuration)
    {
        var tenant = configuration["Teams:ApprovalBridge:TenantId"];
        var audience = configuration["Teams:ApprovalBridge:Audience"];
        var scope = configuration["Teams:ApprovalBridge:Scope"];
        var configured = Guid.TryParse(tenant, out var tenantId) && tenantId != Guid.Empty
            && !string.IsNullOrWhiteSpace(audience) && !string.IsNullOrWhiteSpace(scope) && !scope.Contains(' ');
        services.AddAuthentication().AddJwtBearer(Scheme, options =>
        {
            options.MapInboundClaims = false;
            options.RequireHttpsMetadata = true;
            options.SaveToken = false;
            options.IncludeErrorDetails = false;
            if (configured)
            {
                options.Authority = $"https://login.microsoftonline.com/{tenantId:D}/v2.0";
                options.Audience = audience;
                options.TokenValidationParameters = new TokenValidationParameters
                {
                    ValidateIssuer = true, ValidateAudience = true, ValidateLifetime = true,
                    ValidateIssuerSigningKey = true, RequireSignedTokens = true,
                    ValidIssuer = options.Authority, ValidAudience = audience,
                    ValidAlgorithms = [SecurityAlgorithms.RsaSha256], ClockSkew = TimeSpan.FromSeconds(30)
                };
            }
            options.Events = new JwtBearerEvents
            {
                OnMessageReceived = context =>
                {
                    if (!configured) context.Fail("Teams approval authentication is not configured");
                    return Task.CompletedTask;
                },
                OnTokenValidated = context =>
                {
                    if (!configured || !IsDelegatedUser(context.Principal!, tenantId.ToString("D"), scope!))
                        context.Fail("A tenant-bound delegated approval identity is required");
                    return Task.CompletedTask;
                }
            };
        });
        services.AddAuthorization(options => options.AddPolicy(Policy, policy =>
        {
            policy.AddAuthenticationSchemes(Scheme).RequireAuthenticatedUser();
            policy.RequireAssertion(context => configured && IsDelegatedUser(context.User, tenantId.ToString("D"), scope!));
        }));
        return services;
    }

    public static bool IsDelegatedUser(ClaimsPrincipal principal, string tenantId, string scope) =>
        principal.Identity?.IsAuthenticated == true
        && Guid.TryParse(principal.FindFirst("oid")?.Value, out var actor) && actor != Guid.Empty
        && Guid.TryParse(principal.FindFirst("tid")?.Value, out var tenant)
        && Guid.TryParse(tenantId, out var expectedTenant) && tenant == expectedTenant
        && principal.FindFirst("idtyp")?.Value != "app"
        && principal.FindAll("scp").SelectMany(claim => claim.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries))
            .Contains(scope, StringComparer.Ordinal);
}