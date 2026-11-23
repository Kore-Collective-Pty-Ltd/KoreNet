using System.Text.Json;
using KoreToggles.Core.Interfaces;
using KoreToggles.Core.Models;
using Npgsql;

namespace KoreToggles.Infrastructure;

/// <summary>
/// PRODUCTION: PostgreSQL-backed toggle store.
/// All feature toggles and change history are persisted in the korenet_fabric database.
/// No in-memory fallback. Fails fast if the database is unreachable.
/// </summary>
public sealed class PostgresToggleStore : IToggleStore
{
    private readonly string _connectionString;

    private const string CreateTablesSql = @"
        CREATE TABLE IF NOT EXISTS toggles (
            name            TEXT        NOT NULL,
            scope           TEXT        NOT NULL,
            enabled         BOOLEAN     NOT NULL DEFAULT FALSE,
            string_value    TEXT,
            numeric_value   NUMERIC,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            modified_at     TIMESTAMPTZ,
            modified_by     TEXT,
            lick_signature  TEXT,
            lick_key_id     TEXT,
            PRIMARY KEY (name, scope)
        );
        CREATE TABLE IF NOT EXISTS toggle_changes (
            change_id                   TEXT        PRIMARY KEY,
            toggle_name                 TEXT        NOT NULL,
            scope                       TEXT        NOT NULL,
            status                      TEXT        NOT NULL,
            requested_by                TEXT        NOT NULL,
            requested_enabled           BOOLEAN,
            requested_string_value      TEXT,
            requested_numeric_value     NUMERIC,
            requested_at                TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            approvals_required          INT         NOT NULL DEFAULT 1,
            approvals_received          INT         NOT NULL DEFAULT 0,
            approvers_json              TEXT        NOT NULL DEFAULT '[]'
        );
        CREATE INDEX IF NOT EXISTS idx_toggle_changes_toggle ON toggle_changes (toggle_name, scope, requested_at DESC);

                DELETE FROM toggles AS legacy
                USING toggles AS canonical
                WHERE legacy.scope LIKE 'Core:%'
                    AND canonical.name = legacy.name
                    AND canonical.scope = 'KoreID:' || SUBSTRING(legacy.scope FROM 6);

                UPDATE toggles
                SET scope = 'KoreID:' || SUBSTRING(scope FROM 6)
                WHERE scope LIKE 'Core:%';

                UPDATE toggle_changes
                SET scope = 'KoreID:' || SUBSTRING(scope FROM 6)
                WHERE scope LIKE 'Core:%';
    ";

    public PostgresToggleStore(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        EnsureSchemaAsync().GetAwaiter().GetResult();
    }

