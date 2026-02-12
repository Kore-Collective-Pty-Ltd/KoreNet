using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Messaging.ServiceBus;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.DLQ
{
    public class ServiceBusDlqWriter : IDlqWriter, IAsyncDisposable
    {
        private readonly ServiceBusClient _client;
        private readonly ServiceBusSender _sender;
        private readonly ILogger<ServiceBusDlqWriter> _logger;
        private readonly string _queueName;
        private readonly List<DlqMessage> _inMemoryBuffer = new();
        private readonly object _bufferLock = new();

        public ServiceBusDlqWriter(
            string connectionString,
            string queueName,
            ILogger<ServiceBusDlqWriter> logger)
        {
            if (string.IsNullOrEmpty(connectionString))
                throw new ArgumentNullException(nameof(connectionString)); // Production: null guard
            
            _queueName = queueName ?? "ops-retro-dlq";
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            
            _client = new ServiceBusClient(connectionString);
            _sender = _client.CreateSender(_queueName);
        }

        public async Task WriteAsync(DlqMessage message, CancellationToken cancellationToken = default)
        {
            try
            {
                var serviceBusMessage = new ServiceBusMessage(JsonSerializer.Serialize(message))
                {
                    MessageId = message.MessageId,
                    CorrelationId = message.CorrelationId,
                    Subject = $"retro-ops-exception:{message.Stage}",
                    ApplicationProperties =
                    {
                        ["runId"] = message.RunId,
                        ["txId"] = message.TxId,
                        ["uetr"] = message.Uetr,
                        ["stage"] = message.Stage,
                        ["reasonCode"] = message.ReasonCode,
                        ["retryCount"] = message.RetryCount
                    }
                };

                await _sender.SendMessageAsync(serviceBusMessage, cancellationToken);
                
                lock (_bufferLock)
                {
                    _inMemoryBuffer.Add(message);
                }

                _logger.LogInformation(
                    "DLQ message written for tx {TxId} at stage {Stage} with reason {ReasonCode}",
                    message.TxId, message.Stage, message.ReasonCode);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to write DLQ message for tx {TxId}", message.TxId);
                
                lock (_bufferLock)
                {
                    _inMemoryBuffer.Add(message);
                }
                
                throw;
            }
        }

        public async Task WriteBatchAsync(IEnumerable<DlqMessage> messages, CancellationToken cancellationToken = default)
        {
            var messageList = messages.ToList();
            if (!messageList.Any()) return;

            try
            {
                using var batch = await _sender.CreateMessageBatchAsync(cancellationToken);
                
                foreach (var message in messageList)
                {
                    var serviceBusMessage = new ServiceBusMessage(JsonSerializer.Serialize(message))
                    {
                        MessageId = message.MessageId,
                        CorrelationId = message.CorrelationId,
                        Subject = $"retro-ops-exception:{message.Stage}"
                    };

                    if (!batch.TryAddMessage(serviceBusMessage))
                    {
                        await _sender.SendMessagesAsync(batch, cancellationToken);
                        using var newBatch = await _sender.CreateMessageBatchAsync(cancellationToken);
                        newBatch.TryAddMessage(serviceBusMessage);
                    }
                }

                if (batch.Count > 0)
                {
                    await _sender.SendMessagesAsync(batch, cancellationToken);
                }

                lock (_bufferLock)
                {
                    _inMemoryBuffer.AddRange(messageList);
                }

                _logger.LogInformation("DLQ batch of {Count} messages written", messageList.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to write DLQ batch of {Count} messages", messageList.Count);
                
                lock (_bufferLock)
                {
                    _inMemoryBuffer.AddRange(messageList);
                }
                
                throw;
            }
        }

        public Task<IEnumerable<DlqMessage>> GetMessagesForRunAsync(string runId, CancellationToken cancellationToken = default)
        {
            lock (_bufferLock)
            {
                var messages = _inMemoryBuffer.Where(m => m.RunId == runId).ToList();
                return Task.FromResult<IEnumerable<DlqMessage>>(messages);
            }
        }

        public async Task ExportToFileAsync(string runId, string outputPath, CancellationToken cancellationToken = default)
        {
            var messages = await GetMessagesForRunAsync(runId, cancellationToken);
            var messageList = messages.ToList();

            var jsonlPath = Path.Combine(outputPath, "exceptions.jsonl");
            var csvPath = Path.Combine(outputPath, "exceptions.csv");

            Directory.CreateDirectory(outputPath);

            await using (var jsonlWriter = new StreamWriter(jsonlPath))
            {
                foreach (var message in messageList)
                {
                    await jsonlWriter.WriteLineAsync(JsonSerializer.Serialize(message));
                }
            }

            await using (var csvWriter = new StreamWriter(csvPath))
            {
                await csvWriter.WriteLineAsync("MessageId,RunId,TxId,Uetr,Stage,ReasonCode,ReasonMessage,RetryCount,Timestamp");
                foreach (var message in messageList)
                {
                    var line = $"\"{message.MessageId}\",\"{message.RunId}\",\"{message.TxId}\",\"{message.Uetr}\"," +
                               $"\"{message.Stage}\",\"{message.ReasonCode}\",\"{EscapeCsv(message.ReasonMessage)}\"," +
                               $"{message.RetryCount},\"{message.Timestamp:O}\"";
                    await csvWriter.WriteLineAsync(line);
                }
            }

            _logger.LogInformation("Exported {Count} DLQ messages to {Path}", messageList.Count, outputPath);
        }

        private static string EscapeCsv(string value)
        {
            return value?.Replace("\"", "\"\"") ?? string.Empty;
        }

        public async ValueTask DisposeAsync()
        {
            await _sender.DisposeAsync();
            await _client.DisposeAsync();
        }
    }
}
