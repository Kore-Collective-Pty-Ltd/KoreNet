using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using Microsoft.Data.SqlClient;
using Dapper;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Data.Common;
using KoreNet.Common.Persistence;
namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Generic entity REST API for fabric-data queries.
    /// Provides GET/POST/PUT operations on fabric-data SQL Server tables.
    /// Used by NostroReconSettlementOrchestrator and other services.
    /// </summary>
    [ApiController]
    [Route("api/v1/entities")]
    [Authorize]
    public class EntitiesController : ControllerBase
    {
        private readonly ILogger<EntitiesController> _logger;
        private readonly string _connectionString;
        private static readonly Regex SafeColumnNameRegex = new(@"^[a-zA-Z_][a-zA-Z0-9_]*$", RegexOptions.Compiled);
        // Whitelist of allowed entity types mapped to table names
        private static readonly Dictionary<string, string> EntityTableMap = new(StringComparer.OrdinalIgnoreCase)
        {
            ["nostro_account"] = "nostro_accounts",
            ["nostro_transaction"] = "nostro_transactions",
            ["nostro_ledger"] = "nostro_ledger",
            ["nostro_ledger_entry"] = "nostro_ledger",
            ["nostro_payment_authorization"] = "nostro_payment_authorizations",
            ["nostro_audit_log"] = "nostro_audit_logs",
            ["settlement_batch"] = "settlement_transactions",
            ["settlement_entry"] = "settlement_transactions",
            ["settlement_position"] = "settlement_positions",
            ["settlement_transaction"] = "settlement_transactions",
            ["payment"] = "settlement_transactions",
            ["transaction"] = "[Transactions]",
            ["vault"] = "[Vaults]",
            ["card_transaction"] = "card_transactions",
            ["mirror_nostro_sync"] = "mirror_nostro_sync",
        };
        // Consolidated KoreNetProd schema-qualified names for the SqlServer provider.
        private static readonly Dictionary<string, string> EntityTableMapSqlServer = new(StringComparer.OrdinalIgnoreCase)
        {
            ["nostro_account"] = "fabric.nostro_accounts",
            ["nostro_transaction"] = "fabric.nostro_transactions",
            ["nostro_ledger"] = "fabric.nostro_ledger",
            ["nostro_ledger_entry"] = "fabric.nostro_ledger",
            ["nostro_payment_authorization"] = "fabric.nostro_payment_authorizations",
            ["nostro_audit_log"] = "fabric.nostro_audit_logs",
            ["settlement_batch"] = "fabric.settlement_transactions",
            ["settlement_entry"] = "fabric.settlement_transactions",
            ["settlement_position"] = "fabric.settlement_positions",
            ["settlement_transaction"] = "fabric.settlement_transactions",
            ["payment"] = "fabric.settlement_transactions",
            ["transaction"] = "fabric.korenet_fabric_Transactions",
            ["vault"] = "fabric.Vaults",
            ["card_transaction"] = "fabric.card_transactions",
            ["mirror_nostro_sync"] = "fabric.mirror_nostro_sync",
        };
        private static bool SqlServer => KoreDb.IsSqlServer(KoreDb.Provider());
        private static bool TryGetTable(string entityType, out string tableName)
        {
            var map = SqlServer ? EntityTableMapSqlServer : EntityTableMap;
            return map.TryGetValue(entityType, out tableName!);
        }
        // Primary key column for each table
        private static readonly Dictionary<string, string> EntityPkMap = new(StringComparer.OrdinalIgnoreCase)
        {
            ["nostro_account"] = "nostro_account_id",
            ["nostro_transaction"] = "transaction_id",
            ["nostro_ledger"] = "id",
            ["nostro_ledger_entry"] = "id",
            ["nostro_payment_authorization"] = "authorization_id",
            ["nostro_audit_log"] = "id",
            ["settlement_batch"] = "id",
            ["settlement_entry"] = "id",
            ["settlement_position"] = "[Id]",
            ["settlement_transaction"] = "id",
            ["payment"] = "payment_id",
            ["transaction"] = "[Id]",
            ["vault"] = "[Id]",
            ["card_transaction"] = "id",
            ["mirror_nostro_sync"] = "id",
        };
        public EntitiesController(ILogger<EntitiesController> logger, IConfiguration configuration)
        {
            _logger = logger;
            _connectionString = configuration.GetConnectionString("FabricSqlDb")
                ?? configuration.GetConnectionString("FabricDb")
                ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING")
                ?? throw new InvalidOperationException("No database connection string configured. Set ConnectionStrings:FabricDb or FABRIC_DB_CONNECTION_STRING.");
        }
        /// <summary>
        /// Query entities by type with optional filtering.
        /// </summary>
        [HttpGet("{entityType}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetEntities(
            string entityType,
            [FromQuery] int limit = 100,
            [FromQuery] string? status = null,
            [FromQuery] string? currency = null,
            [FromQuery] string? bank_id = null,
            [FromQuery] string? batch_id = null,
            [FromQuery] string? from = null,
            [FromQuery] string? nostro_account_id = null)
        {
            if (!TryGetTable(entityType, out var tableName))
            {
                return NotFound(new { error = $"Unknown entity type: {entityType}" });
            }
            // Determine safe ordering column for this entity type
            var orderBy = entityType switch
            {
                "settlement_position" or "transaction" or "vault" => "1",
                _ => "created_at"
            };
            // Columns available for filtering per entity type
            var hasStatus = entityType is not ("settlement_position" or "transaction" or "vault");
            var hasCurrency = entityType is "nostro_account" or "nostro_transaction" or "nostro_ledger"
                or "nostro_ledger_entry"
                or "settlement_batch" or "settlement_entry" or "settlement_transaction" or "payment" or "card_transaction";
            var hasBankName = entityType is "nostro_account" or "settlement_batch" or "settlement_entry"
                or "settlement_transaction" or "payment";
            var hasSettlementRef = entityType is "settlement_batch" or "settlement_entry"
                or "settlement_transaction" or "payment";
            var hasCreatedAt = entityType is not ("settlement_position" or "transaction" or "vault");
            var hasNostroAccountId = entityType is "nostro_transaction" or "nostro_ledger" or "nostro_ledger_entry";
            try
            {
                await using var conn = KoreDb.CreateResolved(_connectionString);
                await conn.OpenAsync();
                var conditions = new List<string>();
                var parameters = new DynamicParameters();
                if (!string.IsNullOrEmpty(status) && hasStatus)
                {
                    conditions.Add("status = @status");
                    parameters.Add("status", status);
                }
                if (!string.IsNullOrEmpty(currency) && hasCurrency)
                {
                    conditions.Add("currency = @currency");
                    parameters.Add("currency", currency);
                }
                if (!string.IsNullOrEmpty(bank_id) && hasBankName)
                {
                    conditions.Add("bank_name = @bank_id");
                    parameters.Add("bank_id", bank_id);
                }
                if (!string.IsNullOrEmpty(batch_id) && hasSettlementRef)
                {
                    conditions.Add("settlement_reference = @batch_id");
                    parameters.Add("batch_id", batch_id);
                }
                if (!string.IsNullOrEmpty(from) && DateTime.TryParse(from, out var fromDate) && hasCreatedAt)
                {
                    conditions.Add("created_at >= @from_date");
                    parameters.Add("from_date", fromDate);
                }
                if (!string.IsNullOrEmpty(nostro_account_id) && hasNostroAccountId)
                {
                    conditions.Add("nostro_account_id = @nostro_account_id");
                    parameters.Add("nostro_account_id", nostro_account_id);
                }
                parameters.Add("limit", limit);
                var whereClause = conditions.Count > 0
                    ? "WHERE " + string.Join(" AND ", conditions)
                    : "";
                var sql = KoreDb.Sql($"SELECT * FROM {tableName} {whereClause} ORDER BY {orderBy} DESC LIMIT @limit");
                var results = (await conn.QueryAsync(sql, parameters)).ToList();
                var mapped = results.Select(r => MapEntityRow(entityType, (IDictionary<string, object>)r)).ToList();
                _logger.LogInformation("Entities query: {Type} returned {Count} results", entityType, mapped.Count);
                return Ok(mapped);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to query entities of type {EntityType}", entityType);
                return StatusCode(500, new { error = "An internal error occurred while querying entities." });
            }
        }
        /// <summary>
        /// Get a single entity by type and ID.
        /// </summary>
        [HttpGet("{entityType}/{entityId}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetEntity(string entityType, string entityId)
        {
            if (!TryGetTable(entityType, out var tableName))
                return NotFound(new { error = $"Unknown entity type: {entityType}" });
            if (!EntityPkMap.TryGetValue(entityType, out var pkColumn))
                return NotFound(new { error = $"No primary key mapping for: {entityType}" });
            try
            {
                await using var conn = KoreDb.CreateResolved(_connectionString);
                await conn.OpenAsync();
                var sql = KoreDb.Sql($"SELECT * FROM {tableName} WHERE {pkColumn} = @id LIMIT 1");
                var coercedId = CoerceParameterValue(pkColumn.Trim('"'), entityId);
                var result = await conn.QueryFirstOrDefaultAsync(sql, new { id = coercedId });
                if (result == null)
                    return NotFound(new { error = $"{entityType} {entityId} not found" });
                var mapped = MapEntityRow(entityType, (IDictionary<string, object>)result);
                return Ok(mapped);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get entity {EntityType}/{EntityId}", entityType, entityId);
                return StatusCode(500, new { error = "An internal error occurred while fetching the entity." });
            }
        }
        /// <summary>
        /// Create a new entity (generic upsert).
        /// </summary>
        [HttpPost]
        public async Task<IActionResult> CreateEntity([FromBody] Dictionary<string, object> payload)
        {
            var entityType = payload.GetValueOrDefault("entity_type")?.ToString();
            if (string.IsNullOrEmpty(entityType) || !TryGetTable(entityType, out var tableName))
            {
                return BadRequest(new { error = "Missing or invalid entity_type" });
            }
            try
            {
                // Remove meta fields
                var data = payload
                    .Where(kv => kv.Key != "entity_type" && kv.Key != "_batch_id" && kv.Key != "_batch_status")
                    .ToDictionary(kv => kv.Key, kv => kv.Value);
                // Validate column names to prevent SQL injection
                var invalidKeys = data.Keys.Where(k => !SafeColumnNameRegex.IsMatch(k)).ToList();
                if (invalidKeys.Count > 0)
                    return BadRequest(new { error = $"Invalid column names: {string.Join(", ", invalidKeys)}" });
                await using var conn = KoreDb.CreateResolved(_connectionString);
                await conn.OpenAsync();
                var columns = string.Join(", ", data.Keys.Select(k => $"[{k}]"));
                var paramNames = string.Join(", ", data.Keys.Select(k => $"@{k}"));
                var sql = $"BEGIN TRY INSERT INTO {tableName} ({columns}) VALUES ({paramNames}) END TRY " +
                          "BEGIN CATCH IF ERROR_NUMBER() NOT IN (2627, 2601) THROW; END CATCH";
                var parameters = new DynamicParameters();
                foreach (var kv in data)
                    parameters.Add(kv.Key, CoerceParameterValue(kv.Key, kv.Value));
                try
                {
                    await conn.ExecuteAsync(sql, parameters);
                }
                catch (SqlException sqlEx) when (sqlEx.Number is 2601 or 2627)
                {
                    // Unique-key violation = row already exists (ON CONFLICT DO NOTHING).
                    _logger.LogInformation("Create entity {EntityType} skipped — duplicate key", entityType);
                }
                _logger.LogInformation("Created entity {EntityType}", entityType);
                return Ok(new { success = true, entity_type = entityType });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create entity");
                return StatusCode(500, new { error = "An internal error occurred while creating the entity." });
            }
        }
        /// <summary>
        /// Update an existing entity.
        /// </summary>
        [HttpPut("{entityType}/{entityId}")]
        public async Task<IActionResult> UpdateEntity(
            string entityType, string entityId, [FromBody] Dictionary<string, object> payload)
        {
            if (!TryGetTable(entityType, out var tableName))
                return NotFound(new { error = $"Unknown entity type: {entityType}" });
            if (!EntityPkMap.TryGetValue(entityType, out var pkColumn))
                return NotFound(new { error = $"No primary key mapping for: {entityType}" });
            try
            {
                var data = payload
                    .Where(kv => kv.Key != "entity_type" && kv.Key != "entity_id")
                    .ToDictionary(kv => kv.Key, kv => kv.Value);
                // Validate column names to prevent SQL injection
                var invalidKeys = data.Keys.Where(k => !SafeColumnNameRegex.IsMatch(k)).ToList();
                if (invalidKeys.Count > 0)
                    return BadRequest(new { error = $"Invalid column names: {string.Join(", ", invalidKeys)}" });
                await using var conn = KoreDb.CreateResolved(_connectionString);
                await conn.OpenAsync();
                var setClauses = string.Join(", ", data.Keys.Select(k => $"[{k}] = @{k}"));
                var sql = $"UPDATE {tableName} SET {setClauses} WHERE {pkColumn} = @_pk_id";
                var parameters = new DynamicParameters();
                foreach (var kv in data)
                    parameters.Add(kv.Key, CoerceParameterValue(kv.Key, kv.Value));
                parameters.Add("_pk_id", CoerceParameterValue(pkColumn.Trim('[', ']', '"'), entityId));
                var rows = await conn.ExecuteAsync(sql, parameters);
                return Ok(new { success = rows > 0, updated = rows });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update entity {EntityType}/{EntityId}", entityType, entityId);
                return StatusCode(500, new { error = "An internal error occurred while updating the entity." });
            }
        }
        /// <summary>
        /// Coerce a parameter value to the appropriate CLR type so the ADO.NET
        /// provider maps it to the correct column type (e.g. Guid for uuid/uniqueidentifier columns, decimal for
        /// numeric columns, DateTime for timestamp columns).  Falls back to the
        /// string representation for anything unrecognised.
        /// </summary>
        private static object? CoerceParameterValue(string columnName, object? value)
        {
            if (value == null) return null;
            var str = value.ToString();
            if (str == null) return null;
            // uniqueidentifier columns — only the primary key "id" column is that type.
            // Other *_id columns (payment_id, customer_id, vault_id, etc.) are varchar
            // and must NOT be coerced to Guid, or the provider will send a uuid to a varchar column.
            if (columnName.Equals("id", StringComparison.OrdinalIgnoreCase))
            {
                if (Guid.TryParse(str, out var guid))
                    return guid;
            }
            // Numeric / money columns
            if (columnName is "amount" or "balance" or "current_balance" or "expected_balance"
                or "net_position" or "fee" or "rate")
            {
                if (decimal.TryParse(str, System.Globalization.NumberStyles.Any,
                        System.Globalization.CultureInfo.InvariantCulture, out var dec))
                    return dec;
            }
            // Boolean columns
            if (columnName.StartsWith("is_", StringComparison.OrdinalIgnoreCase)
                || columnName.StartsWith("gl_", StringComparison.OrdinalIgnoreCase)
                || columnName is "matched" or "reconciled" or "frozen")
            {
                if (bool.TryParse(str, out var b))
                    return b;
            }
            // Integer columns
            if (columnName is "retry_count" or "row_version" or "sequence")
            {
                if (int.TryParse(str, out var i))
                    return i;
            }
            // Timestamp columns
            if (columnName.EndsWith("_at", StringComparison.OrdinalIgnoreCase)
                || columnName is "created" or "updated" or "timestamp")
            {
                if (DateTime.TryParse(str, System.Globalization.CultureInfo.InvariantCulture,
                        System.Globalization.DateTimeStyles.RoundtripKind, out var dt))
                    return dt;
            }
            return str;
        }
        /// <summary>
        /// Map raw DB row to the field names the orchestrator expects.
        /// </summary>
        private static Dictionary<string, object?> MapEntityRow(string entityType, IDictionary<string, object> row)
        {
            var mapped = new Dictionary<string, object?>();
            foreach (var kv in row)
            {
                mapped[kv.Key] = kv.Value == DBNull.Value ? null : kv.Value;
            }
            // Add aliases the orchestrator expects
            if (entityType == "nostro_account")
            {
                mapped["nostro_id"] = mapped.GetValueOrDefault("nostro_account_id");
                mapped["bank_id"] = mapped.GetValueOrDefault("bank_name");
                mapped["balance"] = mapped.GetValueOrDefault("current_balance");
                mapped["correspondent_bank_id"] = mapped.GetValueOrDefault("intermediary_bank");
                // Expose recon summary fields used by FetchNostroReconStatusAsync
                mapped["recon_status"] = mapped.GetValueOrDefault("recon_status") ?? "Unknown";
                mapped["matched"] = mapped.GetValueOrDefault("matched_count") ?? mapped.GetValueOrDefault("matched") ?? 0;
                mapped["unmatched"] = mapped.GetValueOrDefault("unmatched_count") ?? mapped.GetValueOrDefault("unmatched") ?? 0;
                mapped["exceptions"] = mapped.GetValueOrDefault("exception_count") ?? mapped.GetValueOrDefault("exceptions") ?? 0;
            }
            else if (entityType == "payment" || entityType == "settlement_entry" || entityType == "settlement_batch")
            {
                mapped["transaction_id"] = mapped.GetValueOrDefault("payment_id");
                mapped["batch_id"] = mapped.GetValueOrDefault("settlement_reference");
                mapped["entity_id"] = mapped.GetValueOrDefault("id");
                mapped["current_state"] = mapped.GetValueOrDefault("status");
            }
            else if (entityType == "nostro_transaction")
            {
                // Normalise reconciliation status field name
                mapped["reconciliation_status"] = mapped.GetValueOrDefault("reconciliation_status")
                    ?? mapped.GetValueOrDefault("recon_status")
                    ?? mapped.GetValueOrDefault("status")
                    ?? "Unmatched";
            }
            else if (entityType == "nostro_ledger" || entityType == "nostro_ledger_entry")
            {
                // Ledger entries: expose status used by fallback reconciliation loop
                mapped["status"] = mapped.GetValueOrDefault("status")
                    ?? mapped.GetValueOrDefault("entry_status")
                    ?? "Unposted";
            }
            return mapped;
        }
    }
}
