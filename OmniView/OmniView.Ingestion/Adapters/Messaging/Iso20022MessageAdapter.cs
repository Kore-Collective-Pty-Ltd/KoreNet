using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using System.Xml.Linq;
using Dapper;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Npgsql;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace OmniView.Ingestion.Adapters.Messaging
{
    public class Iso20022MessageAdapter : IMessageStoreAdapter
    {
        private readonly ILogger<Iso20022MessageAdapter> _logger;
        private readonly Iso20022StoreConfig _config;

        public string SourceName => "ISO20022Store";
        public string SourceType => "MessageStore";
        public bool IsEnabled => _config.Enabled;

        public Iso20022MessageAdapter(
            ILogger<Iso20022MessageAdapter> logger,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _config = config.Value.MessagingStores.Iso20022Store;
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                _logger.LogWarning("ISO 20022 message adapter is disabled or connection string is empty");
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
                _logger.LogError(ex, "Failed to test connection to ISO 20022 store database");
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
                result.ErrorMessage = "ISO 20022 message adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting ISO 20022 messages. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                var messages = await GetIso20022MessagesAsync(dateFrom, dateTo, null, ct);

                foreach (var msg in messages)
                {
                    if (accountFilter != null && accountFilter.Count > 0)
                    {
                        var matchesFilter = accountFilter.Contains(msg.DebtorIban ?? "") ||
                                           accountFilter.Contains(msg.CreditorIban ?? "") ||
                                           accountFilter.Contains(msg.DebtorBic ?? "") ||
                                           accountFilter.Contains(msg.CreditorBic ?? "");
                        if (!matchesFilter) continue;
                    }

                    var transaction = MapToTransactionUnified(msg);
                    result.Transactions.Add(transaction);
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} ISO 20022 messages in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest ISO 20022 messages");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task<List<SwiftMessage>> GetSwiftMessagesAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? messageType = null,
            CancellationToken ct = default)
        {
            return new List<SwiftMessage>(); // Production: empty list return
        }

        public async Task<List<Iso20022Message>> GetIso20022MessagesAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? messageType = null,
            CancellationToken ct = default)
        {
            var messages = new List<Iso20022Message>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                return messages;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);

                var messageTypes = messageType != null
                    ? new List<string> { messageType }
                    : _config.MessageTypes;

                var sql = @"
                    SELECT 
                        message_id as MessageId,
                        message_type as MessageType,
                        uetr as Uetr,
                        end_to_end_id as EndToEndId,
                        instruction_id as InstructionId,
                        transaction_id as TransactionId,
                        creation_date_time as CreationDateTime,
                        settlement_date as SettlementDate,
                        amount as Amount,
                        currency as Currency,
                        debtor_name as DebtorName,
                        debtor_iban as DebtorIban,
                        debtor_bic as DebtorBic,
                        debtor_agent_bic as DebtorAgentBic,
                        creditor_name as CreditorName,
                        creditor_iban as CreditorIban,
                        creditor_bic as CreditorBic,
                        creditor_agent_bic as CreditorAgentBic,
                        remittance_info as RemittanceInfo,
                        charge_bearer as ChargeBearer,
                        status as Status,
                        direction as Direction,
                        received_at as ReceivedAt,
                        processed_at as ProcessedAt,
                        raw_xml as RawXml
                    FROM iso20022_messages
                    WHERE received_at >= @DateFrom AND received_at <= @DateTo
                    AND message_type = ANY(@MessageTypes)
                    ORDER BY received_at ASC";

                var rows = await connection.QueryAsync<Iso20022MessageRow>(
                    sql, new { DateFrom = dateFrom, DateTo = dateTo, MessageTypes = messageTypes.ToArray() });

                foreach (var row in rows)
                {
                    messages.Add(new Iso20022Message
                    {
                        MessageId = row.MessageId,
                        MessageType = row.MessageType ?? "pacs.008",
                        Uetr = row.Uetr,
                        EndToEndId = row.EndToEndId,
                        InstructionId = row.InstructionId,
                        TransactionId = row.TransactionId,
                        CreationDateTime = row.CreationDateTime,
                        SettlementDate = row.SettlementDate,
                        Amount = row.Amount,
                        Currency = row.Currency ?? "USD",
                        DebtorName = row.DebtorName,
                        DebtorIban = row.DebtorIban,
                        DebtorBic = row.DebtorBic,
                        DebtorAgentBic = row.DebtorAgentBic,
                        CreditorName = row.CreditorName,
                        CreditorIban = row.CreditorIban,
                        CreditorBic = row.CreditorBic,
                        CreditorAgentBic = row.CreditorAgentBic,
                        RemittanceInfo = row.RemittanceInfo,
                        ChargeBearer = row.ChargeBearer,
                        Status = row.Status ?? "RECEIVED",
                        Direction = row.Direction ?? "INBOUND",
                        ReceivedAt = row.ReceivedAt,
                        ProcessedAt = row.ProcessedAt,
                        RawXml = row.RawXml
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get ISO 20022 messages from database");
            }

            return messages;
        }

        private TransactionUnified MapToTransactionUnified(Iso20022Message msg)
        {
            var transaction = new TransactionUnified
            {
                TransactionId = msg.MessageId,
                Uetr = msg.Uetr,
                Trn = msg.EndToEndId,
                Pacs008Reference = msg.MessageType == "pacs.008" ? msg.EndToEndId : null,
                Amount = msg.Amount,
                Currency = msg.Currency,
                Type = MapMessageTypeToTransactionType(msg.MessageType),
                Direction = msg.Direction?.ToUpper() == "OUTBOUND" ? TransactionDirection.Outbound : TransactionDirection.Inbound,
                Status = MapStatus(msg.Status),
                VisibilityState = MapVisibilityState(msg.Status),
                CreatedAt = msg.CreationDateTime ?? msg.ReceivedAt,
                ProcessedAt = msg.ProcessedAt ?? msg.ReceivedAt,
                SettledAt = msg.Status == "SETTLED" ? msg.SettlementDate : null,
                SenderName = msg.DebtorName,
                SenderIban = msg.DebtorIban,
                SenderBic = msg.DebtorBic,
                SenderBankBic = msg.DebtorAgentBic,
                ReceiverName = msg.CreditorName,
                ReceiverIban = msg.CreditorIban,
                ReceiverBic = msg.CreditorBic,
                ReceiverBankBic = msg.CreditorAgentBic,
                Narrative = msg.RemittanceInfo
            };

            transaction.SourceSystems.Add(SourceName);

            if (!string.IsNullOrEmpty(msg.RawXml))
            {
                try
                {
                    var koreId = ExtractKoreIdFromXml(msg.RawXml);
                    if (!string.IsNullOrEmpty(koreId))
                    {
                        transaction.KoreId = koreId;
                    }
                }
                catch { }
            }

            return transaction;
        }

        private string? ExtractKoreIdFromXml(string xml)
        {
            try
            {
                var doc = XDocument.Parse(xml);
                var rmtInf = doc.Descendants()
                    .FirstOrDefault(e => e.Name.LocalName == "RmtInf" || e.Name.LocalName == "Ustrd");

                if (rmtInf != null)
                {
                    var text = rmtInf.Value;
                    var match = System.Text.RegularExpressions.Regex.Match(
                        text, @"KOREID[:\s]*([A-Z0-9\-]+)", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
                    if (match.Success)
                    {
                        return match.Groups[1].Value;
                    }
                }
            }
            catch { }

            return null;
        }

        private TransactionType MapMessageTypeToTransactionType(string messageType) => messageType switch
        {
            "pacs.008" => TransactionType.SwiftTransfer,
            "pacs.009" => TransactionType.SwiftTransfer,
            "camt.053" => TransactionType.BankTransfer,
            "camt.054" => TransactionType.BankTransfer,
            _ => TransactionType.SwiftTransfer
        };

        private TransactionStatus MapStatus(string? status) => status?.ToUpper() switch
        {
            "RECEIVED" => TransactionStatus.Pending,
            "PROCESSING" => TransactionStatus.Processing,
            "SETTLED" => TransactionStatus.Settled,
            "COMPLETED" => TransactionStatus.Completed,
            "FAILED" => TransactionStatus.Failed,
            "REJECTED" => TransactionStatus.Rejected,
            "ACCP" => TransactionStatus.Completed,
            "ACSC" => TransactionStatus.Settled,
            "ACSP" => TransactionStatus.Processing,
            "PDNG" => TransactionStatus.Pending,
            "RJCT" => TransactionStatus.Rejected,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string? status) => status?.ToUpper() switch
        {
            "SETTLED" => VisibilityState.Spendable,
            "COMPLETED" => VisibilityState.Available,
            "ACSC" => VisibilityState.Spendable,
            "ACCP" => VisibilityState.Available,
            "PROCESSING" => VisibilityState.Dependable,
            "ACSP" => VisibilityState.Dependable,
            "RECEIVED" => VisibilityState.Visible,
            "PDNG" => VisibilityState.Visible,
            _ => VisibilityState.NotVisible
        };

        private class Iso20022MessageRow
        {
            public string MessageId { get; set; } = string.Empty;
            public string? MessageType { get; set; }
            public string? Uetr { get; set; }
            public string? EndToEndId { get; set; }
            public string? InstructionId { get; set; }
            public string? TransactionId { get; set; }
            public DateTime? CreationDateTime { get; set; }
            public DateTime? SettlementDate { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public string? DebtorName { get; set; }
            public string? DebtorIban { get; set; }
            public string? DebtorBic { get; set; }
            public string? DebtorAgentBic { get; set; }
            public string? CreditorName { get; set; }
            public string? CreditorIban { get; set; }
            public string? CreditorBic { get; set; }
            public string? CreditorAgentBic { get; set; }
            public string? RemittanceInfo { get; set; }
            public string? ChargeBearer { get; set; }
            public string? Status { get; set; }
            public string? Direction { get; set; }
            public DateTime ReceivedAt { get; set; }
            public DateTime? ProcessedAt { get; set; }
            public string? RawXml { get; set; }
        }
    }
}
