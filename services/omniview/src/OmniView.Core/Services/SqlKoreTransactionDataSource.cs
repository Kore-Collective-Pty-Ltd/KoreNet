using System;
using System.Data.Common;
using System.Linq;
using System.Runtime.CompilerServices;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;
using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Production Azure SQL implementation of IKoreTransactionDataSource.
/// Reads the consolidated Kore transaction twin (persistence.transactions).
/// </summary>
public sealed class SqlKoreTransactionDataSource : IKoreTransactionDataSource
{
    private readonly ILogger<SqlKoreTransactionDataSource>? _logger;
    private readonly string _connectionString;
    private readonly bool _isConfigured;

    // The original query shape targeted a dormant settlement_transactions table
    // that exists in no database. On SqlServer the consolidated Kore transaction
    // twin persistence.transactions is authoritative instead. It has no GUID
    // key (kore_id is a digest string) and created_at is text, so the twin arm
    // derives a stable GUID via MD5(kore_id) — deterministic, so GetById/
    // GetByIds round-trip within this datasource — and parses the timestamp
    // prefix. Unmapped twin columns select typed NULLs; MapTransaction
    // defaults apply.
    private const string TwinIdExpr =
        "CAST(HASHBYTES('MD5', kore_id) AS uniqueidentifier)";

    private const string TwinSelect =
        "SELECT " + TwinIdExpr + " AS id, kore_id, " +
        "CAST(NULL AS nvarchar(1)) AS vault_id, " +
        "sender_account AS bank_account_number, sender_bank AS bank_name, sender_bic AS bank_swift, " +
        "beneficiary_name, beneficiary_account, beneficiary_bank, beneficiary_bic AS beneficiary_bank_swift, " +
        "ISNULL(CAST(amount AS decimal(38,10)), 0) AS amount, currency, " +
        "CAST(NULL AS nvarchar(1)) AS direction, " +
        "COALESCE(status, kore_status, core_status) AS status, uetr, " +
        "payment_reference AS payment_id, transaction_reference AS settlement_reference, " +
        "TRY_CAST(SUBSTRING(created_at,1,23) AS datetime2) AS created_at_utc, " +
        "CAST(NULL AS datetime2) AS value_date, CAST(NULL AS datetime2) AS settled_at_utc, " +
        "CAST(NULL AS nvarchar(1)) AS source_system, payment_type AS transaction_type, " +
        "remittance_info AS description, data AS metadata_json, " +
        "CAST(NULL AS nvarchar(1)) AS gl_account, CAST(NULL AS bit) AS gl_posted, " +
        "CAST(NULL AS nvarchar(1)) AS last_error, 0 AS retry_count " +
        "FROM persistence.transactions ";

    public SqlKoreTransactionDataSource(ILogger<SqlKoreTransactionDataSource>? logger = null)
    {
        _logger = logger;

        try
        {
            // KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb.
            _connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb") ?? "";

            _isConfigured = true;
            _logger?.LogInformation("SqlKoreTransactionDataSource initialized");
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize Azure SQL connection - data source will be unavailable");
            _isConfigured = false;
            _connectionString = "";
        }
    }

