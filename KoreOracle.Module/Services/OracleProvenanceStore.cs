using System.Security.Cryptography;
using System.Text.Json;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreOracle.Module.Services;

public sealed record OracleProvenance(string DataId, string ActualHash, string EpochId, string State, DateTime AnchoredAtUtc, IReadOnlyList<string> Sources, IReadOnlyDictionary<string, object> ProvenanceData);
public sealed record OracleIntegrityVerification(string DataId, bool IsValid, string ActualHash, string ExpectedHash, IReadOnlyList<string> Sources, DateTime VerifiedAt, IReadOnlyDictionary<string, object> ProvenanceData);

public interface IOracleProvenanceStore
{
    Task<OracleProvenance> GetAsync(string dataId, CancellationToken cancellationToken);
    Task<OracleIntegrityVerification> VerifyAsync(string dataId, string expectedHash, CancellationToken cancellationToken);
}

public sealed class PostgresOracleProvenanceStore(IConfiguration configuration) : IOracleProvenanceStore
{
    public async Task<OracleProvenance> GetAsync(string dataId, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(dataId)) throw new ArgumentException("dataId is required", nameof(dataId));
        var connectionString = configuration.GetConnectionString("GenesisDb")
            ?? configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("PostgresConnection")
            ?? configuration["KORENET_SQL_CONNECTION_STRING"]
            ?? configuration["AZURE_SQL_CONNECTION_STRING"]
            ?? configuration["KORENET_PG_CONNECTION_STRING"]
            ?? configuration["POSTGRES_CONNECTION_STRING"];
        if (string.IsNullOrWhiteSpace(connectionString)) throw new OracleProviderException("Genesis provenance database is not configured");

        await using var connection = KoreDb.CreateResolved(connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = connection.CreateCommand();
        command.CommandText = KoreDb.Sql("SELECT epoch_id, state, anchored_at_utc, anchor_json FROM genesis_anchors ORDER BY anchored_at_utc DESC LIMIT 100", null, null);
        await using var reader = await command.ExecuteReaderAsync(cancellationToken);
        while (await reader.ReadAsync(cancellationToken))
        {
            var match = FindInAnchorJson(dataId, reader.GetString(3), reader.GetString(0), reader.GetString(1), reader.GetDateTime(2));
            if (match is not null) return match;
        }
        throw new OracleProviderException($"No anchored provenance record exists for {dataId}");
    }

    public async Task<OracleIntegrityVerification> VerifyAsync(string dataId, string expectedHash, CancellationToken cancellationToken)
    {
        if (!TryParseSha256(expectedHash, out var expected)) throw new ArgumentException("expectedHash must be a 64-character SHA-256 hex digest", nameof(expectedHash));
        var provenance = await GetAsync(dataId, cancellationToken);
        var actual = Convert.FromHexString(provenance.ActualHash);
        return new(dataId, CryptographicOperations.FixedTimeEquals(actual, expected), provenance.ActualHash, expectedHash.ToLowerInvariant(), provenance.Sources, DateTime.UtcNow, provenance.ProvenanceData);
    }

    public static OracleProvenance? FindInAnchorJson(string dataId, string anchorJson, string epochId, string state, DateTime anchoredAtUtc)
    {
        using var document = JsonDocument.Parse(anchorJson);
        if (!TryProperty(document.RootElement, "merkle_tree", "merkleTree", out var tree) || !TryProperty(tree, "nodes", "Nodes", out var nodes) || nodes.ValueKind != JsonValueKind.Array) return null;
        foreach (var node in nodes.EnumerateArray())
        {
            if (!TryProperty(node, "dataId", "DataId", out var id) || !string.Equals(id.GetString(), dataId, StringComparison.Ordinal)) continue;
            if (!TryProperty(node, "hash", "Hash", out var hash) || string.IsNullOrWhiteSpace(hash.GetString())) throw new OracleProviderException($"Anchored provenance record for {dataId} has no hash");
            var digest = hash.GetString()!.ToLowerInvariant();
            if (!TryParseSha256(digest, out _)) throw new OracleProviderException($"Anchored provenance record for {dataId} has an invalid hash");
            return new(dataId, digest, epochId, state, DateTime.SpecifyKind(anchoredAtUtc, DateTimeKind.Utc), ["postgres:genesis_anchors", $"genesis:{epochId}"], new Dictionary<string, object> { ["epochId"] = epochId, ["state"] = state, ["anchoredAtUtc"] = anchoredAtUtc });
        }
        return null;
    }

    private static bool TryProperty(JsonElement element, string first, string second, out JsonElement value) => element.TryGetProperty(first, out value) || element.TryGetProperty(second, out value);

    private static bool TryParseSha256(string value, out byte[] bytes)
    {
        bytes = [];
        if (value.Length != 64) return false;
        try { bytes = Convert.FromHexString(value); return bytes.Length == 32; }
        catch (FormatException) { return false; }
    }
}