using System.Text;
using System.Text.Json;
using Azure.Messaging.ServiceBus;

// Read-only dead-letter classifier. Peeks (non-destructive) the DLQ subqueue of the
// given entities and prints DeadLetterReason / ErrorDescription + a redacted body summary.
// NEVER receives, completes, abandons or modifies any message.
//
// Usage:
//   dlq-inspector queue:settlements queue:transactions sub:korenet-payment-errors/scribe-audit
// Connection string is read from env KORENET_SB_CONN (never logged).

var conn = Environment.GetEnvironmentVariable("KORENET_SB_CONN");
if (string.IsNullOrWhiteSpace(conn))
{
    Console.Error.WriteLine("KORENET_SB_CONN env var not set.");
    return 2;
}

if (args.Length == 0)
{
    Console.Error.WriteLine("No targets. Pass e.g. queue:settlements sub:topic/subscription");
    return 2;
}

// Redact anything that looks like an account number, IBAN, or long digit run.
static string Redact(string s)
{
    if (string.IsNullOrEmpty(s)) return s;
    s = System.Text.RegularExpressions.Regex.Replace(s, @"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b", "<IBAN>");
    s = System.Text.RegularExpressions.Regex.Replace(s, @"\b\d{8,}\b", "<NUM>");
    return s.Length > 400 ? s[..400] + "…" : s;
}

await using var client = new ServiceBusClient(conn);

foreach (var target in args)
{
    string entity;
    string? subscription = null;
    if (target.StartsWith("queue:", StringComparison.OrdinalIgnoreCase))
    {
        entity = target["queue:".Length..];
    }
    else if (target.StartsWith("sub:", StringComparison.OrdinalIgnoreCase))
    {
        var rest = target["sub:".Length..];
        var slash = rest.IndexOf('/');
        entity = rest[..slash];
        subscription = rest[(slash + 1)..];
    }
    else
    {
        Console.Error.WriteLine($"Skipping malformed target '{target}'.");
        continue;
    }

    Console.WriteLine($"\n=== DLQ: {target} ===");
    ServiceBusReceiver receiver = subscription is null
        ? client.CreateReceiver(entity, new ServiceBusReceiverOptions { SubQueue = SubQueue.DeadLetter })
        : client.CreateReceiver(entity, subscription, new ServiceBusReceiverOptions { SubQueue = SubQueue.DeadLetter });

    await using (receiver)
    {
        try
        {
            var msgs = await receiver.PeekMessagesAsync(maxMessages: 100);
            if (msgs.Count == 0)
            {
                Console.WriteLine("  (empty)");
                continue;
            }

            // Group by dead-letter reason for a quick classification summary.
            var byReason = msgs
                .GroupBy(m => m.DeadLetterReason ?? m.DeadLetterErrorDescription ?? "(none)")
                .OrderByDescending(g => g.Count());

            Console.WriteLine($"  total={msgs.Count}");
            foreach (var g in byReason)
            {
                Console.WriteLine($"  reason=\"{g.Key}\"  count={g.Count()}");
            }

            Console.WriteLine("  --- samples (up to 3) ---");
            foreach (var m in msgs.Take(3))
            {
                var body = Redact(m.Body?.ToString() ?? "");
                Console.WriteLine($"  * seq={m.SequenceNumber} enq={m.EnqueuedTime:u} subj={m.Subject} type={m.ApplicationProperties.GetValueOrDefault("Type")}");
                Console.WriteLine($"    reason={m.DeadLetterReason} desc={m.DeadLetterErrorDescription}");
                Console.WriteLine($"    body={body}");
            }
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"  ERROR peeking {target}: {ex.GetType().Name}: {ex.Message}");
        }
    }
}

return 0;
