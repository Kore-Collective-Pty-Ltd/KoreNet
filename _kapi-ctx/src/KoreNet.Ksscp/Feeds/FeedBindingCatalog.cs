using System.Text.Json;
using System.Text.Json.Serialization;
using KoreNet.Ksscp.Domain;

namespace KoreNet.Ksscp.Feeds;

/// <summary>One bank's truth-feed binding (from feeds.v1.json).</summary>
public sealed record FeedBinding
{
    public required string BankCode { get; init; }
    public required string BankName { get; init; }
    public required string SwiftCode { get; init; }
    public required string Jurisdiction { get; init; }
    public string? Region { get; init; }
    public string? BaseCurrency { get; init; }
    public required string TruthDimension { get; init; }
    public required string AuthorityClass { get; init; }
    public required IReadOnlyList<FeedChannelBinding> Channels { get; init; }
    public required string State { get; init; }
}

/// <summary>A channel inside a binding — endpoint material resolves from env at sweep time.</summary>
public sealed record FeedChannelBinding
{
    public required string Type { get; init; }          // "sftp" | "directory"
    public string? HostEnv { get; init; }
    public string? UserEnv { get; init; }
    public string? KeyPathEnv { get; init; }
    public string? HostKeySha256Env { get; init; }
    public string? RemoteDirEnv { get; init; }
    public string? DefaultRemoteDir { get; init; }
    public string? DirEnv { get; init; }
    public string? DefaultDir { get; init; }
    public IReadOnlyList<string> Formats { get; init; } = ["mt940"];
}

/// <summary>The feeds.v1.json document.</summary>
public sealed record FeedBindingCatalog
{
    public required string Version { get; init; }
    public required IReadOnlyList<FeedBinding> Bindings { get; init; }

    private static readonly JsonSerializerOptions Json = new()
    {
        PropertyNameCaseInsensitive = true,
        Converters = { new JsonStringEnumConverter() }
    };

    /// <summary>Loads the catalog; absent/invalid file returns an empty catalog, never throws.</summary>
    public static FeedBindingCatalog Load(string? path)
    {
        var empty = new FeedBindingCatalog { Version = "none", Bindings = [] };
        if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
            return empty;
        try
        {
            var doc = JsonSerializer.Deserialize<FeedBindingCatalog>(
                File.ReadAllText(path), Json);
            return doc ?? empty;
        }
        catch (Exception)
        {
            return empty;
        }
    }
}

/// <summary>Runtime resolution state of one binding.</summary>
public enum FeedBindingState
{
    /// <summary>All required env material present — feed is sweepable.</summary>
    Active,
    /// <summary>Binding declared but endpoint env vars not provisioned yet.</summary>
    PendingEndpoint,
    /// <summary>Binding explicitly disabled in config.</summary>
    Disabled,
    /// <summary>Channel type not supported by this host.</summary>
    UnsupportedChannel
}

/// <summary>Resolved view of a binding + channel for the command center / sweep.</summary>
public sealed record ResolvedFeedBinding
{
    public required FeedBinding Binding { get; init; }
    public required FeedChannelBinding Channel { get; init; }
    public required FeedBindingState State { get; init; }
    public string? Detail { get; init; }
    public SftpFeedConfig? Sftp { get; init; }
    public string? DirectoryPath { get; init; }
}

/// <summary>
/// Resolves catalog bindings against the process environment. Endpoint material
/// (host, user, key path, dirs) comes exclusively from the env vars named in the
/// binding — credentials are never in the catalog itself.
/// </summary>
public static class FeedBindingResolver
{
    public static ResolvedFeedBinding Resolve(FeedBinding binding, FeedChannelBinding channel)
    {
        if (!string.Equals(binding.State, "PROVISIONED_AWAITING_ENDPOINT", StringComparison.OrdinalIgnoreCase)
            && !string.Equals(binding.State, "ACTIVE", StringComparison.OrdinalIgnoreCase))
            return Resolved(binding, channel, FeedBindingState.Disabled, $"binding state {binding.State}");

        return channel.Type.ToLowerInvariant() switch
        {
            "sftp" => ResolveSftp(binding, channel),
            "directory" => ResolveDirectory(binding, channel),
            _ => Resolved(binding, channel, FeedBindingState.UnsupportedChannel,
                $"channel type '{channel.Type}'")
        };
    }

    private static ResolvedFeedBinding ResolveSftp(FeedBinding b, FeedChannelBinding c)
    {
        var host = Env(c.HostEnv);
        var user = Env(c.UserEnv);
        var keyPath = Env(c.KeyPathEnv);
        var remoteDir = Env(c.RemoteDirEnv) ?? c.DefaultRemoteDir ?? "/incoming/statements";
        var missing = new List<string>();
        if (host is null) missing.Add(c.HostEnv ?? "hostEnv");
        if (user is null) missing.Add(c.UserEnv ?? "userEnv");
        if (keyPath is null) missing.Add(c.KeyPathEnv ?? "keyPathEnv");
        if (missing.Count > 0)
            return Resolved(b, c, FeedBindingState.PendingEndpoint,
                $"awaiting env: {string.Join(", ", missing)}");

        return new ResolvedFeedBinding
        {
            Binding = b, Channel = c, State = FeedBindingState.Active,
            Sftp = new SftpFeedConfig
            {
                Host = host!, Username = user!, PrivateKeyPath = keyPath!,
                RemoteWatchDirectory = remoteDir,
                HostKeyFingerprintSha256 = Env(c.HostKeySha256Env),
                BankId = b.BankCode
            }
        };
    }

    private static ResolvedFeedBinding ResolveDirectory(FeedBinding b, FeedChannelBinding c)
    {
        var dir = Env(c.DirEnv) ?? c.DefaultDir;
        if (dir is null)
            return Resolved(b, c, FeedBindingState.PendingEndpoint,
                $"awaiting env: {c.DirEnv ?? "dirEnv"}");
        return new ResolvedFeedBinding
        {
            Binding = b, Channel = c, State = FeedBindingState.Active,
            DirectoryPath = dir
        };
    }

    private static string? Env(string? name)
        => string.IsNullOrWhiteSpace(name) ? null
           : Environment.GetEnvironmentVariable(name) is { } v && !string.IsNullOrWhiteSpace(v) ? v
           : null;

    private static ResolvedFeedBinding Resolved(
        FeedBinding b, FeedChannelBinding c, FeedBindingState s, string detail)
        => new() { Binding = b, Channel = c, State = s, Detail = detail };
}
