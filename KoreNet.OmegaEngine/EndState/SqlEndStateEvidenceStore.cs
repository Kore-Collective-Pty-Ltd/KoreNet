using System.Data;
using System.Data.Common;
using System.Text.Json;

namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// MSSQL-backed <see cref="IEndStateEvidenceStore"/> — schema omega_endstate
/// (migrations-sql/omega-endstate-store.sql). The host injects the
/// authenticated <see cref="DbConnection"/> (Key Vault / Workload Identity per
/// house rules); this class never owns credentials.
///
/// Records are append-only: every submission and verification transition
/// writes a new row, so the table itself is the audit trail. LoadAsync returns
/// the latest record per catalogue entry.
/// </summary>
public sealed class SqlEndStateEvidenceStore : IEndStateEvidenceStore
{
    private const string Schema = "omega_endstate";
    private static readonly JsonSerializerOptions Json = new();

    private readonly DbConnection _connection;

    public SqlEndStateEvidenceStore(DbConnection connection) => _connection = connection;

    public string PersistenceMode => $"mssql:{Schema}";

    public async Task<IReadOnlyDictionary<string, OmegaEndStateEvidence>> LoadAsync(
        CancellationToken cancellationToken = default)
    {
        var items = new Dictionary<string, OmegaEndStateEvidence>(StringComparer.Ordinal);
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"""
            SELECT catalogue_id, assessed, implementation, acceptance_json,
                   external_blockers_json, compliance_findings_json, failure_findings_json,
                   source, submitted_by, verification, verified_by, verification_reason, mqsga_audit_id
            FROM {Schema}.evidence e
            WHERE e.id = (SELECT MAX(x.id) FROM {Schema}.evidence x WHERE x.catalogue_id = e.catalogue_id);
            """;
        await using var r = await cmd.ExecuteReaderAsync(cancellationToken);
        while (await r.ReadAsync(cancellationToken))
        {
            items[r.GetString(0)] = new OmegaEndStateEvidence(
                CatalogueId: r.GetString(0),
                Assessed: r.GetBoolean(1),
                Implementation: Enum.Parse<OmegaImplementationStatus>(r.GetString(2)),
                Acceptance: JsonSerializer.Deserialize<OmegaAcceptance>(r.GetString(3), Json) ?? OmegaAcceptance.None,
                ExternalBlockers: JsonSerializer.Deserialize<List<string>>(r.GetString(4), Json) ?? [],
                ComplianceFindings: JsonSerializer.Deserialize<List<string>>(r.GetString(5), Json) ?? [],
                FailureFindings: JsonSerializer.Deserialize<List<string>>(r.GetString(6), Json) ?? [])
            {
                Source = r.IsDBNull(7) ? null : r.GetString(7),
                SubmittedBy = r.IsDBNull(8) ? null : r.GetString(8),
                Verification = Enum.Parse<OmegaEvidenceVerification>(r.GetString(9)),
                VerifiedBy = r.IsDBNull(10) ? null : r.GetString(10),
                VerificationReason = r.IsDBNull(11) ? null : r.GetString(11),
                MqsgaAuditId = r.IsDBNull(12) ? null : r.GetString(12),
            };
        }
        return items;
    }

    /// <summary>All records for an entry, oldest first — the verification trail.</summary>
    public async Task<IReadOnlyList<OmegaEndStateEvidence>> HistoryAsync(
        string catalogueId, CancellationToken cancellationToken = default)
    {
        var items = new List<OmegaEndStateEvidence>();
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"""
            SELECT catalogue_id, assessed, implementation, acceptance_json,
                   external_blockers_json, compliance_findings_json, failure_findings_json,
                   source, submitted_by, verification, verified_by, verification_reason, mqsga_audit_id
            FROM {Schema}.evidence WHERE catalogue_id = @id ORDER BY id;
            """;
        Bind(cmd, "@id", catalogueId);
        await using var r = await cmd.ExecuteReaderAsync(cancellationToken);
        while (await r.ReadAsync(cancellationToken))
        {
            items.Add(new OmegaEndStateEvidence(
                CatalogueId: r.GetString(0),
                Assessed: r.GetBoolean(1),
                Implementation: Enum.Parse<OmegaImplementationStatus>(r.GetString(2)),
                Acceptance: JsonSerializer.Deserialize<OmegaAcceptance>(r.GetString(3), Json) ?? OmegaAcceptance.None,
                ExternalBlockers: JsonSerializer.Deserialize<List<string>>(r.GetString(4), Json) ?? [],
                ComplianceFindings: JsonSerializer.Deserialize<List<string>>(r.GetString(5), Json) ?? [],
                FailureFindings: JsonSerializer.Deserialize<List<string>>(r.GetString(6), Json) ?? [])
            {
                Source = r.IsDBNull(7) ? null : r.GetString(7),
                SubmittedBy = r.IsDBNull(8) ? null : r.GetString(8),
                Verification = Enum.Parse<OmegaEvidenceVerification>(r.GetString(9)),
                VerifiedBy = r.IsDBNull(10) ? null : r.GetString(10),
                VerificationReason = r.IsDBNull(11) ? null : r.GetString(11),
                MqsgaAuditId = r.IsDBNull(12) ? null : r.GetString(12),
            });
        }
        return items;
    }

    public async Task SaveAsync(OmegaEndStateEvidence evidence, CancellationToken cancellationToken = default)
    {
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        // Insert-only: the row is a point-in-time record; updates would erase
        // the submission/verification trail.
        cmd.CommandText = $"""
            INSERT INTO {Schema}.evidence
                (catalogue_id, assessed, implementation, acceptance_json,
                 external_blockers_json, compliance_findings_json, failure_findings_json,
                 source, submitted_by, verification, verified_by, verification_reason,
                 mqsga_audit_id, recorded_at)
            VALUES (@id, @assessed, @impl, @acc, @blk, @cmp, @fai, @src, @sub, @ver, @vby, @vrs, @audit, SYSDATETIMEOFFSET());
            """;
        Bind(cmd, "@id", evidence.CatalogueId);
        Bind(cmd, "@assessed", evidence.Assessed);
        Bind(cmd, "@impl", evidence.Implementation.ToString());
        Bind(cmd, "@acc", JsonSerializer.Serialize(evidence.Acceptance, Json));
        Bind(cmd, "@blk", JsonSerializer.Serialize(evidence.ExternalBlockers, Json));
        Bind(cmd, "@cmp", JsonSerializer.Serialize(evidence.ComplianceFindings, Json));
        Bind(cmd, "@fai", JsonSerializer.Serialize(evidence.FailureFindings, Json));
        Bind(cmd, "@src", (object?)evidence.Source ?? DBNull.Value);
        Bind(cmd, "@sub", (object?)evidence.SubmittedBy ?? DBNull.Value);
        Bind(cmd, "@ver", evidence.Verification.ToString());
        Bind(cmd, "@vby", (object?)evidence.VerifiedBy ?? DBNull.Value);
        Bind(cmd, "@vrs", (object?)evidence.VerificationReason ?? DBNull.Value);
        Bind(cmd, "@audit", (object?)evidence.MqsgaAuditId ?? DBNull.Value);
        await cmd.ExecuteNonQueryAsync(cancellationToken);
    }

    private async Task EnsureOpenAsync(CancellationToken cancellationToken)
    {
        if (_connection.State != ConnectionState.Open)
            await _connection.OpenAsync(cancellationToken);
    }

    private static void Bind(DbCommand cmd, string name, object value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value;
        cmd.Parameters.Add(p);
    }
}
