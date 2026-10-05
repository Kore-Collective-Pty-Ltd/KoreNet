using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Configuration
{
    /// <summary>
    /// Entity Framework configuration for ForensicEventEntity.
    /// </summary>
    public class ForensicEventConfiguration(bool isSqlServer) : IEntityTypeConfiguration<ForensicEventEntity>
    {
        public void Configure(EntityTypeBuilder<ForensicEventEntity> builder)
        {
            builder.ToTable("ForensicEvents", "ledger");

            builder.HasKey(e => e.Id);

            builder.Property(e => e.Id)
                .HasDefaultValueSql((isSqlServer ? "NEWID()" : "gen_random_uuid()"));

            builder.HasIndex(e => e.EventId)
                .IsUnique();

            builder.HasIndex(e => e.EventHash)
                .IsUnique();

            builder.HasIndex(e => e.EventTimestamp);
            builder.HasIndex(e => e.EventType);
            builder.HasIndex(e => e.EventCategory);
            builder.HasIndex(e => e.EventSeverity);
            builder.HasIndex(e => e.SourceSystem);
            builder.HasIndex(e => e.ActorId);
            builder.HasIndex(e => e.TargetId);
            builder.HasIndex(e => e.CorrelationId);
            builder.HasIndex(e => e.SessionId);
            builder.HasIndex(e => e.KoreId);
            builder.HasIndex(e => e.TransactionId);
            builder.HasIndex(e => e.VaultId);
            builder.HasIndex(e => e.Uetr);
            builder.HasIndex(e => e.GenesisAnchorId);
            builder.HasIndex(e => e.CreatedAt);
            builder.HasIndex(e => e.PreviousEventHash);

            builder.Property(e => e.EventSeverity)
                .HasDefaultValue("INFO");

            builder.Property(e => e.CreatedAt)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.Property(e => e.EventTimestamp)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.HasOne(e => e.GenesisAnchor)
                .WithMany()
                .HasForeignKey(e => e.GenesisAnchorId)
                .OnDelete(DeleteBehavior.Restrict);
        }
    }
}
