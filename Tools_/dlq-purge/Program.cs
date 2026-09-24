using System.Text.Json;
using Azure.Messaging.ServiceBus;

// DLQ archive-then-drain. RECEIVES dead-lettered messages, writes each full message
// (body + metadata) to an evidence .jsonl file, then either COMPLETES (deletes) them
// when DLQ_PURGE_CONFIRM=YES, or ABANDONS them back (archive-only dry-run) otherwise.
// DESTRUCTIVE only in confirm mode. Read connection string from env KORENET_SB_CONN.
//
// Usage: dlq-purge <archiveDir> queue:settlements sub:topic/subscription ...

var conn = Environment.GetEnvironmentVariable("KORENET_SB_CONN");
if (string.IsNullOrWhiteSpace(conn)) { Console.Error.WriteLine("KORENET_SB_CONN not set."); return 2; }
if (args.Length < 2) { Console.Error.WriteLine("Usage: dlq-purge <archiveDir> <target...>"); return 2; }

var archiveDir = args[0];
Directory.CreateDirectory(archiveDir);
var confirm = string.Equals(Environment.GetEnvironmentVariable("DLQ_PURGE_CONFIRM"), "YES", StringComparison.Ordinal);
Console.WriteLine(confirm
    ? "MODE: DRAIN (archive + PERMANENTLY DELETE)"
    : "MODE: ARCHIVE-ONLY dry-run (messages abandoned back; nothing deleted)");

await using var client = new ServiceBusClient(conn);
var grandTotal = 0;

foreach (var target in args.Skip(1))
{
    string entity; string? subscription = null;
    if (target.StartsWith("queue:", StringComparison.OrdinalIgnoreCase)) entity = target["queue:".Length..];
    else if (target.StartsWith("sub:", StringComparison.OrdinalIgnoreCase))
    {
        var rest = target["sub:".Length..]; var slash = rest.IndexOf('/');
        entity = rest[..slash]; subscription = rest[(slash + 1)..];
    }
    else { Console.Error.WriteLine($"Skipping malformed target '{target}'."); continue; }

    var safeName = target.Replace(':', '_').Replace('/', '_');
    var archivePath = Path.Combine(archiveDir, $"{safeName}.dlq.jsonl");
    await using var writer = new StreamWriter(archivePath, append: false);

    ServiceBusReceiver receiver = subscription is null
        ? client.CreateReceiver(entity, new ServiceBusReceiverOptions { SubQueue = SubQueue.DeadLetter, ReceiveMode = ServiceBusReceiveMode.PeekLock })
        : client.CreateReceiver(entity, subscription, new ServiceBusReceiverOptions { SubQueue = SubQueue.DeadLetter, ReceiveMode = ServiceBusReceiveMode.PeekLock });

    var count = 0;
    await using (receiver)
    {
        if (confirm)
        {
            // DRAIN: receive + complete. Completed messages are removed, so the loop ends.
            while (true)
            {
                var batch = await receiver.ReceiveMessagesAsync(maxMessages: 50, maxWaitTime: TimeSpan.FromSeconds(5));
                if (batch is null || batch.Count == 0) break;
                foreach (var m in batch)
                {
                    await writer.WriteLineAsync(JsonSerializer.Serialize(ToRecord(m)));
                    count++;
                    await receiver.CompleteMessageAsync(m);
                }
                await writer.FlushAsync();
            }
        }
        else
        {
            // ARCHIVE-ONLY: peek (non-destructive, does not re-serve). Paginate by sequence.
            long from = 0;
            while (true)
            {
                var batch = await receiver.PeekMessagesAsync(maxMessages: 100, fromSequenceNumber: from);
                if (batch is null || batch.Count == 0) break;
                foreach (var m in batch)
                {
                    await writer.WriteLineAsync(JsonSerializer.Serialize(ToRecord(m)));
                    count++;
                }
                from = batch[^1].SequenceNumber + 1;
                await writer.FlushAsync();
            }
        }
    }

    grandTotal += count;
    Console.WriteLine($"  {target}: archived {count} -> {archivePath}" + (confirm ? " (DELETED)" : " (kept)"));
}

Console.WriteLine($"\nDONE. total messages: {grandTotal} | confirm={confirm}");
return 0;

static object ToRecord(ServiceBusReceivedMessage m) => new
{
    sequenceNumber = m.SequenceNumber,
    enqueuedTime = m.EnqueuedTime,
    messageId = m.MessageId,
    correlationId = m.CorrelationId,
    subject = m.Subject,
    deadLetterReason = m.DeadLetterReason,
    deadLetterErrorDescription = m.DeadLetterErrorDescription,
    applicationProperties = m.ApplicationProperties,
    body = m.Body?.ToString()
};
