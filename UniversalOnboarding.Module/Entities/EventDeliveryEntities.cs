using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Delivery journal (§51/§57): one row per transport attempt against a
/// lifecycle outbox event. The outbox row records status; this journal records
/// WHERE it went (topic/destination + broker message id) and any failure —
/// the audit-grade proof of egress.
/// </summary>
[Table("event_deliveries", Schema = "audit")]
public class EventDeliveryEntity
{
    [Key]
    [Column("delivery_id")]
    public Guid DeliveryId { get; set; } = Guid.NewGuid();

    /// <summary>Outbox row this delivery belongs to (audit.lifecycle_events.id).</summary>
    [Column("event_id")]
    public long EventId { get; set; }

    [Column("attempt_no")]
    public int AttemptNo { get; set; }

    /// <summary>servicebus | journal — the transport provider used.</summary>
    [Required]
    [Column("transport")]
    [MaxLength(32)]
    public string Transport { get; set; } = string.Empty;

    /// <summary>Topic/queue or journal destination name.</summary>
    [Required]
    [Column("destination")]
    [MaxLength(256)]
    public string Destination { get; set; } = string.Empty;

    /// <summary>Broker-assigned message id (ServiceBusMessage.MessageId) or journal ref.</summary>
    [Column("message_id")]
    [MaxLength(128)]
    public string? MessageId { get; set; }

    /// <summary>SENT | JOURNALED | FAILED.</summary>
    [Required]
    [Column("outcome")]
    [MaxLength(16)]
    public string Outcome { get; set; } = string.Empty;

    [Column("error")]
    [MaxLength(1000)]
    public string? Error { get; set; }

    [Column("occurred_at")]
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

public class EventDeliveryEntityConfiguration : IEntityTypeConfiguration<EventDeliveryEntity>
{
    public void Configure(EntityTypeBuilder<EventDeliveryEntity> e)
    {
        e.HasIndex(d => new { d.EventId, d.AttemptNo });
        e.HasIndex(d => d.OccurredAt);
        e.HasIndex(d => d.Outcome);
    }
}
