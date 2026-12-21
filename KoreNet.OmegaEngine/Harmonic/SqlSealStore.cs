using System.Data;
using System.Data.Common;
using System.Text.Json;

namespace KoreNet.OmegaEngine.Harmonic;

/// <summary>
/// MSSQL persistence for harmonic seals — schema omega_seal
/// (migrations-sql/omega-cascade-store.sql §2). The host injects the
/// authenticated <see cref="DbConnection"/>; this class owns no credentials.
/// </summary>
public sealed class SqlSealStore
{
    private const string Schema = "omega_seal";
    private static readonly JsonSerializerOptions Json = new();

    private readonly DbConnection _connection;

    public SqlSealStore(DbConnection connection) => _connection = connection;

    public async Task SaveAsync(HarmonicSeal seal)
    {
        await EnsureOpenAsync();
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"""
            INSERT INTO {Schema}.seals
                (seal_id, tier, evidence_root, ledger_root, dependency_root,
                 policy_commitment, authority_commitment, signatures_json,
                 scope, limitations_json, previous_seal_id, constituents_json,
                 commitment, sealed_at)
            VALUES (@id, @tier, @er, @lr, @dr, @pc, @ac, @sj, @sc, @lj, @prev, @cj, @c, @t);
            """;
        Bind(cmd, "@id", seal.SealId);
        Bind(cmd, "@tier", seal.Tier.ToString());
        Bind(cmd, "@er", seal.EvidenceRoot);
        Bind(cmd, "@lr", seal.LedgerRoot);
        Bind(cmd, "@dr", seal.DependencyRoot);
        Bind(cmd, "@pc", seal.PolicyCommitment);
        Bind(cmd, "@ac", seal.AuthorityCommitment);
        Bind(cmd, "@sj", JsonSerializer.Serialize(seal.Signatures, Json));
        Bind(cmd, "@sc", seal.Scope);
        Bind(cmd, "@lj", JsonSerializer.Serialize(seal.Limitations, Json));
        Bind(cmd, "@prev", (object?)seal.PreviousSealId ?? DBNull.Value);
        Bind(cmd, "@cj", JsonSerializer.Serialize(seal.ConstituentSealIds, Json));
        Bind(cmd, "@c", seal.Commitment);
        Bind(cmd, "@t", seal.Timestamp);
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<HarmonicSeal?> GetAsync(string sealId)
    {
        await EnsureOpenAsync();
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"SELECT tier, evidence_root, ledger_root, dependency_root, policy_commitment, authority_commitment, signatures_json, scope, limitations_json, previous_seal_id, constituents_json, commitment, sealed_at FROM {Schema}.seals WHERE seal_id = @id;";
        Bind(cmd, "@id", sealId);
        await using var r = await cmd.ExecuteReaderAsync();
        if (!await r.ReadAsync()) return null;
        return new HarmonicSeal(
            SealId: sealId,
            Tier: Enum.Parse<SealTier>(r.GetString(0)),
            EvidenceRoot: r.GetString(1),
            LedgerRoot: r.GetString(2),
            DependencyRoot: r.GetString(3),
            PolicyCommitment: r.GetString(4),
            AuthorityCommitment: r.GetString(5),
            Signatures: JsonSerializer.Deserialize<List<string>>(r.GetString(6), Json) ?? [],
            Timestamp: r.GetFieldValue<DateTimeOffset>(12),
            Scope: r.GetString(7),
            Limitations: JsonSerializer.Deserialize<List<string>>(r.GetString(8), Json) ?? [],
            PreviousSealId: r.IsDBNull(9) ? null : r.GetString(9),
            ConstituentSealIds: JsonSerializer.Deserialize<List<string>>(r.GetString(10), Json) ?? [],
            Commitment: r.GetString(11));
    }

    private async Task EnsureOpenAsync()
    {
        if (_connection.State != ConnectionState.Open) await _connection.OpenAsync();
    }

    private static void Bind(DbCommand cmd, string name, object value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value;
        cmd.Parameters.Add(p);
    }
}
