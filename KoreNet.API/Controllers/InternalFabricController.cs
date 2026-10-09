using Common.Fabric.Security;
using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Gateway;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using System.Data.Common;
using KoreNet.Common.Persistence;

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
    private readonly DbDataSource _dataSource;
    private readonly string? _omegaFinalSqlCs;
    private readonly IConfiguration _configuration;
    private readonly Fabric.Data.Data.FabricDbContext _fabricDb;

    public InternalFabricController(
        ILogger<InternalFabricController> logger,
        IFabricFleetRouteStore routeStore,
        IFabricTransactionStoreQueryService queryService,
        DbDataSource dataSource,
        IConfiguration configuration,
        Fabric.Data.Data.FabricDbContext fabricDb)
    {
        _logger = logger;
        _routeStore = routeStore;
        _queryService = queryService;
        _dataSource = dataSource;
        _omegaFinalSqlCs = configuration.GetConnectionString("OmegaFinalSql");
        _configuration = configuration;
        _fabricDb = fabricDb;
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
            // Operation name is the external mcp-fabric-proxy contract; the data
            // source is provider-neutral and KoreDb.Sql translates pg dialect
            // when the active provider is SqlServer.
            cmd.CommandText = KoreDb.Sql(sql, null, "korenet_persistence");
            cmd.CommandTimeout = 60;
            var pi = 1;
            foreach (var p in parameters)
                cmd.AddParam($"@p{pi++}", p ?? DBNull.Value);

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
            cmd.CommandText = KoreDb.Sql(sql, null, null);
            cmd.CommandTimeout = 60;
            if (request.Payload.TryGetValue("parameters", out var paramsEl) && paramsEl.ValueKind == System.Text.Json.JsonValueKind.Array)
            {
                var i = 0;
                foreach (var p in paramsEl.EnumerateArray())
                    cmd.AddParam($"@p{i++}", JsonParameterToValue(p) ?? DBNull.Value);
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
            "vault_pair_index" => (
                "SELECT vaultPairId, currency, status, packSha, sourceRowSha256, loadedAt FROM omegafinal.vault_pair WHERE korenetVaultRef=@p0",
                new[] { "korenetVaultRef" }),
            "vault_shadow" => (null, null), // handled below — dual-store read
            _ => (null, null)
        };

        if (request.Query == "vault_shadow")
            return await VaultPairShadow(request, correlationId);

        if (sql is null)
            return BadRequest(new { success = false, error = "unknown_query", correlationId, allowed = new[] { "migration_status", "vault_pair", "journal", "party", "vault_shadow", "vault_pair_index" } });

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
            cmd.CommandText = KoreDb.Sql(sql, null, null);
            cmd.CommandTimeout = 60;
            for (var i = 0; i < pvals.Length; i++)
                cmd.AddParam($"@p{i}", pvals[i] ?? DBNull.Value);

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

    /// <summary>
    /// Re-emits a live vault row through the governed dual-write path: touches
    /// the source row in Postgres (audit-stamped, no balance/currency change),
    /// which fires the OmegaFinal mirror interceptor so omegafinal.vault_pair
    /// converges on the source — including a resolved bankLegRef from the
    /// vault's active BankAccountPairing. The mirror write is produced by the
    /// interceptor exactly as for any real vault mutation; nothing is written
    /// to the mirror directly. Used to repair rows whose mirror fell behind
    /// (e.g. pre-dual-write pack rows with bankLegRef=NULL).
    /// </summary>
    [HttpPost("vault/{vaultId}/reconcile-mirror")]
    public async Task<IActionResult> ReconcileVaultMirror(string vaultId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(vaultId))
            return BadRequest(new { success = false, error = "missing_vault_id" });

        await Fabric.Data.Gates.AutonomyLatch.RequireAutonomyAsync(
            _fabricDb, "internal_fabric_reconcile_vault_mirror", ct);

        var correlationId = Guid.NewGuid().ToString("N")[..12].ToUpperInvariant();
        var vault = await _fabricDb.Vaults
            .SingleOrDefaultAsync(v => v.Id == vaultId, ct);
        if (vault is null)
            return NotFound(new { success = false, error = "vault_not_found", vaultId, correlationId });

        vault.LastModified = DateTime.UtcNow;
        vault.AuditTrail =
            $"{vault.AuditTrail} | {DateTime.UtcNow:O} MIRROR-RECONCILE correlationId={correlationId}";
        await _fabricDb.SaveChangesAsync(ct);

        _logger.LogInformation(
            "[InternalFabric] vault reconcile-mirror vault={VaultId} correlation={CorrelationId}",
            vaultId, correlationId);

        return Ok(new
        {
            success = true,
            failGated = true,
            vaultId,
            correlationId,
            balance = vault.Balance,
            currency = vault.Currency,
            mirrored = "via OmegaFinalVaultMirrorInterceptor (dual-write path)",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    /// <summary>
    /// Shadow-read for vault_pair: fetches the migrated row from omegafinal.*
    /// AND re-reads the live Postgres source row, comparing mapped fields.
    /// Drift signal for the Postgres→OmegaFinal cutover. Read-only.
    /// </summary>
    private async Task<IActionResult> VaultPairShadow(OmegaFinalReadRequest request, string correlationId)
    {
        if (string.IsNullOrWhiteSpace(_omegaFinalSqlCs))
            return StatusCode(503, new { success = false, error = "omegafinal_sql_not_configured", correlationId });
        if (request.Parameters is null || !request.Parameters.TryGetValue("vaultPairId", out var idEl) || string.IsNullOrWhiteSpace(idEl.GetString()))
            return BadRequest(new { success = false, error = "missing_vaultPairId", correlationId });
        var vaultPairId = idEl.GetString()!;

        // 1. migrated row (OmegaFinal / SQL Server)
        Dictionary<string, object?>? migrated = null;
        await using (var sconn = new Microsoft.Data.SqlClient.SqlConnection(_omegaFinalSqlCs))
        {
            await sconn.OpenAsync();
            await using var sc = sconn.CreateCommand();
            sc.CommandText = KoreDb.Sql("SELECT vaultPairId, korenetVaultRef, bankLegRef, currency, openingBalance, status, sourceRowSha256 FROM omegafinal.vault_pair WHERE vaultPairId=@p0", null, null);
            sc.AddParam("@p0", vaultPairId);
            await using var sr = await sc.ExecuteReaderAsync();
            if (await sr.ReadAsync())
            {
                migrated = new Dictionary<string, object?>();
                for (var i = 0; i < sr.FieldCount; i++) migrated[sr.GetName(i)] = sr.IsDBNull(i) ? null : sr.GetValue(i);
            }
        }
        if (migrated is null)
            return NotFound(new { success = false, error = "vault_pair_not_found", vaultPairId, correlationId });

        var sourceTable = migrated["korenetVaultRef"]?.ToString() ?? "";
        // Whitelisted qualified source tables (matches rb_korenet_omegafinal_migration_001.py resolve_table)
        var srcMap = sourceTable switch
        {
            "\"public\".\"Vaults\"" => ("korenet_fabric", "public", "Vaults", new[] { "\"Id\"" }, false),
            "\"genesis_finalization\".\"vault_records\"" => ("korenet_fabric", "genesis_finalization", "vault_records", new[] { "id" }, false),
            "\"genesis_finalization\".\"vault_hydration_events\"" => ("korenet_fabric", "genesis_finalization", "vault_hydration_events", new[] { "id", "vault_id" }, false),
            "korenet_crm.public.\"crm_vaults\"" => ("korenet_crm", "public", "crm_vaults", new[] { "id", "vault_id" }, true),
            _ => ((string?)null, (string?)null, (string?)null, (string[]?)null, false)
        };
        if (srcMap.Item4 is null)
            return Ok(new { success = true, query = "vault_shadow", vaultPairId, migrated, verdict = "UNKNOWN_SOURCE_TABLE", sourceTable, correlationId, timestamp = DateTime.UtcNow.ToString("O") });
        var (_, srcSchema, srcTable, keyCols, isCrm) = srcMap;

        // 2. live source row (configured provider — Postgres estate or the
        //    consolidated Azure SQL store after cutover)
        var crmCs = isCrm ? NormalizePgConnectionString(_configuration["KORENET_CRM_PG_CONNECTION_STRING"]) : null;
        var isSql = KoreDb.IsSqlServer(KoreDb.Provider(_configuration));
        Dictionary<string, object?>? sourceRow = null;
        string? sourceError = null;
        try
        {
            await using var pconn = crmCs is not null
                ? KoreDb.Create(crmCs)
                : await _dataSource.OpenConnectionAsync();
            if (crmCs is not null) await pconn.OpenAsync();
            foreach (var kc in keyCols!)
            {
                var keyCol = kc.Trim('"');
                await using var pc = pconn.CreateCommand();
                pc.CommandText = isSql
                    ? $"SELECT * FROM [{srcSchema}].[{srcTable}] WHERE CONVERT(nvarchar(450), [{keyCol}]) = @p0"
                    : $"SELECT * FROM \"{srcSchema}\".\"{srcTable}\" WHERE CAST({kc} AS text) = @p0";
                pc.AddParam("p0", vaultPairId);
                try
                {
                    await using var pr = await pc.ExecuteReaderAsync();
                    if (await pr.ReadAsync())
                    {
                        sourceRow = new Dictionary<string, object?>();
                        for (var i = 0; i < pr.FieldCount; i++) sourceRow[pr.GetName(i)] = pr.IsDBNull(i) ? null : pr.GetValue(i);
                    }
                    break;
                }
                catch (Microsoft.Data.SqlClient.SqlException ex) when (ex.Number == 207) { /* column variant absent — try next key col */ }
                catch (Npgsql.PostgresException) { /* column variant absent — try next key col */ }
            }
        }
        catch (Exception ex) { sourceError = ex.Message; }

        // 3. field comparison (same mapping precedence as the transform; case-insensitive — sources mix PascalCase/snake_case)
        object? FirstKey(string[] keys) => sourceRow is null ? null
            : keys.Select(k => sourceRow.FirstOrDefault(kv => string.Equals(kv.Key, k, StringComparison.OrdinalIgnoreCase)).Value)
                  .FirstOrDefault(v => v is not null);
        var comparisons = new List<object>();
        var allMatch = true;
        if (sourceRow is not null)
        {
            foreach (var (field, keys) in new (string, string[])[] {
                ("bankLegRef", new[] { "bank_ref", "bankRef", "account_ref" }),
                ("currency", new[] { "currency", "ccy" }),
                ("openingBalance", new[] { "balance", "amount" }) })
            {
                var src = FirstKey(keys);
                var mig = migrated[field];
                // numeric-normalized compare: "1000000000.0" == 1000000000.0
                var match = (decimal.TryParse(mig?.ToString(), out var md) && decimal.TryParse(src?.ToString(), out var sd) && md == sd)
                    || string.Equals(mig?.ToString(), src?.ToString(), StringComparison.Ordinal);
                allMatch &= match;
                comparisons.Add(new { field, migrated = mig, sourceNow = src, match });
            }
        }
        var bankLegNow = sourceRow?.Any(kv =>
            System.Text.RegularExpressions.Regex.IsMatch(kv.Key, "(bank|confirm|statement|mt940|ebics|nostro|bic|swift|institution)", System.Text.RegularExpressions.RegexOptions.IgnoreCase)
            && kv.Value is not null && kv.Value.ToString() != "" && kv.Value.ToString() != "0") == true;
        var expectedStatus = sourceRow is null ? null : (bankLegNow ? "ACTIVE" : "ORPHAN");
        var verdict = sourceRow is null
            ? (sourceError is not null ? "SOURCE_READ_ERROR" : "SOURCE_DELETED")
            : allMatch && expectedStatus == migrated["status"]?.ToString()
                ? "MATCH" : "DRIFT";

        _logger.LogInformation("[InternalFabric] vault_shadow id={Id} verdict={Verdict} correlation={CorrelationId}", vaultPairId, verdict, correlationId);
        return Ok(new { success = true, query = "vault_shadow", vaultPairId, migrated, sourceTable, sourceRowPresent = sourceRow is not null, sourceError, comparisons, expectedStatusNow = expectedStatus, verdict, correlationId, timestamp = DateTime.UtcNow.ToString("O") });
    }

    /// <summary>Accepts postgres(ql):// URIs (env style) and returns key=value form for Npgsql.
    /// Malformed values pass through unchanged so the caller's guarded Npgsql path reports the error.</summary>
    private static string? NormalizePgConnectionString(string? cs)
    {
        if (string.IsNullOrWhiteSpace(cs)) return cs;
        if (!cs.StartsWith("postgres", StringComparison.OrdinalIgnoreCase)) return cs;
        Uri uri;
        try { uri = new Uri(cs); }
        catch (UriFormatException) { return cs; }
        var userPass = uri.UserInfo.Split(':', 2);
        var db = uri.AbsolutePath.TrimStart('/');
        if (string.IsNullOrEmpty(db)) return cs;
        return $"Host={uri.Host};Port={(uri.Port > 0 ? uri.Port : 5432)};Database={db};Username={Uri.UnescapeDataString(userPass[0])};Password={(userPass.Length > 1 ? Uri.UnescapeDataString(userPass[1]) : "")};Ssl Mode=Require;Trust Server Certificate=true";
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
