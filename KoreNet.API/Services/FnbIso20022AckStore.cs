using System.Collections.Concurrent;
using KoreNet.API.Models;

namespace KoreNet.API.Services;

public class FnbIso20022AckStore : IFnbIso20022AckStore
{
    private readonly ConcurrentDictionary<string, FnbIso20022AckState> _byUetr =
        new(StringComparer.OrdinalIgnoreCase);

    public void RegisterInitiation(string uetr, string? runbookId, string? fnbPaymentId)
    {
        _byUetr.AddOrUpdate(
            uetr,
            _ => new FnbIso20022AckState
            {
                Uetr = uetr,
                RunbookId = runbookId,
                FnbPaymentId = fnbPaymentId,
                InitiationStatus = "SUBMITTED",
                UpdatedAtUtc = DateTime.UtcNow
            },
            (_, existing) =>
            {
                existing.RunbookId ??= runbookId;
                existing.FnbPaymentId ??= fnbPaymentId;
                existing.InitiationStatus = "SUBMITTED";
                existing.UpdatedAtUtc = DateTime.UtcNow;
                return existing;
            });
    }

    public void UpsertAck(FnbIso20022InboundAckRequest ack)
    {
        var uetr = ack.Uetr.Trim();
        var record = new FnbIso20022AckRecord
        {
            MessageType = ack.MessageType,
            GroupStatus = ack.GroupStatus ?? string.Empty,
            TransactionStatus = ack.TransactionStatus,
            StatusReason = ack.StatusReason,
            Source = ack.Source,
            Iso20022Xml = ack.Iso20022Xml,
            ReceivedAtUtc = DateTime.UtcNow
        };

        _byUetr.AddOrUpdate(
            uetr,
            _ => new FnbIso20022AckState
            {
                Uetr = uetr,
                RunbookId = ack.RunbookId,
                Pain002 = IsPain002(ack.MessageType) ? record : null,
                Pacs002 = IsPacs002(ack.MessageType) ? record : null,
                UpdatedAtUtc = DateTime.UtcNow
            },
            (_, existing) =>
            {
                existing.RunbookId ??= ack.RunbookId;
                if (IsPain002(ack.MessageType))
                {
                    existing.Pain002 = record;
                }
                if (IsPacs002(ack.MessageType))
                {
                    existing.Pacs002 = record;
                }
                existing.UpdatedAtUtc = DateTime.UtcNow;
                return existing;
            });
    }

    public bool TryGet(string uetr, out FnbIso20022AckState? state) =>
        _byUetr.TryGetValue(uetr, out state);

    private static bool IsPain002(string messageType) =>
        messageType.Contains("pain.002", StringComparison.OrdinalIgnoreCase)
        || messageType.Equals("PAIN002", StringComparison.OrdinalIgnoreCase);

    private static bool IsPacs002(string messageType) =>
        messageType.Contains("pacs.002", StringComparison.OrdinalIgnoreCase)
        || messageType.Equals("PACS002", StringComparison.OrdinalIgnoreCase);
}
