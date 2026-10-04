using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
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

namespace OmniView.Ingestion.Adapters.Messaging
{
    public class SwiftMessageAdapter : IMessageStoreAdapter
    {
        private readonly ILogger<SwiftMessageAdapter> _logger;
        private readonly SwiftStoreConfig _config;

        public string SourceName => "SwiftStore";
        public string SourceType => "MessageStore";
        public bool IsEnabled => _config.Enabled;

        public SwiftMessageAdapter(
            ILogger<SwiftMessageAdapter> logger,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _config = config.Value.MessagingStores.SwiftStore;
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                _logger.LogWarning("SWIFT message adapter is disabled or connection string is empty");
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
                _logger.LogError(ex, "Failed to test connection to SWIFT store database");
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
                result.ErrorMessage = "SWIFT message adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting SWIFT messages. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                var messages = await GetSwiftMessagesAsync(dateFrom, dateTo, null, ct);

                foreach (var msg in messages)
                {
                    if (accountFilter != null && accountFilter.Count > 0)
                    {
                        var matchesFilter = accountFilter.Contains(msg.SenderBic ?? "") ||
                                           accountFilter.Contains(msg.ReceiverBic ?? "") ||
                                           accountFilter.Contains(msg.OrderingAccount ?? "") ||
                                           accountFilter.Contains(msg.BeneficiaryAccount ?? "");
                        if (!matchesFilter) continue;
                    }

                    var transaction = MapToTransactionUnified(msg);
                    result.Transactions.Add(transaction);
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} SWIFT messages in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest SWIFT messages");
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
            var messages = new List<SwiftMessage>();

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
                        sender_bic as SenderBic,
                        receiver_bic as ReceiverBic,
                        uetr as Uetr,
                        transaction_reference as TransactionReference,
                        related_reference as RelatedReference,
                        value_date as ValueDate,
                        currency as Currency,
                        amount as Amount,
                        ordering_customer as OrderingCustomer,
                        ordering_account as OrderingAccount,
                        ordering_institution as OrderingInstitution,
                        beneficiary_customer as BeneficiaryCustomer,
                        beneficiary_account as BeneficiaryAccount,
                        beneficiary_institution as BeneficiaryInstitution,
                        remittance_info as RemittanceInfo,
                        sender_to_receiver_info as SenderToReceiverInfo,
                        status as Status,
                        direction as Direction,
                        received_at as ReceivedAt,
                        processed_at as ProcessedAt,
                        raw_message as RawMessage,
                        ack_received as AckReceived,
                        ack_received_at as AckReceivedAt
                    FROM swift_messages
                    WHERE received_at >= @DateFrom AND received_at <= @DateTo
                    AND message_type = ANY(@MessageTypes)
                    ORDER BY received_at ASC";

                var rows = await connection.QueryAsync<SwiftMessageRow>(
                    sql, new { DateFrom = dateFrom, DateTo = dateTo, MessageTypes = messageTypes.ToArray() });

                foreach (var row in rows)
                {
                    messages.Add(new SwiftMessage
                    {
                        MessageId = row.MessageId,
                        MessageType = row.MessageType ?? "MT103",
                        SenderBic = row.SenderBic,
                        ReceiverBic = row.ReceiverBic,
                        Uetr = row.Uetr,
                        TransactionReference = row.TransactionReference,
                        RelatedReference = row.RelatedReference,
                        ValueDate = row.ValueDate,
                        Currency = row.Currency ?? "USD",
                        Amount = row.Amount,
                        OrderingCustomer = row.OrderingCustomer,
                        OrderingAccount = row.OrderingAccount,
                        OrderingInstitution = row.OrderingInstitution,
                        BeneficiaryCustomer = row.BeneficiaryCustomer,
                        BeneficiaryAccount = row.BeneficiaryAccount,
                        BeneficiaryInstitution = row.BeneficiaryInstitution,
                        RemittanceInfo = row.RemittanceInfo,
                        SenderToReceiverInfo = row.SenderToReceiverInfo,
                        Status = row.Status ?? "RECEIVED",
                        Direction = row.Direction ?? "INBOUND",
                        ReceivedAt = row.ReceivedAt,
                        ProcessedAt = row.ProcessedAt,
                        RawMessage = row.RawMessage,
                        AckReceived = row.AckReceived,
                        AckReceivedAt = row.AckReceivedAt
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get SWIFT messages from database");
            }

            return messages;
        }

        public async Task<List<Iso20022Message>> GetIso20022MessagesAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? messageType = null,
            CancellationToken ct = default)
        {
            return new List<Iso20022Message>(); // Production: empty list return
        }

        private TransactionUnified MapToTransactionUnified(SwiftMessage msg)
        {
            var transaction = new TransactionUnified
            {
                TransactionId = msg.MessageId,
                Uetr = msg.Uetr,
                Trn = msg.TransactionReference,
                Mt103Reference = msg.MessageType == "MT103" ? msg.TransactionReference : null,
                Mt910Reference = msg.MessageType == "MT910" ? msg.TransactionReference : null,
                Mt202Reference = msg.MessageType == "MT202" || msg.MessageType == "MT202COV" ? msg.TransactionReference : null,
                Amount = msg.Amount,
                Currency = msg.Currency,
                Type = MapMessageTypeToTransactionType(msg.MessageType),
                Direction = msg.Direction?.ToUpper() == "OUTBOUND" ? TransactionDirection.Outbound : TransactionDirection.Inbound,
                Status = MapStatus(msg.Status),
                VisibilityState = MapVisibilityState(msg.Status, msg.AckReceived),
                CreatedAt = msg.ReceivedAt,
                ProcessedAt = msg.ProcessedAt ?? msg.ReceivedAt,
                SettledAt = msg.Status == "SETTLED" ? msg.ProcessedAt : null,
                SenderBic = msg.SenderBic,
                SenderAccountId = msg.OrderingAccount,
                SenderName = msg.OrderingCustomer,
                SenderBankName = msg.OrderingInstitution,
                ReceiverBic = msg.ReceiverBic,
                ReceiverAccountId = msg.BeneficiaryAccount,
                ReceiverName = msg.BeneficiaryCustomer,
                ReceiverBankName = msg.BeneficiaryInstitution,
                Narrative = msg.RemittanceInfo
            };

            transaction.SourceSystems.Add(SourceName);

            var koreIdMatch = Regex.Match(msg.SenderToReceiverInfo ?? "", @"KOREID[:\s]*([A-Z0-9\-]+)", RegexOptions.IgnoreCase);
            if (koreIdMatch.Success)
            {
                transaction.KoreId = koreIdMatch.Groups[1].Value;
            }

            if (msg.SenderToReceiverInfo?.Contains("/ACK/REQUEST ACKNOWLEDGMENT") == true)
            {
                transaction.SourceMetadata["ack_requested"] = true;
            }

            return transaction;
        }

        private TransactionType MapMessageTypeToTransactionType(string messageType) => messageType switch
        {
            "MT103" => TransactionType.SwiftTransfer,
            "MT910" => TransactionType.SwiftTransfer,
            "MT202" => TransactionType.SwiftTransfer,
            "MT202COV" => TransactionType.SwiftTransfer,
            "MT199" => TransactionType.SwiftTransfer,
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
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string? status, bool ackReceived)
        {
            if (status?.ToUpper() == "SETTLED" || status?.ToUpper() == "COMPLETED")
            {
                return ackReceived ? VisibilityState.Spendable : VisibilityState.Available;
            }
            if (status?.ToUpper() == "PROCESSING")
            {
                return VisibilityState.Dependable;
            }
            if (status?.ToUpper() == "RECEIVED")
            {
                return VisibilityState.Visible;
            }
            return VisibilityState.NotVisible;
        }

        private class SwiftMessageRow
        {
            public string MessageId { get; set; } = string.Empty;
            public string? MessageType { get; set; }
            public string? SenderBic { get; set; }
            public string? ReceiverBic { get; set; }
            public string? Uetr { get; set; }
            public string? TransactionReference { get; set; }
            public string? RelatedReference { get; set; }
            public DateTime? ValueDate { get; set; }
            public string? Currency { get; set; }
            public decimal Amount { get; set; }
            public string? OrderingCustomer { get; set; }
            public string? OrderingAccount { get; set; }
            public string? OrderingInstitution { get; set; }
            public string? BeneficiaryCustomer { get; set; }
            public string? BeneficiaryAccount { get; set; }
            public string? BeneficiaryInstitution { get; set; }
            public string? RemittanceInfo { get; set; }
            public string? SenderToReceiverInfo { get; set; }
            public string? Status { get; set; }
            public string? Direction { get; set; }
            public DateTime ReceivedAt { get; set; }
            public DateTime? ProcessedAt { get; set; }
            public string? RawMessage { get; set; }
            public bool AckReceived { get; set; }
            public DateTime? AckReceivedAt { get; set; }
        }
    }
}
