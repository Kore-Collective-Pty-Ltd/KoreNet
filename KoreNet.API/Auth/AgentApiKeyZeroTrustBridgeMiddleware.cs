using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Auth;

/// <summary>
/// Authenticates the M365 ApiKeyPluginVault credential before ZeroTrust runs,
/// but only for endpoints that explicitly opt into the AgentApiKey scheme.
/// </summary>
public sealed class AgentApiKeyZeroTrustBridgeMiddleware
{
    private readonly RequestDelegate _next;
    private readonly ILogger<AgentApiKeyZeroTrustBridgeMiddleware> _logger;

    public AgentApiKeyZeroTrustBridgeMiddleware(
        RequestDelegate next,
        ILogger<AgentApiKeyZeroTrustBridgeMiddleware> logger)
    {
        _next = next;
        _logger = logger;
    }

    public async Task InvokeAsync(
        HttpContext context,
        IAuthenticationService authenticationService)
    {
        if (!(context.User.Identity?.IsAuthenticated ?? false) && AcceptsAgentApiKey(context))
        {
            var result = await authenticationService.AuthenticateAsync(
                context,
                AgentApiKeyAuthenticationHandler.SchemeName);

            if (result.Succeeded && result.Principal is not null)
            {
                context.User = result.Principal;
                _logger.LogDebug(
                    "AgentApiKey authenticated for ZeroTrust evaluation. Path: {Path}",
                    context.Request.Path);
            }
        }

        await _next(context);
    }

    private static bool AcceptsAgentApiKey(HttpContext context) =>
        context.GetEndpoint()?.Metadata.GetOrderedMetadata<IAuthorizeData>()
            .Any(data => (data.AuthenticationSchemes ?? string.Empty)
                .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .Contains(AgentApiKeyAuthenticationHandler.SchemeName, StringComparer.Ordinal)) == true;
}