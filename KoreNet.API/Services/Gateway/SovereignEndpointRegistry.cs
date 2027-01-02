using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.API.Services.Gateway
{
    /// <summary>
    /// Kind of downstream sovereign surface fronted by the gateway. Determines
    /// the proxy verb/shape: control-planes + mesh are read (GET) status/health
    /// surfaces; MCP servers speak JSON-RPC (POST); VectorMesh memory is a
    /// read/write memory surface (POST).
    /// </summary>
    public enum SovereignSurfaceKind
    {
        ControlPlane,
        Mcp,
        Mesh,
        Memory
    }

    /// <summary>
    /// A single downstream endpoint in the sovereign fabric. The base URL is
    /// resolved from an environment variable (in-cluster service DNS / public
    /// mesh host) so nothing is hardcoded to a secret or a single environment.
    /// </summary>
    public sealed class SovereignEndpoint
    {
        public required string Key { get; init; }
        public required SovereignSurfaceKind Kind { get; init; }
        /// <summary>Environment variable holding the base URL for this endpoint.</summary>
        public required string BaseUrlEnvVar { get; init; }
        /// <summary>Fallback base URL used when the env var is unset (in-cluster DNS).</summary>
        public required string DefaultBaseUrl { get; init; }
        /// <summary>Relative path appended for a read/status probe (control-plane / mesh).</summary>
        public string StatusPath { get; init; } = "/health";
        /// <summary>Human description surfaced in the catalog.</summary>
        public string Description { get; init; } = string.Empty;
        /// <summary>Declared tier: <c>Read</c> or <c>WriteGated</c>.</summary>
        public string Tier { get; init; } = "Read";
        /// <summary>Whether the API proxy may POST tool calls. Catalogue registration alone never grants this.</summary>
        public bool ApiInvoke { get; init; }

        /// <summary>
        /// Resolves the base URL, applying the egress host policy to environment
        /// overrides. A rejected override fails closed; it is never silently
        /// replaced by the default.
        /// </summary>
        public bool TryResolveBaseUrl(out string baseUrl, [NotNullWhen(false)] out string? error)
        {
            var candidate = Environment.GetEnvironmentVariable(BaseUrlEnvVar) is { Length: > 0 } v
                ? v
                : DefaultBaseUrl;
            error = SovereignEndpointUrlPolicy.Validate(candidate, Kind);
            baseUrl = error is null ? candidate.TrimEnd('/') : string.Empty;
            return error is null;
        }

        /// <summary>
        /// URL for the read-only status probe. MCP transports serve health at the
        /// origin, not below their <c>/mcp</c> JSON-RPC path.
        /// </summary>
        public string StatusUrl(string resolvedBaseUrl)
        {
            var root = resolvedBaseUrl.EndsWith("/mcp", StringComparison.OrdinalIgnoreCase)
                ? new Uri(resolvedBaseUrl).GetLeftPart(UriPartial.Authority)
                : resolvedBaseUrl;
            return root + StatusPath;
        }
    }

    /// <summary>Egress host policy: cluster DNS, KoreNet public hosts over TLS, and loopback for mesh and MCP sidecars.</summary>
    public static class SovereignEndpointUrlPolicy
    {
        public static string? Validate(string url, SovereignSurfaceKind kind)
        {
            if (!Uri.TryCreate(url, UriKind.Absolute, out var uri) ||
                (uri.Scheme != Uri.UriSchemeHttp && uri.Scheme != Uri.UriSchemeHttps))
                return "base URL must be an absolute http(s) URL";
            if (!string.IsNullOrEmpty(uri.UserInfo) || !string.IsNullOrEmpty(uri.Query) || !string.IsNullOrEmpty(uri.Fragment))
                return "base URL must not carry credentials, query or fragment";

            var host = uri.IdnHost.ToLowerInvariant();
            if (host == "localhost" || (IPAddress.TryParse(host, out var ip) && IPAddress.IsLoopback(ip)))
                return kind is SovereignSurfaceKind.Mesh or SovereignSurfaceKind.Mcp
                    ? null
                    : "loopback is only permitted for mesh surfaces and MCP sidecars";
            if (IPAddress.TryParse(host, out _))
                return "IP-address hosts are not permitted";
            if (host.EndsWith(".svc.cluster.local", StringComparison.Ordinal) || host.EndsWith(".svc", StringComparison.Ordinal))
                return null;
            if (host.EndsWith(".korenet.cloud", StringComparison.Ordinal))
                return uri.Scheme == Uri.UriSchemeHttps ? null : "public KoreNet hosts require https";
            return $"host '{host}' is outside the sovereign egress allow-list";
        }
    }

    /// <summary>Validated, immutable view of the canonical registry (config/fleet/mcp-hub.json).</summary>
    public sealed class SovereignRegistry
    {
        private static readonly Regex KeyPattern = new("^[a-z0-9][a-z0-9-]{0,59}$", RegexOptions.CultureInvariant);
        private static readonly Regex EnvVarPattern = new("^[A-Z][A-Z0-9_]*$", RegexOptions.CultureInvariant);

        public required string Version { get; init; }
        /// <summary>SHA-256 of the canonical file with line endings normalised to LF.</summary>
        public required string Digest { get; init; }
        public required IReadOnlyList<SovereignEndpoint> Endpoints { get; init; }
        /// <summary>Retired key → replacement key. Retired entries are never routable.</summary>
        public required IReadOnlyDictionary<string, string> Retired { get; init; }

        /// <summary>Parses and validates the registry; any violation rejects the whole configuration.</summary>
        public static SovereignRegistry Parse(string json)
        {
            var normalised = json.TrimStart('\uFEFF').Replace("\r\n", "\n");
            var digest = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(normalised))).ToLowerInvariant();
            using var document = JsonDocument.Parse(normalised);
            var root = document.RootElement;
            var errors = new List<string>();

            var version = Text(root, "version");
            if (string.IsNullOrWhiteSpace(version))
                errors.Add("version is required");
            if (root.ValueKind != JsonValueKind.Object ||
                !root.TryGetProperty("servers", out var servers) || servers.ValueKind != JsonValueKind.Array)
                throw Invalid(new[] { "servers array is required" });

            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var endpoints = new List<SovereignEndpoint>();
            var retired = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

            foreach (var entry in servers.EnumerateArray())
            {
                var key = Text(entry, "key") ?? string.Empty;
                if (!KeyPattern.IsMatch(key)) { errors.Add($"invalid key '{key}'"); continue; }
                if (!seen.Add(key)) { errors.Add($"duplicate key '{key}'"); continue; }

                if (!entry.TryGetProperty("deployed", out var deployedValue) ||
                    deployedValue.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                { errors.Add($"{key}: deployed must be a boolean"); continue; }
                var deployed = deployedValue.GetBoolean();
                var kindName = Text(entry, "kind") ?? string.Empty;
                var tier = Text(entry, "tier") ?? string.Empty;
                if (tier is not ("Read" or "WriteGated"))
                    errors.Add($"{key}: tier must be Read or WriteGated");

                if (Flag(entry, "retired", key, errors))
                {
                    var replacement = Text(entry, "replacedBy") ?? string.Empty;
                    if (deployed) errors.Add($"{key}: retired entries must not be deployed");
                    if (replacement.Length == 0) errors.Add($"{key}: retired entries require replacedBy");
                    retired[key] = replacement;
                    continue;
                }
                if (!deployed) continue;

                if (!Enum.TryParse<SovereignSurfaceKind>(kindName, ignoreCase: false, out var kind) ||
                    !Enum.IsDefined(kind) || kindName != kind.ToString())
                { errors.Add($"{key}: unsupported deployed kind '{kindName}'"); continue; }

                var envVar = Text(entry, "baseUrlEnvVar") ?? string.Empty;
                var url = Text(entry, "defaultBaseUrl") ?? string.Empty;
                var statusPath = Text(entry, "statusPath") ?? "/health";
                if (!EnvVarPattern.IsMatch(envVar)) errors.Add($"{key}: invalid baseUrlEnvVar");
                if (SovereignEndpointUrlPolicy.Validate(url, kind) is { } urlError) errors.Add($"{key}: {urlError}");
                if (!statusPath.StartsWith('/') || statusPath.Contains("..") || statusPath.Contains("//") ||
                    statusPath.Contains('?') || statusPath.Contains('#'))
                    errors.Add($"{key}: invalid statusPath");
                var apiInvoke = Flag(entry, "apiInvoke", key, errors);
                if (apiInvoke && kind != SovereignSurfaceKind.Mcp) errors.Add($"{key}: apiInvoke is only valid for Mcp");

                endpoints.Add(new SovereignEndpoint
                {
                    Key = key,
                    Kind = kind,
                    BaseUrlEnvVar = envVar,
                    DefaultBaseUrl = url,
                    StatusPath = statusPath,
                    Tier = tier,
                    ApiInvoke = apiInvoke,
                    Description = Text(entry, "description") ?? string.Empty,
                });
            }

            foreach (var (key, replacement) in retired)
                if (replacement.Length > 0 && endpoints.All(e => !string.Equals(e.Key, replacement, StringComparison.OrdinalIgnoreCase)))
                    errors.Add($"{key}: replacedBy '{replacement}' is not a deployed endpoint");
            if (endpoints.Count == 0) errors.Add("no deployed endpoints");
            if (errors.Count > 0) throw Invalid(errors);

            return new SovereignRegistry
            {
                Version = version!,
                Digest = digest,
                Endpoints = endpoints.AsReadOnly(),
                Retired = retired,
            };
        }

        private static InvalidOperationException Invalid(IEnumerable<string> errors)
            => new("Invalid sovereign endpoint registry: " + string.Join("; ", errors));

        private static string? Text(JsonElement element, string name)
            => element.ValueKind == JsonValueKind.Object && element.TryGetProperty(name, out var v) &&
               v.ValueKind == JsonValueKind.String ? v.GetString() : null;

        private static bool Flag(JsonElement element, string name, string key, List<string> errors)
        {
            if (!element.TryGetProperty(name, out var v))
                return false;
            if (v.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                errors.Add($"{key}: {name} must be a boolean");
            return v.ValueKind == JsonValueKind.True;
        }
    }

    /// <summary>
    /// The authoritative, allow-listed registry of sovereign endpoints the
    /// gateway is permitted to proxy to. Deny-by-default: a caller may only
    /// reach a key present here. Built from config/fleet/mcp-hub.json, which is
    /// embedded at build time so the runtime allow-list cannot be altered in place.
    /// </summary>
    public static class SovereignEndpointRegistry
    {
        public const string ResourceName = "KoreNet.API.fleet.mcp-hub.json";

        private static readonly SovereignRegistry Registry = LoadEmbedded();

        public static IReadOnlyList<SovereignEndpoint> Endpoints => Registry.Endpoints;
        public static string Version => Registry.Version;
        public static string Digest => Registry.Digest;

        public static SovereignEndpoint? Find(string key)
            => Endpoints.FirstOrDefault(e => string.Equals(e.Key, key, StringComparison.OrdinalIgnoreCase));

        public static string? ReplacementFor(string key)
            => Registry.Retired.TryGetValue(key, out var replacement) ? replacement : null;

        public static IEnumerable<SovereignEndpoint> OfKind(SovereignSurfaceKind kind)
            => Endpoints.Where(e => e.Kind == kind);

        private static SovereignRegistry LoadEmbedded()
        {
            using var stream = typeof(SovereignEndpointRegistry).Assembly.GetManifestResourceStream(ResourceName)
                ?? throw new InvalidOperationException($"Embedded registry {ResourceName} is missing");
            using var reader = new StreamReader(stream, Encoding.UTF8);
            return SovereignRegistry.Parse(reader.ReadToEnd());
        }
    }
}
