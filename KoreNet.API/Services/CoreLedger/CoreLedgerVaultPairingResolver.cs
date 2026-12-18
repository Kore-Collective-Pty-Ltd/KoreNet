using Microsoft.AspNetCore.Hosting;
using YamlDotNet.Serialization;

namespace KoreNet.API.Services.CoreLedger;

public sealed record CoreLedgerVaultLink(
    string Status,
    string? VaultId,
    string? PairingId,
    string? Source,
    IReadOnlyList<string> Candidates)
{
    public const string Linked = "LINKED";
    public const string Ambiguous = "AMBIGUOUS";
    public const string NotFound = "NOT_FOUND";
}

public sealed record CoreLedgerVaultPairing(
    string VaultId, string Currency, string SwiftBic, string? PairingId, string? FileBic, string Source);

/// <summary>Resolves the configured paired vault for a bank BIC and currency (reference only; no vault state is read or changed).</summary>
public interface ICoreLedgerVaultPairingResolver
{
    CoreLedgerVaultLink Resolve(string? bic, string currency);

    /// <summary>Pairing files that could not be read; links resolved while this is non-empty may be incomplete.</summary>
    IReadOnlyList<string> LoadErrors { get; }
}

public sealed class CoreLedgerVaultPairingResolver : ICoreLedgerVaultPairingResolver
{
    private readonly Lazy<IReadOnlyList<CoreLedgerVaultPairing>> _pairings;
    private readonly ILogger<CoreLedgerVaultPairingResolver> _logger;
    private readonly List<string> _loadErrors = new();

    public CoreLedgerVaultPairingResolver(IWebHostEnvironment environment, ILogger<CoreLedgerVaultPairingResolver> logger)
        : this(logger)
    {
        _pairings = new Lazy<IReadOnlyList<CoreLedgerVaultPairing>>(
            () => Load(FindVaultConfigDirectory(environment.ContentRootPath), logger, _loadErrors));
    }

    private CoreLedgerVaultPairingResolver(ILogger<CoreLedgerVaultPairingResolver> logger)
    {
        _logger = logger;
        _pairings = new Lazy<IReadOnlyList<CoreLedgerVaultPairing>>(Array.Empty<CoreLedgerVaultPairing>);
    }

    public CoreLedgerVaultPairingResolver(
        Func<IReadOnlyList<CoreLedgerVaultPairing>> loader, ILogger<CoreLedgerVaultPairingResolver> logger)
    {
        _logger = logger;
        _pairings = new Lazy<IReadOnlyList<CoreLedgerVaultPairing>>(loader);
    }

    public IReadOnlyList<string> LoadErrors
    {
        get
        {
            _ = _pairings.Value;
            return _loadErrors;
        }
    }

    public CoreLedgerVaultLink Resolve(string? bic, string currency)
    {
        if (string.IsNullOrWhiteSpace(bic) || string.IsNullOrWhiteSpace(currency))
            return new(CoreLedgerVaultLink.NotFound, null, null, null, Array.Empty<string>());

        var matches = _pairings.Value
            .Where(p => string.Equals(p.SwiftBic, bic.Trim(), StringComparison.OrdinalIgnoreCase)
                && string.Equals(p.Currency, currency.Trim(), StringComparison.OrdinalIgnoreCase))
            .ToList();
        if (matches.Count == 0)
            return new(CoreLedgerVaultLink.NotFound, null, null, null, Array.Empty<string>());

        var bankOwned = matches
            .Where(p => string.Equals(p.FileBic, bic.Trim(), StringComparison.OrdinalIgnoreCase))
            .ToList();
        var pool = bankOwned.Count > 0 ? bankOwned : matches;
        var vaultIds = pool.Select(p => p.VaultId).Distinct(StringComparer.OrdinalIgnoreCase).OrderBy(v => v).ToList();
        if (vaultIds.Count != 1)
        {
            return new(CoreLedgerVaultLink.Ambiguous, null, null, null,
                matches.Select(p => p.VaultId).Distinct(StringComparer.OrdinalIgnoreCase).OrderBy(v => v).ToList());
        }

        var chosen = pool.First(p => string.Equals(p.VaultId, vaultIds[0], StringComparison.OrdinalIgnoreCase));
        return new(CoreLedgerVaultLink.Linked, chosen.VaultId, chosen.PairingId, chosen.Source, vaultIds);
    }

    private static string? FindVaultConfigDirectory(string contentRoot)
    {
        foreach (var candidate in new[]
                 {
                     Path.Combine(contentRoot, "config", "vaults"),
                     Path.Combine(contentRoot, "..", "config", "vaults"),
                 })
        {
            if (Directory.Exists(candidate))
                return candidate;
        }
        return null;
    }

    public static IReadOnlyList<CoreLedgerVaultPairing> Load(string? directory, ILogger logger, List<string>? errors = null)
    {
        var result = new List<CoreLedgerVaultPairing>();
        if (directory == null)
        {
            logger.LogWarning("CoreLedger vault pairing directory config/vaults not found; deposits will not be vault-linked");
            errors?.Add("config/vaults directory not found");
            return result;
        }

        var deserializer = new DeserializerBuilder().IgnoreUnmatchedProperties().Build();
        foreach (var file in Directory.EnumerateFiles(directory, "*pairing*.yaml").OrderBy(f => f, StringComparer.Ordinal))
        {
            try
            {
                if (deserializer.Deserialize<object>(File.ReadAllText(file)) is not Dictionary<object, object> root)
                    continue;
                var fileBic = Scalar(root, "bic");
                var pairingId = Scalar(root, "pairingId") ?? Scalar(root, "pairing_id");
                if (!root.TryGetValue("vaults", out var vaults) || vaults is not List<object> entries)
                    continue;
                foreach (var entry in entries.OfType<Dictionary<object, object>>())
                {
                    var vaultId = Scalar(entry, "vault_id");
                    var currency = Scalar(entry, "currency");
                    var swift = Scalar(entry, "swift_bic") ?? fileBic;
                    if (vaultId != null && currency != null && swift != null)
                        result.Add(new(vaultId, currency, swift, pairingId, fileBic, Path.GetFileName(file)));
                }
            }
            catch (Exception ex) when (ex is YamlDotNet.Core.YamlException or IOException)
            {
                logger.LogWarning(ex, "Skipping unreadable vault pairing file {File}", Path.GetFileName(file));
                errors?.Add($"{Path.GetFileName(file)}: {ex.Message}");
            }
        }
        return result;
    }

    private static string? Scalar(Dictionary<object, object> map, string key) =>
        map.TryGetValue(key, out var value) && value is string s && !string.IsNullOrWhiteSpace(s) ? s.Trim() : null;
}
