using System;
using System.Collections.Generic;
using Microsoft.AspNetCore.Http;

namespace Common.Fabric.Security
{
    /// <summary>
    /// Explicit allowlist for Teams static-tab HTML served without zero-trust (GET/HEAD only).
    /// Do not use suffix wildcards; only fleet-approved embed surfaces.
    /// </summary>
    public static class TeamsEmbedStaticPathPolicy
    {
        private static readonly HashSet<string> AllowedPaths = new(StringComparer.OrdinalIgnoreCase)
        {
            "/agent-config.html",
            "/eventbus-dashboard.html",
            "/cards-dashboard.html",
            "/overdrafts-dashboard.html",
            "/treasury-compliance-dashboard.html"
        };

        public static bool IsAllowed(HttpContext context)
        {
            if (context is null)
                return false;

            if (!HttpMethods.IsGet(context.Request.Method) && !HttpMethods.IsHead(context.Request.Method))
                return false;

            var path = context.Request.Path.Value;
            if (string.IsNullOrEmpty(path))
                return false;

            return AllowedPaths.Contains(path);
        }
    }
}
