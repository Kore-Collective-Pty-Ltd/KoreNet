using System.Data.Common;
using System.Text.Json;
using KoreToggles.Core.Interfaces;
using KoreToggles.Core.Models;

namespace KoreToggles.Infrastructure;

/// <summary>
/// PRODUCTION: database-backed toggle store (SqlServer default; PostgreSQL arm
/// retained until WO-2026-1005 WS-07).
/// All feature toggles and change history are persisted in the korenet_fabric database.
/// No in-memory fallback. Fails fast if the database is unreachable.
/// </summary>
public sealed class PostgresToggleStore : IToggleStore
{
    private readonly string _connectionString;
    private readonly bool _isSql = EcoDb.IsSqlServer;

    private const string CreateTablesSqlPg = @"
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

    private const string CreateTablesSqlServer = @"
        IF OBJECT_ID(N'dbo.toggles', N'U') IS NULL
        CREATE TABLE dbo.toggles (
            name            NVARCHAR(256)   NOT NULL,
            scope           NVARCHAR(256)   NOT NULL,
            enabled         BIT             NOT NULL DEFAULT 0,
            string_value    NVARCHAR(MAX)   NULL,
            numeric_value   DECIMAL(38,10)  NULL,
            created_at      DATETIMEOFFSET  NOT NULL DEFAULT SYSUTCDATETIME(),
            modified_at     DATETIMEOFFSET  NULL,
            modified_by     NVARCHAR(256)   NULL,
            lick_signature  NVARCHAR(MAX)   NULL,
            lick_key_id     NVARCHAR(256)   NULL,
            CONSTRAINT PK_toggles PRIMARY KEY (name, scope)
        );
        IF OBJECT_ID(N'dbo.toggle_changes', N'U') IS NULL
        CREATE TABLE dbo.toggle_changes (
            change_id                   NVARCHAR(64)    NOT NULL,
            toggle_name                 NVARCHAR(256)   NOT NULL,
            scope                       NVARCHAR(256)   NOT NULL,
            status                      NVARCHAR(64)    NOT NULL,
            requested_by                NVARCHAR(256)   NOT NULL,
            requested_enabled           BIT             NULL,
            requested_string_value      NVARCHAR(MAX)   NULL,
            requested_numeric_value     DECIMAL(38,10)  NULL,
            requested_at                DATETIMEOFFSET  NOT NULL DEFAULT SYSUTCDATETIME(),
            approvals_required          INT             NOT NULL DEFAULT 1,
            approvals_received          INT             NOT NULL DEFAULT 0,
            approvers_json              NVARCHAR(MAX)   NOT NULL DEFAULT '[]',
            CONSTRAINT PK_toggle_changes PRIMARY KEY (change_id)
        );
        IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_toggle_changes_toggle' AND object_id = OBJECT_ID(N'dbo.toggle_changes'))
        CREATE INDEX idx_toggle_changes_toggle ON dbo.toggle_changes (toggle_name, scope, requested_at DESC);

        DELETE legacy FROM dbo.toggles AS legacy
        JOIN dbo.toggles AS canonical
            ON canonical.name = legacy.name
            AND canonical.scope = 'KoreID:' + SUBSTRING(legacy.scope, 6, 4000)
        WHERE legacy.scope LIKE 'Core:%';

        UPDATE dbo.toggles
        SET scope = 'KoreID:' + SUBSTRING(scope, 6, 4000)
        WHERE scope LIKE 'Core:%';

        UPDATE dbo.toggle_changes
        SET scope = 'KoreID:' + SUBSTRING(scope, 6, 4000)
        WHERE scope LIKE 'Core:%';
    ";

    public PostgresToggleStore(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        EnsureSchemaAsync().GetAwaiter().GetResult();
    }

    private async Task EnsureSchemaAsync()
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = _isSql ? CreateTablesSqlServer : CreateTablesSqlPg;
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<Toggle?> GetAsync(string name, string scope, CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $@"
            SELECT name, scope, enabled, string_value, numeric_value,
                   created_at, modified_at, modified_by, lick_signature, lick_key_id
            FROM {Table("toggles")} WHERE name = @name AND scope = @scope";
        cmd.AddParam("name", name);
        cmd.AddParam("scope", scope);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapToggle(reader);
    }

