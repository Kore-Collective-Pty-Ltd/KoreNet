using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Security;

/// <summary>
/// Allowlist policy for static HTML pages that the KoreNet API serves to
/// Microsoft Teams embedded surfaces (static tabs and the configurable-tab
/// configuration page declared in the Teams app manifest).
///
/// When Zero Trust is enabled, only paths on this allowlist may be returned
/// to GET/HEAD requests by the static-file middleware. The same paths are
/// also exempted from the standard authentication challenge so that Teams
/// iframes can load them via the Teams SSO / on-behalf-of flow instead of
/// the browser-cookie flow used by direct dashboard navigation.
/// </summary>
public static class TeamsEmbedStaticPathPolicy
{
    /// <summary>
    /// Configuration section that may extend the default allowlist. Paths
    /// listed under <c>TeamsEmbed:StaticPaths</c> are merged with the
    /// built-in defaults so operators can add new Teams tabs without a code
    /// change, but cannot silently remove the well-known paths declared in
    /// the Teams app manifest.
    /// </summary>
    public const string ConfigurationSection = "TeamsEmbed:StaticPaths";

    /// <summary>
    /// Default allowlist — mirrors the <c>staticTabs</c> and
    /// <c>configurableTabs</c> declared in
    /// <c>MSTeamsNotification.Module/TeamsAppManifest/manifest.json</c>.
    /// Update both this list and the manifest together when adding or
    /// removing Teams-embedded HTML pages.
    /// </summary>
    public static readonly IReadOnlyCollection<string> DefaultAllowedPaths =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "/koreops-dashboard.html",
            "/payments-dashboard.html",
            "/treasury-dashboard.html",
            "/unified-dashboard.html",
            "/monitoring-dashboard.html",
            "/teams-tab-config.html",
        };

    /// <summary>
    /// Returns true when the incoming request targets an HTML path on the
    /// Teams embed allowlist. Path comparison is case-insensitive and the
    /// query string is ignored. Returns false for null contexts, empty
    /// paths, or paths outside the merged allowlist.
    /// </summary>
    public static bool IsAllowed(HttpContext context)
    {
        if (context is null)
        {
            return false;
        }

        var path = context.Request.Path.Value;
        if (string.IsNullOrEmpty(path))
        {
            return false;
        }

        if (DefaultAllowedPaths.Contains(path))
        {
            return true;
        }

        var configuration = context.RequestServices.GetService<IConfiguration>();
        var configured = configuration?
            .GetSection(ConfigurationSection)
            .Get<string[]>();
        if (configured is { Length: > 0 } &&
            configured.Any(p => string.Equals(p, path, StringComparison.OrdinalIgnoreCase)))
        {
            return true;
        }

        return false;
    }
}
