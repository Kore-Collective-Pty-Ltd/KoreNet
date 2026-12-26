using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using KoreNet.API.Authorization;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Auth;

/// <summary>
/// Authenticates machine-caller credentials before ZeroTrust runs, but only
/// for endpoints that opt into the scheme (via AuthenticationSchemes or the
/// MachineOrUser/ServiceCaller policies).
///
/// Originally bridged only AgentApiKey for the M365 ApiKeyPluginVault hub-router
/// calls; extended per docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md to also
/// run ServiceAuth (X-Service-Name/X-Service-Key) and Lick (X-Lick-Sig/X-Lick-Ts)
/// so ZeroTrustMiddleware can evaluate them on money paths once the
/// Program.cs UseWhen exclusions are removed.
/// </summary>
public sealed class AgentApiKeyZeroTrustBridgeMiddleware
{
    private static readonly string[] MachineSchemes =
    {
        AgentApiKeyAuthenticationHandler.SchemeName,
        ServiceAuthAuthenticationHandler.SchemeName,
        LickAuthenticationHandler.SchemeName,
        WebhookSignatureAuthenticationHandler.SchemeName,
        NostroAuthorization.EntraScheme,
    };

    // Policy names that imply one of the machine schemes (policies hide their
    // scheme list from IAuthorizeData.AuthenticationSchemes).
    private static readonly string[] MachinePolicies =
        { "MachineOrUser", "ServiceCaller", "WebhookSignedOrMachine", "BondPortalOrUser", NostroAuthorization.EscrowReadPolicy };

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
        if (!(context.User.Identity?.IsAuthenticated ?? false) && AcceptsMachineScheme(context))
        {
            foreach (var scheme in MachineSchemes)
            {
                if (context.User.Identity?.IsAuthenticated ?? false)
                    break;

                var result = await authenticationService.AuthenticateAsync(context, scheme);
                if (result.Succeeded && result.Principal is not null)
                {
                    context.User = result.Principal;
                    _logger.LogDebug(
                        "{Scheme} authenticated for ZeroTrust evaluation. Path: {Path}",
                        scheme, context.Request.Path);
                }
            }
        }

        await _next(context);
    }

    private static bool AcceptsMachineScheme(HttpContext context)
    {
        var authorizeData = context.GetEndpoint()?.Metadata
            .GetOrderedMetadata<IAuthorizeData>();
        if (authorizeData is null)
            return false;

        foreach (var data in authorizeData)
        {
            var schemes = (data.AuthenticationSchemes ?? string.Empty)
                .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
            if (schemes.Any(s => MachineSchemes.Contains(s, StringComparer.Ordinal)))
                return true;

            if (!string.IsNullOrWhiteSpace(data.Policy) &&
                MachinePolicies.Contains(data.Policy, StringComparer.Ordinal))
                return true;
        }

        return false;
    }
}
