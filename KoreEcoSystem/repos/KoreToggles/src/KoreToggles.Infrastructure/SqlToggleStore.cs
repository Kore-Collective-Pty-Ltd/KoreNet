using System.Text.Json;
using KoreNet.Common.Persistence;
using KoreToggles.Core.Interfaces;
using KoreToggles.Core.Models;

namespace KoreToggles.Infrastructure;

/// <summary>
/// PRODUCTION: SQL Server-backed toggle store.
/// All feature toggles and change history are persisted in the KoreNet database.
/// No in-memory fallback. Fails fast if the database is unreachable.
/// </summary>
public sealed class SqlToggleStore : IToggleStore
{
    private readonly string _connectionString;

    private const string CreateTablesSql = @"
        IF OBJECT_ID(N'dbo.toggles', 'U') IS NULL
        CREATE TABLE dbo.toggles (
            name            nvarchar(128)  NOT NULL,
            scope           nvarchar(128)  NOT NULL,
            enabled         bit            NOT NULL CONSTRAINT DF_toggles_enabled DEFAULT 0,
            string_value    nvarchar(max)  NULL,
            numeric_value   decimal(38,10) NULL,
            created_at      datetimeoffset NOT NULL CONSTRAINT DF_toggles_created DEFAULT SYSDATETIMEOFFSET(),
            modified_at     datetimeoffset NULL,
            modified_by     nvarchar(256)  NULL,
            lick_signature  nvarchar(max)  NULL,
            lick_key_id     nvarchar(64)   NULL,
            CONSTRAINT PK_toggles PRIMARY KEY (name, scope)
        );
        IF OBJECT_ID(N'dbo.toggle_changes', 'U') IS NULL
        CREATE TABLE dbo.toggle_changes (
            change_id                   nvarchar(64)   NOT NULL CONSTRAINT PK_toggle_changes PRIMARY KEY,
            toggle_name                 nvarchar(128)  NOT NULL,
            scope                       nvarchar(128)  NOT NULL,
            status                      nvarchar(32)   NOT NULL,
            requested_by                nvarchar(256)  NOT NULL,
            requested_enabled           bit            NULL,
            requested_string_value      nvarchar(max)  NULL,
            requested_numeric_value     decimal(38,10) NULL,
            requested_at                datetimeoffset NOT NULL CONSTRAINT DF_toggle_changes_requested DEFAULT SYSDATETIMEOFFSET(),
            approvals_required          int            NOT NULL CONSTRAINT DF_toggle_changes_req DEFAULT 1,
            approvals_received          int            NOT NULL CONSTRAINT DF_toggle_changes_rec DEFAULT 0,
            approvers_json              nvarchar(max)  NOT NULL CONSTRAINT DF_toggle_changes_approvers DEFAULT '[]'
        );
        IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_toggle_changes_toggle' AND object_id = OBJECT_ID(N'dbo.toggle_changes'))
        CREATE INDEX idx_toggle_changes_toggle ON dbo.toggle_changes (toggle_name, scope, requested_at DESC);

        -- Legacy scope migration: 'Core:<rest>' -> 'KoreID:<rest>'
        DELETE legacy
        FROM dbo.toggles AS legacy
        JOIN dbo.toggles AS canonical
            ON canonical.name = legacy.name
            AND canonical.scope = 'KoreID:' + SUBSTRING(legacy.scope, 6, LEN(legacy.scope))
        WHERE legacy.scope LIKE 'Core:%';

        UPDATE dbo.toggles
        SET scope = 'KoreID:' + SUBSTRING(scope, 6, LEN(scope))
        WHERE scope LIKE 'Core:%';

        UPDATE dbo.toggle_changes
        SET scope = 'KoreID:' + SUBSTRING(scope, 6, LEN(scope))
        WHERE scope LIKE 'Core:%';
    ";

    public SqlToggleStore(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        EnsureSchemaAsync().GetAwaiter().GetResult();
    }

    private async Task EnsureSchemaAsync()
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = CreateTablesSql;
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<Toggle?> GetAsync(string name, string scope, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT name, scope, enabled, string_value, numeric_value,
                   created_at, modified_at, modified_by, lick_signature, lick_key_id
            FROM dbo.toggles WHERE name = @name AND scope = @scope";
        cmd.AddParam("name", name);
        cmd.AddParam("scope", scope);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapToggle(reader);
    }

