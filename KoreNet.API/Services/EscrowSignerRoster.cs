using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Claims;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Escrow signer roster — the owner-designated list of people allowed to sign
    /// Treasury and Legal legs of escrow settlements. Shared between the sign-off
    /// service (authorization gate) and the status controller (queue UI hints).
    /// Fails closed: an unreadable or missing roster authorizes nobody.
    /// </summary>
    public sealed record EscrowSignerRosterEntry(string SignerId, string? Role, string? EntraObjectId);

    public static class EscrowSignerRoster
    {
        public const string ConfigKey = "Escrow:SignerRosterPath";
        public const string EnvVar = "KORE_ESCROW_SIGNER_ROSTER_PATH";
        private const string DefaultRelativePath = "config/escrow/escrow-signers.roster.json";

        public static string ResolvePath(IConfiguration configuration)
        {
            var configured = configuration[ConfigKey]
                ?? Environment.GetEnvironmentVariable(EnvVar);
            if (!string.IsNullOrWhiteSpace(configured)) return configured;
            return Path.Combine(AppContext.BaseDirectory, DefaultRelativePath);
        }

        public static List<EscrowSignerRosterEntry> Load(IConfiguration configuration, ILogger? logger = null)
        {
            var path = ResolvePath(configuration);
            if (!File.Exists(path))
            {
                logger?.LogError("Escrow signer roster not found at {Path} — failing closed", path);
                return new List<EscrowSignerRosterEntry>();
            }
            try
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(path));
                var entries = new List<EscrowSignerRosterEntry>();
                if (doc.RootElement.TryGetProperty("signers", out var arr) && arr.ValueKind == JsonValueKind.Array)
                {
                    foreach (var e in arr.EnumerateArray())
                    {
                        var id = e.TryGetProperty("signerId", out var s) ? s.GetString() : null;
                        if (string.IsNullOrWhiteSpace(id)) continue;
                        entries.Add(new EscrowSignerRosterEntry(
                            id.Trim(),
                            e.TryGetProperty("role", out var r) ? r.GetString() : null,
                            e.TryGetProperty("entraObjectId", out var o) ? o.GetString() : null));
                    }
                }
                return entries;
            }
            catch (Exception ex)
            {
                logger?.LogError(ex, "Escrow signer roster parse failed — failing closed");
                return new List<EscrowSignerRosterEntry>();
            }
        }

        public static string? ResolveCallerEmail(ClaimsPrincipal? user)
        {
            if (user?.Identity?.IsAuthenticated != true) return null;
            foreach (var t in new[] { "email", "preferred_username", "upn", "unique_name",
                ClaimTypes.Email, ClaimTypes.NameIdentifier, "sub" })
            {
                var v = user.FindFirst(t)?.Value;
                if (!string.IsNullOrWhiteSpace(v) && v.Contains('@'))
                    return v.Trim().ToLowerInvariant();
            }
            return null;
        }

        public static string? ResolveCallerObjectId(ClaimsPrincipal? user) =>
            user?.FindFirst("oid")?.Value
                ?? user?.FindFirst("http://schemas.microsoft.com/identity/claims/objectidentifier")?.Value;

        public static string? MapRosterRoleToSignOffRole(string? rosterRole) => rosterRole switch
        {
            "treasury_primary" or "treasury_support" => "Treasury_Signer",
            "legal_primary" or "legal_alternate" => "Legal_Signer",
            // Owner-designated dual-leg signers may sign either leg; the specific leg
            // comes from the request and is validated in AuthorizeSigner. Dual sign-off
            // still requires two distinct people — one signer can never complete both legs.
            "dual" or "treasury_legal_dual" => "Dual_Signer",
            // Owner designation 2026-12-25: the owner holds single-signature release
            // authority — one genuine owner signature authorizes release, exempt from
            // the two-distinct-signatories quorum. The owner may sign either leg.
            "owner" => "Owner_Signer",
            _ => null,
        };

        public static bool IsOwnerRole(string? rosterRole) =>
            string.Equals(rosterRole, "owner", StringComparison.OrdinalIgnoreCase);

        /// <summary>The roster entry the authenticated caller is allowed to sign as, or null.</summary>
        public static EscrowSignerRosterEntry? ResolveSigner(
            IConfiguration configuration, ClaimsPrincipal? user, ILogger? logger = null)
        {
            var email = ResolveCallerEmail(user);
            var oid = ResolveCallerObjectId(user);
            if (string.IsNullOrEmpty(email) && string.IsNullOrEmpty(oid)) return null;
            return Load(configuration, logger).FirstOrDefault(e =>
                (!string.IsNullOrEmpty(email) && string.Equals(e.SignerId, email, StringComparison.OrdinalIgnoreCase)) ||
                (!string.IsNullOrEmpty(oid) && string.Equals(e.EntraObjectId, oid, StringComparison.Ordinal)));
        }
    }
}
