using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace EternalDragon.Module.Services;

public interface IChronicleService
{
    Task<ChronicleEntry> AppendAsync(string entryType, string source, object payload, string custodianId, CancellationToken ct = default);
    Task<ChronicleEntry?> GetAsync(Guid entryId, CancellationToken ct = default);
    Task<IReadOnlyList<ChronicleEntry>> QueryAsync(string entryType, DateTimeOffset from, DateTimeOffset to, CancellationToken ct = default);
}

public sealed class ChronicleService : IChronicleService
{
    private readonly FabricDbContext _db;
    private readonly ServiceBusSender _sender;
    private readonly ICustodianSigningService _custodianSigning;
    private readonly ILogger<ChronicleService> _logger;

    public ChronicleService(
        FabricDbContext db,
        ServiceBusSender sender,
        ICustodianSigningService custodianSigning,
        ILogger<ChronicleService> logger)
    {
        _db = db;
        _sender = sender;
        _custodianSigning = custodianSigning;
        _logger = logger;
    }

    public async Task<ChronicleEntry> AppendAsync(
        string entryType,
        string source,
        object payload,
        string custodianId,
        CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(entryType);
        ArgumentException.ThrowIfNullOrWhiteSpace(source);
        ArgumentException.ThrowIfNullOrWhiteSpace(custodianId);
        ArgumentNullException.ThrowIfNull(payload);

        var correlationId = Guid.NewGuid();
        var payloadJson = JsonSerializer.Serialize(payload);
        var hmac = ComputeHmac(payloadJson, correlationId);
        var custodianSig = await _custodianSigning.SignCustodianPayloadAsync(
            $"{correlationId}:{payloadJson}", custodianId, ct);

        var entry = new ChronicleEntry
        {
            CorrelationId = correlationId,
            EntryType = entryType,
            Source = source,
            PayloadJson = payloadJson,
            HmacSha256Signature = hmac,
            CustodianSignature = custodianSig,
            CustodianId = custodianId,
        };

        _db.EternalDragonChronicles.Add(entry);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Chronicle appended. EntryId={EntryId} Type={EntryType} Source={Source} CorrelationId={CorrelationId}",
            entry.EntryId, entryType, source, correlationId);

        await PublishContinuityEventAsync(entry, ct);

        return entry;
    }

    public async Task<ChronicleEntry?> GetAsync(Guid entryId, CancellationToken ct = default)
    {
        return await _db.EternalDragonChronicles.AsNoTracking()
            .FirstOrDefaultAsync(x => x.EntryId == entryId, ct);
    }

    public async Task<IReadOnlyList<ChronicleEntry>> QueryAsync(
        string entryType, DateTimeOffset from, DateTimeOffset to, CancellationToken ct = default)
    {
        return await _db.EternalDragonChronicles.AsNoTracking()
            .Where(x => x.EntryType == entryType && x.RecordedAt >= from && x.RecordedAt <= to)
            .OrderBy(x => x.RecordedAt)
            .ToListAsync(ct);
    }

    private static string ComputeHmac(string payload, Guid correlationId)
    {
        // Key is loaded from environment — never hardcoded.
        var keyHex = Environment.GetEnvironmentVariable("ETERNAL_DRAGON_HMAC_KEY")
            ?? throw new InvalidOperationException("ETERNAL_DRAGON_HMAC_KEY is not set.");
        var key = Convert.FromHexString(keyHex);
        using var hmac = new HMACSHA256(key);
        var input = Encoding.UTF8.GetBytes($"{correlationId}:{payload}");
        return Convert.ToBase64String(hmac.ComputeHash(input));
    }

    private async Task PublishContinuityEventAsync(ChronicleEntry entry, CancellationToken ct)
    {
        try
        {
            var payload = new
            {
                eventType = "CHRONICLE_APPENDED",
                entryId = entry.EntryId,
                correlationId = entry.CorrelationId,
                entryType = entry.EntryType,
                source = entry.Source,
                recordedAt = entry.RecordedAt,
                severity = "INFO",
                topic = "korenet-continuity-events"
            };
            var eventPayload = JsonSerializer.Serialize(payload);

            var message = new ServiceBusMessage(eventPayload)
            {
                ContentType = "application/json",
                MessageId = entry.EntryId.ToString(),
                CorrelationId = entry.CorrelationId.ToString()
            };
            EventEnvelopeStamping.Apply(message, payload, "service:eternal-dragon-module"); // PUB-05

            await _sender.SendMessageAsync(message, ct);
        }
        catch (Exception ex)
        {
            // Chronicle write succeeded; event publish failure is non-fatal but must be logged.
            _logger.LogError(ex,
                "Failed to publish continuity event for chronicle entry {EntryId}. CorrelationId={CorrelationId}",
                entry.EntryId, entry.CorrelationId);
        }
    }
}
