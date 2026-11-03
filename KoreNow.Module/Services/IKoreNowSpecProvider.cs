using System.Text.Json.Nodes;

namespace KoreNow.Module.Services;

/// <summary>
/// Serves the KoreNow v8.0.0-omniverse declared-spec configs
/// (config/korenow, config/vaults, config/koreos, config/koresphere).
/// Fail-closed: specs that fail to load are reported, never fabricated.
/// </summary>
public interface IKoreNowSpecProvider
{
    /// <summary>True when every required spec loaded and parsed.</summary>
    bool IsAvailable { get; }

    /// <summary>Load/parse errors encountered at startup (empty when healthy).</summary>
    IReadOnlyList<string> Errors { get; }

    /// <summary>Names of the specs that loaded successfully.</summary>
    IReadOnlyList<string> LoadedSpecs { get; }

    /// <summary>
    /// Root node of a loaded spec, e.g. "korenow/korenow-system.v8".
    /// Null when the spec did not load.
    /// </summary>
    JsonNode? GetSpec(string specName);

    /// <summary>
    /// Section of a loaded spec by dotted path, e.g.
    /// GetSection("korenow/korenow-system.v8", "KoreNowSystem.GlobalBankRegistry").
    /// Null when the spec or section is absent.
    /// </summary>
    JsonNode? GetSection(string specName, string dottedPath);
}