    private async Task EnsureSchemaAsync()
    {
        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = CreateTablesSql;
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<Toggle?> GetAsync(string name, string scope, CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT name, scope, enabled, string_value, numeric_value,
                   created_at, modified_at, modified_by, lick_signature, lick_key_id
            FROM toggles WHERE name = @name AND scope = @scope";
        cmd.Parameters.AddWithValue("name", name);
        cmd.Parameters.AddWithValue("scope", scope);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapToggle(reader);
    }

    public async Task SetAsync(Toggle toggle, CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            INSERT INTO toggles (name, scope, enabled, string_value, numeric_value, created_at, modified_at, modified_by, lick_signature, lick_key_id)
            VALUES (@name, @scope, @enabled, @stringValue, @numericValue, @createdAt, @modifiedAt, @modifiedBy, @lickSignature, @lickKeyId)
            ON CONFLICT (name, scope) DO UPDATE SET
                enabled         = EXCLUDED.enabled,
                string_value    = EXCLUDED.string_value,
                numeric_value   = EXCLUDED.numeric_value,
                modified_at     = EXCLUDED.modified_at,
                modified_by     = EXCLUDED.modified_by,
                lick_signature  = EXCLUDED.lick_signature,
                lick_key_id     = EXCLUDED.lick_key_id";
        cmd.Parameters.AddWithValue("name", toggle.Name);
        cmd.Parameters.AddWithValue("scope", toggle.Scope);
        cmd.Parameters.AddWithValue("enabled", toggle.Enabled);
        cmd.Parameters.AddWithValue("stringValue", (object?)toggle.StringValue ?? DBNull.Value);
        cmd.Parameters.AddWithValue("numericValue", (object?)toggle.NumericValue ?? DBNull.Value);
        cmd.Parameters.AddWithValue("createdAt", toggle.CreatedAt);
        cmd.Parameters.AddWithValue("modifiedAt", (object?)toggle.ModifiedAt ?? DBNull.Value);
        cmd.Parameters.AddWithValue("modifiedBy", (object?)toggle.ModifiedBy ?? DBNull.Value);
        cmd.Parameters.AddWithValue("lickSignature", (object?)toggle.LickSignature ?? DBNull.Value);
        cmd.Parameters.AddWithValue("lickKeyId", (object?)toggle.LickKeyId ?? DBNull.Value);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<Toggle>> GetAllForScopeAsync(string scope, CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT name, scope, enabled, string_value, numeric_value,
                   created_at, modified_at, modified_by, lick_signature, lick_key_id
            FROM toggles WHERE scope = @scope ORDER BY name";
        cmd.Parameters.AddWithValue("scope", scope);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<Toggle>();
        while (await reader.ReadAsync(ct))
            result.Add(MapToggle(reader));
        return result;
    }

    public async Task<ToggleChangeRecord?> GetChangeAsync(string changeId, CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT change_id, toggle_name, scope, status, requested_by,
                   requested_enabled, requested_string_value, requested_numeric_value,
                   requested_at, approvals_required, approvals_received, approvers_json
            FROM toggle_changes WHERE change_id = @changeId";
        cmd.Parameters.AddWithValue("changeId", changeId);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapChange(reader);
    }

    public async Task SaveChangeAsync(ToggleChangeRecord change, CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            INSERT INTO toggle_changes
                (change_id, toggle_name, scope, status, requested_by, requested_enabled,
                 requested_string_value, requested_numeric_value, requested_at,
                 approvals_required, approvals_received, approvers_json)
            VALUES
                (@changeId, @toggleName, @scope, @status, @requestedBy, @requestedEnabled,
                 @requestedStringValue, @requestedNumericValue, @requestedAt,
                 @approvalsRequired, @approvalsReceived, @approversJson)
            ON CONFLICT (change_id) DO UPDATE SET
                status              = EXCLUDED.status,
                approvals_received  = EXCLUDED.approvals_received,
                approvers_json      = EXCLUDED.approvers_json";
        cmd.Parameters.AddWithValue("changeId", change.ChangeId);
        cmd.Parameters.AddWithValue("toggleName", change.ToggleName);
        cmd.Parameters.AddWithValue("scope", change.Scope);
        cmd.Parameters.AddWithValue("status", change.Status);
        cmd.Parameters.AddWithValue("requestedBy", change.RequestedBy);
        cmd.Parameters.AddWithValue("requestedEnabled", (object?)change.RequestedEnabled ?? DBNull.Value);
        cmd.Parameters.AddWithValue("requestedStringValue", (object?)change.RequestedStringValue ?? DBNull.Value);
        cmd.Parameters.AddWithValue("requestedNumericValue", (object?)change.RequestedNumericValue ?? DBNull.Value);
        cmd.Parameters.AddWithValue("requestedAt", change.RequestedAt);
        cmd.Parameters.AddWithValue("approvalsRequired", change.ApprovalsRequired);
        cmd.Parameters.AddWithValue("approvalsReceived", change.ApprovalsReceived);
        cmd.Parameters.AddWithValue("approversJson", JsonSerializer.Serialize(change.Approvers));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<ToggleChangeRecord>> GetHistoryAsync(string toggleName, int limit = 50,
        CancellationToken ct = default)
    {
        await using var conn = new NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT change_id, toggle_name, scope, status, requested_by,
                   requested_enabled, requested_string_value, requested_numeric_value,
                   requested_at, approvals_required, approvals_received, approvers_json
            FROM toggle_changes
            WHERE toggle_name = @toggleName
            ORDER BY requested_at DESC
            LIMIT @limit";
        cmd.Parameters.AddWithValue("toggleName", toggleName);
        cmd.Parameters.AddWithValue("limit", limit);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<ToggleChangeRecord>();
        while (await reader.ReadAsync(ct))
            result.Add(MapChange(reader));
        return result;
    }

    private static Toggle MapToggle(NpgsqlDataReader r) => new()
    {
        Name = r.GetString(0),
        Scope = r.GetString(1),
        Enabled = r.GetBoolean(2),
        StringValue = r.IsDBNull(3) ? null : r.GetString(3),
        NumericValue = r.IsDBNull(4) ? null : r.GetDecimal(4),
        CreatedAt = r.GetFieldValue<DateTimeOffset>(5),
        ModifiedAt = r.IsDBNull(6) ? null : r.GetFieldValue<DateTimeOffset>(6),
        ModifiedBy = r.IsDBNull(7) ? null : r.GetString(7),
        LickSignature = r.IsDBNull(8) ? null : r.GetString(8),
        LickKeyId = r.IsDBNull(9) ? null : r.GetString(9)
    };

    private static ToggleChangeRecord MapChange(NpgsqlDataReader r) => new()
    {
        ChangeId = r.GetString(0),
        ToggleName = r.GetString(1),
        Scope = r.GetString(2),
        Status = r.GetString(3),
        RequestedBy = r.GetString(4),
        RequestedEnabled = r.IsDBNull(5) ? null : r.GetBoolean(5),
        RequestedStringValue = r.IsDBNull(6) ? null : r.GetString(6),
        RequestedNumericValue = r.IsDBNull(7) ? null : r.GetDecimal(7),
        RequestedAt = r.GetFieldValue<DateTimeOffset>(8),
        ApprovalsRequired = r.GetInt32(9),
        ApprovalsReceived = r.GetInt32(10),
        Approvers = JsonSerializer.Deserialize<List<string>>(r.GetString(11)) ?? []
    };
}
