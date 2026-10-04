using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Npgsql;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace OmniView.Ingestion.Adapters.Audit
{
    public class AuditLogAdapter : IAuditLogSourceAdapter
    {
        private readonly ILogger<AuditLogAdapter> _logger;
        private readonly AuditDbConfig _config;

        public string SourceName => "AuditLog";
        public string SourceType => "AuditLog";
        public bool IsEnabled => _config.Enabled;

        public AuditLogAdapter(
            ILogger<AuditLogAdapter> logger,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _config = config.Value.KoreNetSources.AuditDb;
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                _logger.LogWarning("Audit log adapter is disabled or connection string is empty");
                return false;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);
                var result = await connection.ExecuteScalarAsync<int>("SELECT 1", ct);
                return result == 1;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to Audit database");
                return false;
            }
        }

        public async Task<SourceIngestionResult> IngestTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            List<string>? accountFilter = null,
            CancellationToken ct = default)
        {
            var result = new SourceIngestionResult
            {
                SourceName = SourceName
            };

            if (!IsEnabled)
            {
                result.Success = false;
                result.ErrorMessage = "Audit log adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting audit logs. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                var auditLogs = await GetAuditLogsAsync(dateFrom, dateTo, null, ct);

                foreach (var log in auditLogs)
                {
                    if (log.EntityType == "Transaction" || log.EntityType == "LedgerEntry")
                    {
                        var transaction = MapToTransactionUnified(log);
                        if (transaction != null)
                        {
                            if (accountFilter == null || accountFilter.Count == 0 ||
                                accountFilter.Contains(transaction.KoreId ?? "") ||
                                accountFilter.Contains(transaction.SenderAccountId ?? "") ||
                                accountFilter.Contains(transaction.ReceiverAccountId ?? ""))
                            {
                                result.Transactions.Add(transaction);
                            }
                        }
                    }
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} transaction-related audit logs in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest audit logs");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task<List<AuditLogEntry>> GetAuditLogsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? entityType = null,
            CancellationToken ct = default)
        {
            var logs = new List<AuditLogEntry>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                return logs;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        log_id as LogId,
                        entity_type as EntityType,
                        entity_id as EntityId,
                        action as Action,
                        actor_id as ActorId,
                        actor_type as ActorType,
                        timestamp as Timestamp,
                        old_values as OldValuesJson,
                        new_values as NewValuesJson,
                        metadata as MetadataJson,
                        ip_address as IpAddress,
                        user_agent as UserAgent,
                        correlation_id as CorrelationId,
                        session_id as SessionId
                    FROM audit_logs
                    WHERE timestamp >= @DateFrom AND timestamp <= @DateTo";

                if (!string.IsNullOrEmpty(entityType))
                {
                    sql += " AND entity_type = @EntityType";
                }

                sql += " ORDER BY timestamp ASC";

                var rows = await connection.QueryAsync<AuditLogRow>(
                    sql, new { DateFrom = dateFrom, DateTo = dateTo, EntityType = entityType });

                                foreach (var row in rows)
                                {
                                    logs.Add(new AuditLogEntry
                                    {
                                        LogId = row.LogId,
                                        EntityType = row.EntityType ?? "Unknown",
                                        EntityId = row.EntityId ?? string.Empty,
                                        Action = row.Action ?? "Unknown",
                                        ActorId = row.ActorId,
                                        ActorType = row.ActorType,
                                        Timestamp = row.Timestamp,
                                        OldValues = row.OldValuesJson,
                                        NewValues = row.NewValuesJson,
                                        Metadata = row.MetadataJson,
                                        IpAddress = row.IpAddress,
                                        UserAgent = row.UserAgent,
                                        CorrelationId = row.CorrelationId,
                                        SessionId = row.SessionId
                                    });
                                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get audit logs from database");
            }

            return logs;
        }

                private TransactionUnified? MapToTransactionUnified(AuditLogEntry log)
                {
                    try
                    {
                        var valuesJson = log.Action == "DELETE" ? log.OldValues : log.NewValues;
                        var values = ParseJson(valuesJson);
                        if (values.Count == 0)
                        {
                            return null;
                        }

                        var transaction = new TransactionUnified
                        {
                            TransactionId = log.EntityId ?? Guid.Empty.ToString("N"),
                            CreatedAt = log.Timestamp,
                            ProcessedAt = log.Timestamp
                        };

                        if (values.TryGetValue("kore_id", out var koreId))
                            transaction.KoreId = koreId?.ToString();
                        if (values.TryGetValue("vault_id", out var vaultId))
                            transaction.VaultId = vaultId?.ToString();
                        if (values.TryGetValue("uetr", out var uetr))
                            transaction.Uetr = uetr?.ToString();
                        if (values.TryGetValue("amount", out var amount) && decimal.TryParse(amount?.ToString(), out var amt))
                            transaction.Amount = amt;
                        if (values.TryGetValue("currency", out var currency))
                            transaction.Currency = currency?.ToString() ?? "USD";
                        if (values.TryGetValue("sender_account_id", out var sender))
                            transaction.SenderAccountId = sender?.ToString();
                        if (values.TryGetValue("receiver_account_id", out var receiver))
                            transaction.ReceiverAccountId = receiver?.ToString();
                        if (values.TryGetValue("status", out var status))
                            transaction.Status = MapStatus(status?.ToString());
                        if (values.TryGetValue("reference", out var reference))
                            transaction.Reference = reference?.ToString();

                        transaction.Type = TransactionType.InternalTransfer;
                        transaction.Direction = TransactionDirection.Unknown;
                        transaction.VisibilityState = VisibilityState.Visible;

                        transaction.SourceSystems.Add(SourceName);
                        transaction.SourceMetadata["audit_log_id"] = log.LogId;
                        transaction.SourceMetadata["audit_action"] = log.Action ?? string.Empty;
                        transaction.SourceMetadata["audit_actor_id"] = log.ActorId ?? string.Empty;
                        transaction.SourceMetadata["audit_correlation_id"] = log.CorrelationId ?? string.Empty;

                        return transaction;
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Failed to map audit log to transaction: {LogId}", log.LogId);
                        return null;
                    }
                }

        private TransactionStatus MapStatus(string? status) => status?.ToUpper() switch
        {
            "PENDING" => TransactionStatus.Pending,
            "PROCESSING" => TransactionStatus.Processing,
            "COMPLETED" => TransactionStatus.Completed,
            "SETTLED" => TransactionStatus.Settled,
            "FAILED" => TransactionStatus.Failed,
            _ => TransactionStatus.Unknown
        };

        private Dictionary<string, object> ParseJson(string? json)
        {
            if (string.IsNullOrEmpty(json))
            {
                return new Dictionary<string, object>(); // Production: empty dictionary return
            }

            try
            {
                return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(json)
                    ?? new Dictionary<string, object>();
            }
            catch
            {
                return new Dictionary<string, object>(); // Production: empty dictionary return
            }
        }

        private class AuditLogRow
        {
            public string LogId { get; set; } = string.Empty;
            public string? EntityType { get; set; }
            public string? EntityId { get; set; }
            public string? Action { get; set; }
            public string? ActorId { get; set; }
            public string? ActorType { get; set; }
            public DateTime Timestamp { get; set; }
            public string? OldValuesJson { get; set; }
            public string? NewValuesJson { get; set; }
            public string? MetadataJson { get; set; }
            public string? IpAddress { get; set; }
            public string? UserAgent { get; set; }
            public string? CorrelationId { get; set; }
            public string? SessionId { get; set; }
        }
    }
}
