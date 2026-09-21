using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities.PostSettlement;
using KoreNet.API.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

/// <summary>
/// Records FNB ISO 20022 instructions and acknowledgements in the settlement
/// ledger (settlement.payment + settlement.bank_ack).
///
/// The previous store was a ConcurrentDictionary, so an acknowledgement did not
/// survive a pod restart and was visible to nothing outside this API. A missing
/// acknowledgement is indistinguishable from the bank never having replied,
/// which for a submitted instruction is not an acceptable failure mode.
/// </summary>
public class FnbIso20022LedgerAckStore : IFnbIso20022AckStore
{
    private const string BankName = "FNB";
    private const string BankBic = "FIRNZAJJ";
    private const string Channel = "FNB_H2H";

    /// <summary>ISO 4217 "no currency" — used rather than guessing one.</summary>
    private const string UnknownCurrency = "XXX";

    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<FnbIso20022LedgerAckStore> _logger;

    public FnbIso20022LedgerAckStore(
        IServiceScopeFactory scopeFactory,
        ILogger<FnbIso20022LedgerAckStore> logger)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
    }

    public void RegisterInitiation(FnbIso20022InitiationContext initiation)
    {
        var uetr = Normalise(initiation.Uetr);
        if (uetr is null)
        {
            _logger.LogWarning("FNB initiation supplied no UETR; nothing recorded");
            return;
        }

        Execute(uetr, db =>
        {
            var payment = Find(db, uetr) ?? Create(db, uetr, initiation);

            payment.Rail = "FNB";
            payment.CurrentState = "SUBMITTED";
            if (initiation.Amount.HasValue) payment.Amount = initiation.Amount.Value;
            if (!string.IsNullOrWhiteSpace(initiation.Currency))
            {
                payment.Currency = initiation.Currency.Trim().ToUpperInvariant();
            }
            payment.SourceVaultId ??= initiation.SourceVaultId;
            payment.SenderAccountRef ??= initiation.SenderAccount;
            payment.BeneficiaryName ??= initiation.BeneficiaryName;
            payment.BeneficiaryAccount ??= initiation.BeneficiaryAccount;
            payment.ReceiverInstitution ??= initiation.BeneficiaryBic;
            payment.EndToEndId ??= initiation.EndToEndId;
            payment.UpdatedAt = DateTime.UtcNow;

            var meta = ReadMetadata(payment);
            meta.RunbookId ??= initiation.RunbookId;
            meta.FnbPaymentId ??= initiation.FnbPaymentId;
            meta.ReservationId ??= initiation.ReservationId;
            WriteMetadata(payment, meta);
        });
    }

    public void UpsertAck(FnbIso20022InboundAckRequest ack)
    {
        var uetr = Normalise(ack.Uetr);
        if (uetr is null)
        {
            _logger.LogWarning("FNB acknowledgement supplied no UETR; nothing recorded");
            return;
        }

        Execute(uetr, db =>
        {
            // An acknowledgement for an instruction we have no record of is
            // still evidence, so record it rather than discarding it.
            var payment = Find(db, uetr);
            if (payment is null)
            {
                payment = Create(db, uetr, new FnbIso20022InitiationContext
                {
                    Uetr = uetr,
                    RunbookId = ack.RunbookId,
                    KoreId = ack.KoreId,
                });
                payment.Rail = "FNB";
                payment.CurrentState = "ACK_RECEIVED_UNMATCHED";
                _logger.LogWarning(
                    "FNB acknowledgement for unknown UETR {Uetr}; recorded as unmatched",
                    uetr);
            }

            var family = Family(ack.MessageType);
            if (family is null)
            {
                _logger.LogWarning(
                    "FNB acknowledgement for UETR {Uetr} has unrecognised message type {MessageType}",
                    uetr, ack.MessageType);
                return;
            }

            db.SaveChanges();

            var existing = db.BankAcks
                .Where(a => a.PaymentId == payment.Id)
                .ToList()
                .FirstOrDefault(a => Family(a.MessageType ?? string.Empty) == family);

            var row = existing ?? new BankAckEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = payment.Id,
                CreatedAt = DateTime.UtcNow,
                CreatedBy = ack.Source,
            };

            row.BankRole = "SENDER_BANK";
            row.BankName = BankName;
            row.Swift = BankBic;
            row.AckStatus = string.IsNullOrWhiteSpace(ack.GroupStatus)
                ? "UNKNOWN"
                : ack.GroupStatus.Trim().ToUpperInvariant();
            row.AckRef = uetr;
            row.AckAt = DateTime.UtcNow;
            row.MessageType = ack.MessageType;
            row.ReasonDescription = Truncate(ack.StatusReason, 500);
            row.RawPayloadHash = Sha256(ack.Iso20022Xml);
            row.MetadataJson = JsonSerializer.Serialize(new AckMetadata
            {
                Source = ack.Source,
                TransactionStatus = ack.TransactionStatus,
                StatusReason = ack.StatusReason,
                Iso20022Xml = ack.Iso20022Xml,
            });

            if (existing is null) db.BankAcks.Add(row);

            payment.CurrentState = NextState(payment.CurrentState, family, row.AckStatus);
            payment.UpdatedAt = DateTime.UtcNow;

            var meta = ReadMetadata(payment);
            meta.RunbookId ??= ack.RunbookId;
            WriteMetadata(payment, meta);
        });
    }

    public bool TryGet(string uetr, out FnbIso20022AckState? state)
    {
        state = null;
        var key = Normalise(uetr);
        if (key is null) return false;

        using var scope = _scopeFactory.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

        var payment = Find(db, key, tracked: false);
        if (payment is null) return false;

        var acks = db.BankAcks.AsNoTracking()
            .Where(a => a.PaymentId == payment.Id)
            .ToList();

        var meta = ReadMetadata(payment);
        state = new FnbIso20022AckState
        {
            Uetr = meta.Uetr ?? key,
            RunbookId = meta.RunbookId,
            FnbPaymentId = meta.FnbPaymentId,
            ReservationId = meta.ReservationId,
            InitiationStatus = payment.CurrentState,
            UpdatedAtUtc = payment.UpdatedAt ?? payment.CreatedAt,
            Pain002 = ToRecord(acks.FirstOrDefault(a => Family(a.MessageType ?? string.Empty) == "pain.002")),
            Pacs002 = ToRecord(acks.FirstOrDefault(a => Family(a.MessageType ?? string.Empty) == "pacs.002")),
        };
        return true;
    }

    private void Execute(string uetr, Action<FabricDbContext> work)
    {
        for (var attempt = 0; ; attempt++)
        {
            using var scope = _scopeFactory.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            try
            {
                work(db);
                db.SaveChanges();
                return;
            }
            catch (DbUpdateException ex) when (attempt == 0)
            {
                // Concurrent acknowledgement created the row first; retry onto it.
                _logger.LogWarning(ex,
                    "Contention writing FNB ledger record for UETR {Uetr}; retrying", uetr);
            }
        }
    }

    private static PaymentEntity? Find(FabricDbContext db, string uetr, bool tracked = true)
    {
        var set = tracked ? db.Payments : db.Payments.AsNoTracking();
        return TryParseUetr(uetr) is { } guid
            ? set.FirstOrDefault(p => p.UETR == guid)
            : set.FirstOrDefault(p => p.InstructionId == uetr);
    }

    private static PaymentEntity Create(
        FabricDbContext db, string uetr, FnbIso20022InitiationContext initiation)
    {
        var guid = TryParseUetr(uetr);
        var payment = new PaymentEntity
        {
            Id = Guid.NewGuid(),
            KoreId = Guid.TryParse(initiation.KoreId, out var kore) ? kore : Guid.NewGuid(),
            Rail = "FNB",
            Amount = initiation.Amount ?? 0m,
            Currency = string.IsNullOrWhiteSpace(initiation.Currency)
                ? UnknownCurrency
                : initiation.Currency.Trim().ToUpperInvariant(),
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow,
            CurrentState = "INITIATED",
            VisibilityState = "UNKNOWN",
            UETR = guid,
            // A UETR that is not a UUID still has to be findable.
            InstructionId = guid.HasValue ? initiation.InstructionId : uetr,
            EndToEndId = initiation.EndToEndId,
            SourceVaultId = initiation.SourceVaultId,
            SenderInstitution = BankBic,
            SenderAccountRef = initiation.SenderAccount,
            ReceiverInstitution = initiation.BeneficiaryBic,
            BeneficiaryName = initiation.BeneficiaryName,
            BeneficiaryAccount = initiation.BeneficiaryAccount,
            CorrelationId = Guid.TryParse(initiation.CorrelationId, out var corr) ? corr : null,
        };

        WriteMetadata(payment, new PaymentMetadata
        {
            Uetr = uetr,
            RunbookId = initiation.RunbookId,
            FnbPaymentId = initiation.FnbPaymentId,
            Channel = Channel,
        });

        db.Payments.Add(payment);
        return payment;
    }

    public static string NextState(string current, string family, string ackStatus)
    {
        if (string.Equals(ackStatus, "RJCT", StringComparison.OrdinalIgnoreCase))
        {
            return "REJECTED";
        }
        if (family == "pacs.002" && string.Equals(ackStatus, "ACCC", StringComparison.OrdinalIgnoreCase))
        {
            return "BANK_CONFIRMED";
        }
        if (family == "pain.002" && string.Equals(ackStatus, "ACCP", StringComparison.OrdinalIgnoreCase))
        {
            return current == "BANK_CONFIRMED" ? current : "BANK_ACCEPTED";
        }
        return current;
    }

    public static FnbIso20022AckRecord? ToRecord(BankAckEntity? row)
    {
        if (row is null) return null;
        var meta = Deserialise<AckMetadata>(row.MetadataJson) ?? new AckMetadata();
        return new FnbIso20022AckRecord
        {
            MessageType = row.MessageType ?? string.Empty,
            GroupStatus = row.AckStatus,
            TransactionStatus = meta.TransactionStatus,
            StatusReason = meta.StatusReason ?? row.ReasonDescription,
            Source = meta.Source ?? row.CreatedBy ?? string.Empty,
            Iso20022Xml = meta.Iso20022Xml,
            ReceivedAtUtc = row.AckAt,
        };
    }

    public static Guid? TryParseUetr(string uetr) =>
        Guid.TryParse(uetr, out var g) ? g : null;

    /// <summary>Returns "pain.002", "pacs.002", or null when unrecognised.</summary>
    public static string? Family(string messageType)
    {
        if (messageType.Contains("pain.002", StringComparison.OrdinalIgnoreCase)
            || messageType.Equals("PAIN002", StringComparison.OrdinalIgnoreCase))
        {
            return "pain.002";
        }
        if (messageType.Contains("pacs.002", StringComparison.OrdinalIgnoreCase)
            || messageType.Equals("PACS002", StringComparison.OrdinalIgnoreCase))
        {
            return "pacs.002";
        }
        return null;
    }

    private static string? Normalise(string? uetr)
    {
        var trimmed = uetr?.Trim();
        return string.IsNullOrEmpty(trimmed) ? null : trimmed;
    }

    private static string? Truncate(string? value, int max) =>
        value is not null && value.Length > max ? value[..max] : value;

    private static string? Sha256(string? payload)
    {
        if (string.IsNullOrEmpty(payload)) return null;
        return Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();
    }

    private static PaymentMetadata ReadMetadata(PaymentEntity payment) =>
        Deserialise<PaymentMetadata>(payment.MetadataJson) ?? new PaymentMetadata();

    private static void WriteMetadata(PaymentEntity payment, PaymentMetadata meta) =>
        payment.MetadataJson = JsonSerializer.Serialize(meta);

    private static T? Deserialise<T>(string? json) where T : class
    {
        if (string.IsNullOrWhiteSpace(json)) return null;
        try { return JsonSerializer.Deserialize<T>(json); }
        catch (JsonException) { return null; }
    }

    private sealed class PaymentMetadata
    {
        public string? Uetr { get; set; }
        public string? RunbookId { get; set; }
        public string? FnbPaymentId { get; set; }
        public string? ReservationId { get; set; }
        public string Channel { get; set; } = FnbIso20022LedgerAckStore.Channel;
    }

    private sealed class AckMetadata
    {
        public string? Source { get; set; }
        public string? TransactionStatus { get; set; }
        public string? StatusReason { get; set; }
        public string? Iso20022Xml { get; set; }
    }
}
