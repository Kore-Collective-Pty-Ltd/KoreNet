using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.DLQ
{
    public class FileDlqWriter : IDlqWriter
    {
        private readonly string _basePath;
        private readonly ILogger<FileDlqWriter> _logger;
        private readonly ConcurrentDictionary<string, List<DlqMessage>> _messagesByRun = new();
        private readonly SemaphoreSlim _writeLock = new(1, 1);

        public FileDlqWriter(
            string basePath,
            ILogger<FileDlqWriter> logger)
        {
            _basePath = basePath ?? "/var/korenet/retro-ops/exceptions";
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            
            Directory.CreateDirectory(_basePath);
        }

        public async Task WriteAsync(DlqMessage message, CancellationToken cancellationToken = default)
        {
            await _writeLock.WaitAsync(cancellationToken);
            try
            {
                var runMessages = _messagesByRun.GetOrAdd(message.RunId, _ => new List<DlqMessage>());
                lock (runMessages)
                {
                    runMessages.Add(message);
                }

                var runPath = Path.Combine(_basePath, message.RunId);
                Directory.CreateDirectory(runPath);

                var filePath = Path.Combine(runPath, "exceptions.jsonl");
                var json = JsonSerializer.Serialize(message);
                
                await File.AppendAllTextAsync(filePath, json + Environment.NewLine, cancellationToken);

                _logger.LogInformation(
                    "DLQ message written to file for tx {TxId} at stage {Stage} with reason {ReasonCode}",
                    message.TxId, message.Stage, message.ReasonCode);
            }
            finally
            {
                _writeLock.Release();
            }
        }

        public async Task WriteBatchAsync(IEnumerable<DlqMessage> messages, CancellationToken cancellationToken = default)
        {
            var messageList = messages.ToList();
            if (!messageList.Any()) return;

            await _writeLock.WaitAsync(cancellationToken);
            try
            {
                var messagesByRun = messageList.GroupBy(m => m.RunId);
                
                foreach (var group in messagesByRun)
                {
                    var runId = group.Key;
                    var runMessages = _messagesByRun.GetOrAdd(runId, _ => new List<DlqMessage>());
                    
                    lock (runMessages)
                    {
                        runMessages.AddRange(group);
                    }

                    var runPath = Path.Combine(_basePath, runId);
                    Directory.CreateDirectory(runPath);

                    var filePath = Path.Combine(runPath, "exceptions.jsonl");
                    var lines = group.Select(m => JsonSerializer.Serialize(m));
                    
                    await File.AppendAllLinesAsync(filePath, lines, cancellationToken);
                }

                _logger.LogInformation("DLQ batch of {Count} messages written to files", messageList.Count);
            }
            finally
            {
                _writeLock.Release();
            }
        }

        public Task<IEnumerable<DlqMessage>> GetMessagesForRunAsync(string runId, CancellationToken cancellationToken = default)
        {
            if (_messagesByRun.TryGetValue(runId, out var messages))
            {
                lock (messages)
                {
                    return Task.FromResult<IEnumerable<DlqMessage>>(messages.ToList());
                }
            }

            var runPath = Path.Combine(_basePath, runId, "exceptions.jsonl");
            if (File.Exists(runPath))
            {
                var loadedMessages = File.ReadAllLines(runPath)
                    .Where(line => !string.IsNullOrWhiteSpace(line))
                    .Select(line => JsonSerializer.Deserialize<DlqMessage>(line)!)
                    .ToList();
                
                _messagesByRun[runId] = loadedMessages;
                return Task.FromResult<IEnumerable<DlqMessage>>(loadedMessages);
            }

            return Task.FromResult<IEnumerable<DlqMessage>>(Array.Empty<DlqMessage>());
        }

        public async Task ExportToFileAsync(string runId, string outputPath, CancellationToken cancellationToken = default)
        {
            var messages = await GetMessagesForRunAsync(runId, cancellationToken);
            var messageList = messages.ToList();

            Directory.CreateDirectory(outputPath);

            var jsonlPath = Path.Combine(outputPath, "exceptions.jsonl");
            var csvPath = Path.Combine(outputPath, "exceptions.csv");

            await using (var jsonlWriter = new StreamWriter(jsonlPath))
            {
                foreach (var message in messageList)
                {
                    await jsonlWriter.WriteLineAsync(JsonSerializer.Serialize(message));
                }
            }

            await using (var csvWriter = new StreamWriter(csvPath))
            {
                await csvWriter.WriteLineAsync("MessageId,RunId,TxId,Uetr,Stage,ReasonCode,ReasonMessage,RetryCount,Timestamp,ExceptionType");
                foreach (var message in messageList)
                {
                    var line = $"\"{message.MessageId}\",\"{message.RunId}\",\"{message.TxId}\",\"{message.Uetr}\"," +
                               $"\"{message.Stage}\",\"{message.ReasonCode}\",\"{EscapeCsv(message.ReasonMessage)}\"," +
                               $"{message.RetryCount},\"{message.Timestamp:O}\",\"{message.ExceptionType ?? ""}\"";
                    await csvWriter.WriteLineAsync(line);
                }
            }

            _logger.LogInformation("Exported {Count} DLQ messages to {Path}", messageList.Count, outputPath);
        }

        private static string EscapeCsv(string value)
        {
            return value?.Replace("\"", "\"\"") ?? string.Empty;
        }
    }

    public class ExceptionQuarantine : IExceptionQuarantine
    {
        private readonly ConcurrentDictionary<string, ConcurrentDictionary<string, string>> _quarantinedByRun = new();
        private readonly ILogger<ExceptionQuarantine> _logger;

        public ExceptionQuarantine(ILogger<ExceptionQuarantine> logger)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
        }

        public Task QuarantineAsync(string runId, string txId, string reason, Exception? exception = null, CancellationToken cancellationToken = default)
        {
            var runQuarantine = _quarantinedByRun.GetOrAdd(runId, _ => new ConcurrentDictionary<string, string>());
            runQuarantine[txId] = reason;
            
            _logger.LogWarning(
                "Transaction {TxId} quarantined for run {RunId}: {Reason}",
                txId, runId, reason);
            
            return Task.CompletedTask;
        }

        public Task<bool> IsQuarantinedAsync(string runId, string txId, CancellationToken cancellationToken = default)
        {
            if (_quarantinedByRun.TryGetValue(runId, out var runQuarantine))
            {
                return Task.FromResult(runQuarantine.ContainsKey(txId));
            }
            return Task.FromResult(false); // Production: sync result wrapped
        }

        public Task<IEnumerable<string>> GetQuarantinedTxIdsAsync(string runId, CancellationToken cancellationToken = default)
        {
            if (_quarantinedByRun.TryGetValue(runId, out var runQuarantine))
            {
                return Task.FromResult<IEnumerable<string>>(runQuarantine.Keys.ToList());
            }
            return Task.FromResult<IEnumerable<string>>(Array.Empty<string>());
        }
    }
}
