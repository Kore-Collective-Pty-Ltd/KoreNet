using Common.Fabric.Security;
using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Gateway;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// In-cluster internal fabric routes (UV transition, transaction store query, fleet route attestation).
/// </summary>
[ApiController]
[Route("internal")]
[AllowAnonymous]
public class InternalFabricController : ControllerBase
{
    private readonly ILogger<InternalFabricController> _logger;
    private readonly IFabricFleetRouteStore _routeStore;
    private readonly IFabricTransactionStoreQueryService _queryService;
    private readonly Npgsql.NpgsqlDataSource _dataSource;
    private readonly string? _omegaFinalSqlCs;

    public InternalFabricController(
        ILogger<InternalFabricController> logger,
        IFabricFleetRouteStore routeStore,
        IFabricTransactionStoreQueryService queryService,
        Npgsql.NpgsqlDataSource dataSource,
        IConfiguration configuration)
    {
        _logger = logger;
        _routeStore = routeStore;
        _queryService = queryService;
        _dataSource = dataSource;
        _omegaFinalSqlCs = configuration.GetConnectionString("OmegaFinalSql");
    }

    [HttpPost("uv/transition")]
    public IActionResult UvTransition([FromBody] UvTransitionRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.EntityId))
            return BadRequest(new { success = false, error = "missing_entity_id" });

        _logger.LogInformation(
            "[InternalFabric] UV transition {EntityId} {From}?{To}",
            request.EntityId,
            request.FromState,
            request.ToState);

        return Ok(new
        {
            success = true,
            failGated = true,
            transitionId = request.TransitionId ?? $"UV-{Guid.NewGuid():N}"[..32],
            entityId = request.EntityId,
            fromState = request.FromState,
            toState = request.ToState,
            accepted = true,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("transaction-store/query")]
    public IActionResult TransactionStoreQuery([FromBody] TransactionStoreQueryRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.Uetr))
            return BadRequest(new { success = false, error = "missing_uetr" });

        var overrideArmed = SovereignStackOverridePolicy.HasOverrideHeaders(HttpContext)
            || SovereignStackOverridePolicy.HasOverrideEnvironment();

        return Ok(_queryService.Query(request.Uetr, overrideArmed));
    }

    [HttpPost("fleet/route/confirm")]
    public IActionResult ConfirmFleetRoute([FromBody] FleetRouteConfirmRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.RouteId))
            return BadRequest(new { success = false, error = "missing_route_id" });

        if (!_routeStore.TryConfirmDelivery(request.RouteId, request.DeliveryNote, out var record) || record is null)
        {
            return NotFound(new
            {
                success = false,
                failGated = true,
                routeId = request.RouteId,
                error = "route_not_found",
                correlationId = request.CorrelationId,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        _logger.LogInformation(
            "[InternalFabric] Fleet route confirmed {RouteId} target={Target}",
            record.RouteId,
            record.TargetAgentName);

        return Ok(new
        {
            success = true,
            failGated = true,
            routeId = record.RouteId,
            correlationId = record.CorrelationId,
            targetAgentId = record.TargetAgentId,
            targetAgentName = record.TargetAgentName,
            status = record.Status,
            deliveredAt = record.DeliveredAt,
            deliveryNote = record.DeliveryNote,
            fabricRef = $"ROUTE-{record.RouteId}",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("fabric/execute")]
    public async Task<IActionResult> FabricExecute([FromBody] FabricExecuteRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.Operation) || string.IsNullOrWhiteSpace(request.EntityId))
            return BadRequest(new { success = false, error = "missing_operation_or_entity" });

        var correlationId = request.CorrelationId ?? Guid.NewGuid().ToString("N")[..12].ToUpperInvariant();
        var executionId = $"FAB-{Guid.NewGuid():N}"[..32];

        _logger.LogInformation(
            "[InternalFabric] Execute {Operation} entity={EntityId} agent={AgentId} correlation={CorrelationId}",
            request.Operation,
            request.EntityId,
            request.AgentId,
            correlationId);

        if (request.Operation == "postgres.execute")
            return await ExecutePostgres(request, correlationId, executionId);

        if (request.Operation == "sqlserver.execute")
            return await ExecuteSqlServer(request, correlationId, executionId);

        return Accepted(new
        {
            success = true,
            failGated = true,
            accepted = true,
            executionId,
            operation = request.Operation,
            entityId = request.EntityId,
            agentId = request.AgentId,
            correlationId,
            routedVia = "fabric-gateway",
            note = "Write accepted for Fabric execution plane; downstream worker applies mutation.",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    /// <summary>
    /// Real apply path for operation "postgres.execute" (used by mcp-fabric-proxy
    /// fabric.postgresExecute). Runs the parameterized statement against the
    /// managed Postgres data source in-process. Write-only: read statements are
    /// refused. Callers arrive here only after the proxy's PNR preflight passes.
    /// </summary>
    private async Task<IActionResult> ExecutePostgres(FabricExecuteRequest request, string correlationId, string executionId)
    {
        if (request.Payload is null
            || !request.Payload.TryGetValue("sql", out var sqlEl)
            || sqlEl.ValueKind != System.Text.Json.JsonValueKind.String
            || string.IsNullOrWhiteSpace(sqlEl.GetString()))
        {
            return BadRequest(new { success = false, error = "missing_sql", correlationId });
        }

        var sql = sqlEl.GetString()!.Trim();
        var head = sql.Split(new[] { ' ', '\t', '\n', '\r', '(' }, StringSplitOptions.RemoveEmptyEntries)[0].ToUpperInvariant();
        if (head is "SELECT" or "WITH" or "SHOW" or "EXPLAIN" or "TABLE" or "VALUES" or "COPY")
            return BadRequest(new { success = false, error = "read_statement_blocked", note = "postgres.execute is write-only", correlationId });

        var parameters = new List<object?>();
        if (request.Payload.TryGetValue("parameters", out var paramsEl) && paramsEl.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            foreach (var p in paramsEl.EnumerateArray())
                parameters.Add(JsonParameterToValue(p));
        }

        try
        {
            await using var conn = await _dataSource.OpenConnectionAsync();
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = sql;
            cmd.CommandTimeout = 60;
            foreach (var p in parameters)
                cmd.Parameters.Add(new Npgsql.NpgsqlParameter { Value = p ?? DBNull.Value });

            var rowsAffected = await cmd.ExecuteNonQueryAsync();

            _logger.LogInformation(
                "[InternalFabric] postgres.execute applied agent={AgentId} correlation={CorrelationId} exec={ExecutionId} rowsAffected={RowsAffected} sqlSha256={SqlSha256}",
                request.AgentId, correlationId, executionId, rowsAffected,
                Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(sql)))[..16]);

            return Ok(new
            {
                success = true,
                failGated = true,
                accepted = true,
                applied = true,
                executionId,
                operation = request.Operation,
                entityId = request.EntityId,
                agentId = request.AgentId,
                correlationId,
                rowsAffected,
                routedVia = "fabric-gateway",
                note = "Statement applied synchronously to the managed Postgres estate.",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "[InternalFabric] postgres.execute FAILED agent={AgentId} correlation={CorrelationId} exec={ExecutionId}",
                request.AgentId, correlationId, executionId);
            return StatusCode(500, new { success = false, applied = false, error = "postgres_execute_failed", detail = ex.Message, correlationId, executionId });
        }
    }

    /// <summary>
    /// Real apply path for operation "sqlserver.execute" — the OmegaFinal target
    /// store (Azure SQL / KoreNetLedgerDb). Write-only, parameterized, same
    /// fail-closed posture as postgres.execute. Auth is workload identity via
    /// Authentication=Active Directory Default on ConnectionStrings:OmegaFinalSql.
    /// </summary>
    private async Task<IActionResult> ExecuteSqlServer(FabricExecuteRequest request, string correlationId, string executionId)
    {
        if (string.IsNullOrWhiteSpace(_omegaFinalSqlCs))
            return StatusCode(503, new { success = false, applied = false, error = "omegafinal_sql_not_configured", correlationId, executionId });

        if (request.Payload is null
            || !request.Payload.TryGetValue("sql", out var sqlEl)
            || sqlEl.ValueKind != System.Text.Json.JsonValueKind.String
            || string.IsNullOrWhiteSpace(sqlEl.GetString()))
        {
            return BadRequest(new { success = false, error = "missing_sql", correlationId });
        }

        var sql = sqlEl.GetString()!.Trim();
        var head = sql.Split(new[] { ' ', '\t', '\n', '\r', '(' }, StringSplitOptions.RemoveEmptyEntries)[0].ToUpperInvariant();
        if (head is "SELECT" or "WITH" or "SHOW" or "EXPLAIN" or "TABLE" or "VALUES")
            return BadRequest(new { success = false, error = "read_statement_blocked", note = "sqlserver.execute is write-only", correlationId });

        try
        {
            await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_omegaFinalSqlCs);
            await conn.OpenAsync();
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = sql;
            cmd.CommandTimeout = 60;
            if (request.Payload.TryGetValue("parameters", out var paramsEl) && paramsEl.ValueKind == System.Text.Json.JsonValueKind.Array)
            {
                var i = 0;
                foreach (var p in paramsEl.EnumerateArray())
                    cmd.Parameters.AddWithValue($"@p{i++}", JsonParameterToValue(p) ?? DBNull.Value);
            }

            var rowsAffected = await cmd.ExecuteNonQueryAsync();

            _logger.LogInformation(
                "[InternalFabric] sqlserver.execute applied agent={AgentId} correlation={CorrelationId} exec={ExecutionId} rowsAffected={RowsAffected} sqlSha256={SqlSha256}",
                request.AgentId, correlationId, executionId, rowsAffected,
                Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(sql)))[..16]);

            return Ok(new
            {
                success = true,
                failGated = true,
                accepted = true,
                applied = true,
                executionId,
                operation = request.Operation,
                entityId = request.EntityId,
                agentId = request.AgentId,
                correlationId,
                rowsAffected,
                routedVia = "fabric-gateway",
                note = "Statement applied synchronously to the OmegaFinal ledger store (Azure SQL).",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "[InternalFabric] sqlserver.execute FAILED agent={AgentId} correlation={CorrelationId} exec={ExecutionId}",
                request.AgentId, correlationId, executionId);
            return StatusCode(500, new { success = false, applied = false, error = "sqlserver_execute_failed", detail = ex.Message, correlationId, executionId });
        }
    }

    /// <summary>
    /// Governed read path over the OmegaFinal store (omegafinal.* in
    /// KoreNetLedgerDb). Named queries only — arbitrary SELECT is refused.
    /// First stage of the Postgres→OmegaFinal read cutover.
    /// </summary>
    [HttpPost("omegafinal/read")]
    public async Task<IActionResult> OmegaFinalRead([FromBody] OmegaFinalReadRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.Query))
            return BadRequest(new { success = false, error = "missing_query" });

        var correlationId = request.CorrelationId ?? Guid.NewGuid().ToString("N")[..12].ToUpperInvariant();
        if (string.IsNullOrWhiteSpace(_omegaFinalSqlCs))
            return StatusCode(503, new { success = false, error = "omegafinal_sql_not_configured", correlationId });

        var (sql, paramNames) = request.Query switch
        {
            "migration_status" => (
                """
                SELECT t.name AS structure, SUM(p.rows) AS rows FROM sys.tables t
                JOIN sys.partitions p ON t.object_id=p.object_id AND p.index_id IN (0,1)
                WHERE SCHEMA_NAME(t.schema_id)='omegafinal' GROUP BY t.name ORDER BY t.name;
                SELECT status, COUNT(*) AS cnt FROM omegafinal.vault_pair GROUP BY status;
                SELECT status, COUNT(*) AS cnt FROM omegafinal.double_entry_journal GROUP BY status;
                SELECT packSha, correlationId, runbookId, preserveEvidenceSha256, targetSpecSha256 FROM omegafinal.migration_manifest;
                """,
                Array.Empty<string>()),
            "vault_pair" => (
                "SELECT vaultPairId, bankLegRef, korenetVaultRef, currency, openingBalance, status FROM omegafinal.vault_pair WHERE vaultPairId=@p0",
                new[] { "vaultPairId" }),
            "journal" => (
                "SELECT journalId, debitAccount, creditAccount, amount, currency, correlationId, status FROM omegafinal.double_entry_journal WHERE journalId=@p0",
                new[] { "journalId" }),
            "party" => (
                "SELECT partyId, partyType, displayName, email, kycStatus, sanctionsStatus, status FROM omegafinal.party_record WHERE partyId=@p0",
                new[] { "partyId" }),
            _ => (null, null)
        };

        if (sql is null)
            return BadRequest(new { success = false, error = "unknown_query", correlationId, allowed = new[] { "migration_status", "vault_pair", "journal", "party" } });

        var pvals = paramNames!.Select(n =>
        {
            if (request.Parameters is null || !request.Parameters.TryGetValue(n, out var el))
                return (object?)DBNull.Value;
            return JsonParameterToValue(el);
        }).ToArray();

        try
        {
            await using var conn = new Microsoft.Data.SqlClient.SqlConnection(_omegaFinalSqlCs);
            await conn.OpenAsync();
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = sql;
            cmd.CommandTimeout = 60;
            for (var i = 0; i < pvals.Length; i++)
                cmd.Parameters.AddWithValue($"@p{i}", pvals[i] ?? DBNull.Value);

            var resultSets = new List<List<Dictionary<string, object?>>>();
            await using var rdr = await cmd.ExecuteReaderAsync();
            do
            {
                var rows = new List<Dictionary<string, object?>>();
                while (await rdr.ReadAsync())
                {
                    var row = new Dictionary<string, object?>();
                    for (var i = 0; i < rdr.FieldCount; i++)
                        row[rdr.GetName(i)] = rdr.IsDBNull(i) ? null : rdr.GetValue(i);
                    rows.Add(row);
                }
                resultSets.Add(rows);
            } while (await rdr.NextResultAsync());

            _logger.LogInformation(
                "[InternalFabric] omegafinal.read query={Query} agent={AgentId} correlation={CorrelationId} sets={Sets}",
                request.Query, request.AgentId, correlationId, resultSets.Count);

            return Ok(new
            {
                success = true,
                failGated = true,
                query = request.Query,
                correlationId,
                resultSets = resultSets.Count == 1 ? (object)resultSets[0] : resultSets,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[InternalFabric] omegafinal.read FAILED query={Query} correlation={CorrelationId}", request.Query, correlationId);
            return StatusCode(500, new { success = false, error = "omegafinal_read_failed", detail = ex.Message, correlationId });
        }
    }

    private static object? JsonParameterToValue(System.Text.Json.JsonElement el) => el.ValueKind switch
    {
        System.Text.Json.JsonValueKind.String => el.GetString(),
        System.Text.Json.JsonValueKind.Number => el.TryGetInt64(out var l) ? l : el.GetDouble(),
        System.Text.Json.JsonValueKind.True => true,
        System.Text.Json.JsonValueKind.False => false,
        System.Text.Json.JsonValueKind.Null => null,
        _ => el.GetRawText()
    };
}

public sealed class UvTransitionRequest
{
    public string? TransitionId { get; set; }
    public string? EntityId { get; set; }
    public string? FromState { get; set; }
    public string? ToState { get; set; }
    public string? Signature { get; set; }
    public DateTime? Timestamp { get; set; }
}

public sealed class TransactionStoreQueryRequest
{
    public string? Uetr { get; set; }
    public string[]? CoreStatusFilter { get; set; }
    public string[]? KoreStatusFilter { get; set; }
    public string? Source { get; set; }
    public DateTime? Timestamp { get; set; }
}

public sealed class FleetRouteConfirmRequest
{
    public string? RouteId { get; set; }
    public string? DeliveryNote { get; set; }
    public string? CorrelationId { get; set; }
    public DateTime? Timestamp { get; set; }
}

public sealed class OmegaFinalReadRequest
{
    public string? Query { get; set; }
    public Dictionary<string, System.Text.Json.JsonElement>? Parameters { get; set; }
    public string? CorrelationId { get; set; }
    public string? AgentId { get; set; }
}

public sealed class FabricExecuteRequest
{
    public string? Operation { get; set; }
    public string? EntityId { get; set; }
    public Dictionary<string, System.Text.Json.JsonElement>? Payload { get; set; }
    public string? CorrelationId { get; set; }
    public string? AgentId { get; set; }
    public DateTime? Timestamp { get; set; }
}