    public async Task SetAsync(Toggle toggle, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            UPDATE dbo.toggles
            SET enabled         = @enabled,
                string_value    = @stringValue,
                numeric_value   = @numericValue,
                modified_at     = @modifiedAt,
                modified_by     = @modifiedBy,
                lick_signature  = @lickSignature,
                lick_key_id     = @lickKeyId
            WHERE name = @name AND scope = @scope;
            IF @@ROWCOUNT = 0
            INSERT INTO dbo.toggles (name, scope, enabled, string_value, numeric_value, created_at, modified_at, modified_by, lick_signature, lick_key_id)
            VALUES (@name, @scope, @enabled, @stringValue, @numericValue, @createdAt, @modifiedAt, @modifiedBy, @lickSignature, @lickKeyId);";
        cmd.AddParam("name", toggle.Name);
        cmd.AddParam("scope", toggle.Scope);
        cmd.AddParam("enabled", toggle.Enabled);
        cmd.AddParam("stringValue", toggle.StringValue);
        cmd.AddParam("numericValue", toggle.NumericValue);
        cmd.AddParam("createdAt", toggle.CreatedAt);
        cmd.AddParam("modifiedAt", toggle.ModifiedAt);
        cmd.AddParam("modifiedBy", toggle.ModifiedBy);
        cmd.AddParam("lickSignature", toggle.LickSignature);
        cmd.AddParam("lickKeyId", toggle.LickKeyId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<Toggle>> GetAllForScopeAsync(string scope, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT name, scope, enabled, string_value, numeric_value,
                   created_at, modified_at, modified_by, lick_signature, lick_key_id
            FROM dbo.toggles WHERE scope = @scope ORDER BY name";
        cmd.AddParam("scope", scope);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<Toggle>();
        while (await reader.ReadAsync(ct))
            result.Add(MapToggle(reader));
        return result;
    }

    public async Task<ToggleChangeRecord?> GetChangeAsync(string changeId, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT change_id, toggle_name, scope, status, requested_by,
                   requested_enabled, requested_string_value, requested_numeric_value,
                   requested_at, approvals_required, approvals_received, approvers_json
            FROM dbo.toggle_changes WHERE change_id = @changeId";
        cmd.AddParam("changeId", changeId);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapChange(reader);
    }

    public async Task SaveChangeAsync(ToggleChangeRecord change, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            UPDATE dbo.toggle_changes
            SET status              = @status,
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
                 @approvalsRequired, @approvalsReceived, @approversJson);";
        cmd.AddParam("changeId", change.ChangeId);
        cmd.AddParam("toggleName", change.ToggleName);
        cmd.AddParam("scope", change.Scope);
        cmd.AddParam("status", change.Status);
        cmd.AddParam("requestedBy", change.RequestedBy);
        cmd.AddParam("requestedEnabled", change.RequestedEnabled);
        cmd.AddParam("requestedStringValue", change.RequestedStringValue);
        cmd.AddParam("requestedNumericValue", change.RequestedNumericValue);
        cmd.AddParam("requestedAt", change.RequestedAt);
        cmd.AddParam("approvalsRequired", change.ApprovalsRequired);
        cmd.AddParam("approvalsReceived", change.ApprovalsReceived);
        cmd.AddParam("approversJson", JsonSerializer.Serialize(change.Approvers));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<ToggleChangeRecord>> GetHistoryAsync(string toggleName, int limit = 50,
        CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT change_id, toggle_name, scope, status, requested_by,
                   requested_enabled, requested_string_value, requested_numeric_value,
                   requested_at, approvals_required, approvals_received, approvers_json
            FROM dbo.toggle_changes
            WHERE toggle_name = @toggleName
            ORDER BY requested_at DESC
            OFFSET 0 ROWS FETCH NEXT @limit ROWS ONLY";
        cmd.AddParam("toggleName", toggleName);
        cmd.AddParam("limit", limit);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<ToggleChangeRecord>();
        while (await reader.ReadAsync(ct))
            result.Add(MapChange(reader));
        return result;
    }

    private static Toggle MapToggle(System.Data.Common.DbDataReader r) => new()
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

    private static ToggleChangeRecord MapChange(System.Data.Common.DbDataReader r) => new()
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