    public async Task SetAsync(Toggle toggle, CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = _isSql
            ? @"
            UPDATE dbo.toggles SET
                enabled         = @enabled,
                string_value    = @stringValue,
                numeric_value   = @numericValue,
                modified_at     = @modifiedAt,
                modified_by     = @modifiedBy,
                lick_signature  = @lickSignature,
                lick_key_id     = @lickKeyId
            WHERE name = @name AND scope = @scope;
            IF @@ROWCOUNT = 0
            INSERT INTO dbo.toggles (name, scope, enabled, string_value, numeric_value, created_at, modified_at, modified_by, lick_signature, lick_key_id)
            VALUES (@name, @scope, @enabled, @stringValue, @numericValue, @createdAt, @modifiedAt, @modifiedBy, @lickSignature, @lickKeyId)"
            : @"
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
        cmd.AddParam("name", toggle.Name);
        cmd.AddParam("scope", toggle.Scope);
        cmd.AddParam("enabled", toggle.Enabled);
        cmd.AddParam("stringValue", (object?)toggle.StringValue ?? DBNull.Value);
        cmd.AddParam("numericValue", (object?)toggle.NumericValue ?? DBNull.Value);
        cmd.AddParam("createdAt", toggle.CreatedAt);
        cmd.AddParam("modifiedAt", (object?)toggle.ModifiedAt ?? DBNull.Value);
        cmd.AddParam("modifiedBy", (object?)toggle.ModifiedBy ?? DBNull.Value);
        cmd.AddParam("lickSignature", (object?)toggle.LickSignature ?? DBNull.Value);
        cmd.AddParam("lickKeyId", (object?)toggle.LickKeyId ?? DBNull.Value);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<Toggle>> GetAllForScopeAsync(string scope, CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $@"
            SELECT name, scope, enabled, string_value, numeric_value,
                   created_at, modified_at, modified_by, lick_signature, lick_key_id
            FROM {Table("toggles")} WHERE scope = @scope ORDER BY name";
        cmd.AddParam("scope", scope);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<Toggle>();
        while (await reader.ReadAsync(ct))
            result.Add(MapToggle(reader));
        return result;
    }

    public async Task<ToggleChangeRecord?> GetChangeAsync(string changeId, CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $@"
            SELECT change_id, toggle_name, scope, status, requested_by,
                   requested_enabled, requested_string_value, requested_numeric_value,
                   requested_at, approvals_required, approvals_received, approvers_json
            FROM {Table("toggle_changes")} WHERE change_id = @changeId";
        cmd.AddParam("changeId", changeId);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapChange(reader);
    }

    public async Task SaveChangeAsync(ToggleChangeRecord change, CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = _isSql
            ? @"
            UPDATE dbo.toggle_changes SET
                status              = @status,
                approvals_received  = @approvalsReceived,
                approvers_json      = @approversJson
            WHERE change_id = @changeId;
            IF @@ROWCOUNT = 0
            INSERT INTO dbo.toggle_changes
                (change_id, toggle_name, scope, status, requested_by, requested_enabled,
                 requested_string_value, requested_numeric_value, requested_at,
                 approvals_required, approvals_received, approvers_json)
            VALUES
                (@changeId, @toggleName, @scope, @status, @requestedBy, @requestedEnabled,
                 @requestedStringValue, @requestedNumericValue, @requestedAt,
                 @approvalsRequired, @approvalsReceived, @approversJson)"
            : @"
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
        cmd.AddParam("changeId", change.ChangeId);
        cmd.AddParam("toggleName", change.ToggleName);
        cmd.AddParam("scope", change.Scope);
        cmd.AddParam("status", change.Status);
        cmd.AddParam("requestedBy", change.RequestedBy);
        cmd.AddParam("requestedEnabled", (object?)change.RequestedEnabled ?? DBNull.Value);
        cmd.AddParam("requestedStringValue", (object?)change.RequestedStringValue ?? DBNull.Value);
        cmd.AddParam("requestedNumericValue", (object?)change.RequestedNumericValue ?? DBNull.Value);
        cmd.AddParam("requestedAt", change.RequestedAt);
        cmd.AddParam("approvalsRequired", change.ApprovalsRequired);
        cmd.AddParam("approvalsReceived", change.ApprovalsReceived);
        cmd.AddParam("approversJson", JsonSerializer.Serialize(change.Approvers));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<ToggleChangeRecord>> GetHistoryAsync(string toggleName, int limit = 50,
        CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = _isSql
            ? @"
            SELECT TOP (@limit) change_id, toggle_name, scope, status, requested_by,
                   requested_enabled, requested_string_value, requested_numeric_value,
                   requested_at, approvals_required, approvals_received, approvers_json
            FROM dbo.toggle_changes
            WHERE toggle_name = @toggleName
            ORDER BY requested_at DESC"
            : @"
            SELECT change_id, toggle_name, scope, status, requested_by,
                   requested_enabled, requested_string_value, requested_numeric_value,
                   requested_at, approvals_required, approvals_received, approvers_json
            FROM toggle_changes
            WHERE toggle_name = @toggleName
            ORDER BY requested_at DESC
            LIMIT @limit";
        cmd.AddParam("toggleName", toggleName);
        cmd.AddParam("limit", limit);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<ToggleChangeRecord>();
        while (await reader.ReadAsync(ct))
            result.Add(MapChange(reader));
        return result;
    }

    private string Table(string name) => _isSql ? $"dbo.{name}" : name;

    private static Toggle MapToggle(DbDataReader r) => new()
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

    private static ToggleChangeRecord MapChange(DbDataReader r) => new()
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