    public async Task<KoreTransaction?> GetByIdAsync(Guid transactionId, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("Azure SQL is not configured - returning null for transaction {TransactionId}", transactionId);
            return null;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(
                TwinSelect + "WHERE " + TwinIdExpr + " = @id");

            cmd.AddParam("id", transactionId);

            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (await reader.ReadAsync(ct))
            {
                return MapTransaction(reader);
            }

            return null;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get transaction {TransactionId} from Azure SQL", transactionId);
            return null;
        }
    }

    public async Task<IReadOnlyList<KoreTransaction>> GetByIdsAsync(IEnumerable<Guid> transactionIds, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("Azure SQL is not configured - returning empty list");
            return Array.Empty<KoreTransaction>(); // Production: empty array return
        }

        var ids = transactionIds.ToArray();
        if (ids.Length == 0)
            return Array.Empty<KoreTransaction>(); // Production: empty array return

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            var whereClause =
                $"{TwinIdExpr} IN ({string.Join(", ", ids.Select((_, i) => $"@id{i}"))})";
            await using var cmd = conn.Command(TwinSelect + $"WHERE {whereClause}");

            for (var i = 0; i < ids.Length; i++) cmd.AddParam($"id{i}", ids[i]);

            var results = new List<KoreTransaction>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                results.Add(MapTransaction(reader));
            }

            return results.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get transactions by IDs from Azure SQL");
            return Array.Empty<KoreTransaction>(); // Production: empty array return
        }
    }

    public async Task<IReadOnlyList<KoreTransaction>> GetPageAsync(int skip, int take, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("Azure SQL is not configured - returning empty list");
            return Array.Empty<KoreTransaction>(); // Production: empty array return
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(TwinSelect +
                "ORDER BY TRY_CAST(SUBSTRING(created_at,1,23) AS datetime2) DESC
" +
                "OFFSET @skip ROWS FETCH NEXT @take ROWS ONLY");

            cmd.AddParam("skip", skip);
            cmd.AddParam("take", take);

            var results = new List<KoreTransaction>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                results.Add(MapTransaction(reader));
            }

            _logger?.LogDebug("Retrieved {Count} transactions from Azure SQL (skip={Skip}, take={Take})", 
                results.Count, skip, take);

            return results.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get transaction page from Azure SQL");
            return Array.Empty<KoreTransaction>(); // Production: empty array return
        }
    }

    public async Task<int> GetCountAsync(CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("Azure SQL is not configured - returning 0");
            return 0;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command("SELECT COUNT(*) FROM persistence.transactions");
            var result = await cmd.ExecuteScalarAsync(ct);
            var count = Convert.ToInt32(result);

            _logger?.LogDebug("Total transaction count: {Count}", count);
            return count;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get transaction count from Azure SQL");
            return 0;
        }
    }

    public async IAsyncEnumerable<IReadOnlyList<KoreTransaction>> StreamAllAsync(
        int batchSize,
        [EnumeratorCancellation] CancellationToken ct = default)
    {
        var skip = 0;
        var hasMore = true;

        while (hasMore && !ct.IsCancellationRequested)
        {
            var batch = await GetPageAsync(skip, batchSize, ct);

            if (batch.Count == 0)
            {
                hasMore = false;
            }
            else
            {
                yield return batch;
                skip += batch.Count;

                if (batch.Count < batchSize)
                {
                    hasMore = false;
                }
            }
        }
    }

    private static KoreTransaction MapTransaction(DbDataReader reader)
    {
        return new KoreTransaction
        {
            Id = reader.GetGuid(reader.GetOrdinal("id")),
            KoreId = reader.IsDBNull(reader.GetOrdinal("kore_id")) ? null : reader.GetString(reader.GetOrdinal("kore_id")),
            VaultId = reader.IsDBNull(reader.GetOrdinal("vault_id")) ? null : reader.GetString(reader.GetOrdinal("vault_id")),
            BankAccountNumber = reader.IsDBNull(reader.GetOrdinal("bank_account_number")) ? null : reader.GetString(reader.GetOrdinal("bank_account_number")),
            BankName = reader.IsDBNull(reader.GetOrdinal("bank_name")) ? null : reader.GetString(reader.GetOrdinal("bank_name")),
            BankSwift = reader.IsDBNull(reader.GetOrdinal("bank_swift")) ? null : reader.GetString(reader.GetOrdinal("bank_swift")),
            BeneficiaryName = reader.IsDBNull(reader.GetOrdinal("beneficiary_name")) ? null : reader.GetString(reader.GetOrdinal("beneficiary_name")),
            BeneficiaryAccount = reader.IsDBNull(reader.GetOrdinal("beneficiary_account")) ? null : reader.GetString(reader.GetOrdinal("beneficiary_account")),
            BeneficiaryBank = reader.IsDBNull(reader.GetOrdinal("beneficiary_bank")) ? null : reader.GetString(reader.GetOrdinal("beneficiary_bank")),
            BeneficiaryBankSwift = reader.IsDBNull(reader.GetOrdinal("beneficiary_bank_swift")) ? null : reader.GetString(reader.GetOrdinal("beneficiary_bank_swift")),
            Amount = reader.GetDecimal(reader.GetOrdinal("amount")),
            Currency = reader.IsDBNull(reader.GetOrdinal("currency")) ? "USD" : reader.GetString(reader.GetOrdinal("currency")),
            Direction = reader.IsDBNull(reader.GetOrdinal("direction")) ? "Out" : reader.GetString(reader.GetOrdinal("direction")),
            Status = reader.IsDBNull(reader.GetOrdinal("status")) ? "Pending" : reader.GetString(reader.GetOrdinal("status")),
            Uetr = reader.IsDBNull(reader.GetOrdinal("uetr")) ? null : reader.GetString(reader.GetOrdinal("uetr")),
            PaymentId = reader.IsDBNull(reader.GetOrdinal("payment_id")) ? null : reader.GetString(reader.GetOrdinal("payment_id")),
            SettlementReference = reader.IsDBNull(reader.GetOrdinal("settlement_reference")) ? null : reader.GetString(reader.GetOrdinal("settlement_reference")),
            CreatedAtUtc = reader.GetDateTime(reader.GetOrdinal("created_at_utc")),
            ValueDate = reader.IsDBNull(reader.GetOrdinal("value_date")) ? null : reader.GetDateTime(reader.GetOrdinal("value_date")),
            SettledAtUtc = reader.IsDBNull(reader.GetOrdinal("settled_at_utc")) ? null : reader.GetDateTime(reader.GetOrdinal("settled_at_utc")),
            SourceSystem = reader.IsDBNull(reader.GetOrdinal("source_system")) ? "KoreNet" : reader.GetString(reader.GetOrdinal("source_system")),
            TransactionType = reader.IsDBNull(reader.GetOrdinal("transaction_type")) ? "Settlement" : reader.GetString(reader.GetOrdinal("transaction_type")),
            Description = reader.IsDBNull(reader.GetOrdinal("description")) ? null : reader.GetString(reader.GetOrdinal("description")),
            MetadataJson = reader.IsDBNull(reader.GetOrdinal("metadata_json")) ? null : reader.GetString(reader.GetOrdinal("metadata_json")),
            GlAccount = reader.IsDBNull(reader.GetOrdinal("gl_account")) ? null : reader.GetString(reader.GetOrdinal("gl_account")),
            GlPosted = !reader.IsDBNull(reader.GetOrdinal("gl_posted")) && reader.GetBoolean(reader.GetOrdinal("gl_posted")),
            LastError = reader.IsDBNull(reader.GetOrdinal("last_error")) ? null : reader.GetString(reader.GetOrdinal("last_error")),
            RetryCount = reader.IsDBNull(reader.GetOrdinal("retry_count")) ? 0 : reader.GetInt32(reader.GetOrdinal("retry_count"))
        };
    }
}
