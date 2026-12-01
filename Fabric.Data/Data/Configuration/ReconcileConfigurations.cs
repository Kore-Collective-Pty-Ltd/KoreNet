using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// KoreReconcile schema — migrated from ReconcileDbContext.OnModelCreating into the
/// shared Fabric store. Tables/columns/indexes come from the entities' attributes;
/// this file carries the fluent-only pieces: UTC defaults, relationship delete
/// behavior and the corridor-configuration seed data.
///
/// SQL Server note: the five optional FK relationships that PostgreSQL mapped as
/// ON DELETE SET NULL are configured as ClientSetNull (database NO ACTION). Literal
/// SetNull would produce multiple cascade paths (transaction→evidence→incident,
/// transaction→leg→evidence, transaction→guard→guard) that SQL Server rejects with
/// error 1785; EF still nulls tracked dependents so application semantics hold.
/// </summary>
public class ReconcileTransactionEntityConfiguration : IEntityTypeConfiguration<ReconcileTransactionEntity>
{
    public void Configure(EntityTypeBuilder<ReconcileTransactionEntity> entity)
    {
        entity.Property(e => e.State).HasDefaultValue("NEW");
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");
        entity.Property(e => e.StateEnteredAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

        entity.HasMany(e => e.Legs)
            .WithOne(l => l.Transaction)
            .HasForeignKey(l => l.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
        entity.HasMany(e => e.Evidence)
            .WithOne(ev => ev.Transaction)
            .HasForeignKey(ev => ev.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
        entity.HasMany(e => e.PollRuns)
            .WithOne(pr => pr.Transaction)
            .HasForeignKey(pr => pr.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
        entity.HasMany(e => e.Incidents)
            .WithOne(i => i.Transaction)
            .HasForeignKey(i => i.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class ReconcileLegEntityConfiguration : IEntityTypeConfiguration<ReconcileLegEntity>
{
    public void Configure(EntityTypeBuilder<ReconcileLegEntity> entity)
    {
        entity.Property(e => e.Status).HasDefaultValue("PENDING");
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

        entity.HasMany(e => e.Evidence)
            .WithOne(ev => ev.Leg)
            .HasForeignKey(ev => ev.LegId)
            .OnDelete(DeleteBehavior.ClientSetNull);
    }
}

public class ReconcileEvidenceEntityConfiguration : IEntityTypeConfiguration<ReconcileEvidenceEntity>
{
    public void Configure(EntityTypeBuilder<ReconcileEvidenceEntity> entity)
    {
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");
    }
}

public class ReconcilePollRunEntityConfiguration : IEntityTypeConfiguration<ReconcilePollRunEntity>
{
    public void Configure(EntityTypeBuilder<ReconcilePollRunEntity> entity)
    {
        entity.Property(e => e.Outcome).HasDefaultValue("PENDING");
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

        entity.HasMany(e => e.Evidence)
            .WithOne(ev => ev.PollRun)
            .HasForeignKey(ev => ev.PollRunId)
            .OnDelete(DeleteBehavior.ClientSetNull);
    }
}

public class ReconcileIncidentEntityConfiguration : IEntityTypeConfiguration<ReconcileIncidentEntity>
{
    public void Configure(EntityTypeBuilder<ReconcileIncidentEntity> entity)
    {
        entity.Property(e => e.Severity).HasDefaultValue("MEDIUM");
        entity.Property(e => e.Status).HasDefaultValue("OPEN");
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

        entity.HasMany(e => e.History)
            .WithOne(h => h.Incident)
            .HasForeignKey(h => h.IncidentId)
            .OnDelete(DeleteBehavior.Cascade);
        entity.HasOne(e => e.TriggeredByEvidence)
            .WithMany()
            .HasForeignKey(e => e.TriggeredByEvidenceId)
            .OnDelete(DeleteBehavior.ClientSetNull);
        entity.HasOne(e => e.ResolutionEvidence)
            .WithMany()
            .HasForeignKey(e => e.ResolutionEvidenceId)
            .OnDelete(DeleteBehavior.ClientSetNull);
    }
}

public class ReconcileIncidentHistoryEntityConfiguration : IEntityTypeConfiguration<ReconcileIncidentHistoryEntity>
{
    public void Configure(EntityTypeBuilder<ReconcileIncidentHistoryEntity> entity)
    {
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");
    }
}

public class ReconcileDuplicateGuardEntityConfiguration : IEntityTypeConfiguration<DuplicateGuardEntity>
{
    public void Configure(EntityTypeBuilder<DuplicateGuardEntity> entity)
    {
        entity.Property(e => e.Status).HasDefaultValue("ACTIVE");
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

        entity.HasOne(e => e.Transaction)
            .WithMany()
            .HasForeignKey(e => e.TransactionId)
            .OnDelete(DeleteBehavior.Cascade);
        entity.HasOne(e => e.PriorTransaction)
            .WithMany()
            .HasForeignKey(e => e.PriorTransactionId)
            .OnDelete(DeleteBehavior.ClientSetNull);
    }
}

public class ReconcileCorridorConfigurationEntityConfiguration : IEntityTypeConfiguration<CorridorConfigurationEntity>
{
    public void Configure(EntityTypeBuilder<CorridorConfigurationEntity> entity)
    {
        entity.Property(e => e.SlaAckToDebitMinutes).HasDefaultValue(120);
        entity.Property(e => e.SlaDebitToInboundMinutes).HasDefaultValue(360);
        entity.Property(e => e.SlaInboundToCreditMinutes).HasDefaultValue(120);
        entity.Property(e => e.SlaTotalMaxMinutes).HasDefaultValue(1440);
        entity.Property(e => e.SlaHighSeverityEscalationMinutes).HasDefaultValue(1440);
        entity.Property(e => e.PollIntervalSeconds).HasDefaultValue(300);
        entity.Property(e => e.MaxPollAttempts).HasDefaultValue(100);
        entity.Property(e => e.RetryDelaySeconds).HasDefaultValue(60);
        entity.Property(e => e.MaxRetryAttempts).HasDefaultValue(3);
        entity.Property(e => e.CircuitBreakerThreshold).HasDefaultValue(5);
        entity.Property(e => e.CircuitBreakerTimeoutSeconds).HasDefaultValue(300);
        entity.Property(e => e.IsActive).HasDefaultValue(true);
        entity.Property(e => e.Priority).HasDefaultValue(100);
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

        var now = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc);

        entity.HasData(
                new CorridorConfigurationEntity
                {
                    Id = 1,
                    CorridorCode = "DEFAULT",
                    CorridorName = "Default Corridor",
                    Description = "Default configuration for all corridors",
                    SlaAckToDebitMinutes = 120,
                    SlaDebitToInboundMinutes = 360,
                    SlaInboundToCreditMinutes = 120,
                    SlaTotalMaxMinutes = 1440,
                    SlaHighSeverityEscalationMinutes = 1440,
                    PollIntervalSeconds = 300,
                    MaxPollAttempts = 100,
                    RetryDelaySeconds = 60,
                    MaxRetryAttempts = 3,
                    CircuitBreakerThreshold = 5,
                    CircuitBreakerTimeoutSeconds = 300,
                    IsActive = true,
                    Priority = 1000,
                    CreatedAt = now,
                    CreatedBy = "SYSTEM"
                },
                new CorridorConfigurationEntity
                {
                    Id = 2,
                    CorridorCode = "ABN-AMRO-EUR",
                    CorridorName = "ABN AMRO EUR Corridor",
                    Description = "ABN AMRO Bank EUR corridor configuration",
                    SenderBankCode = "ABNANL2A",
                    SenderBankName = "ABN AMRO Bank N.V.",
                    Currency = "EUR",
                    CountryCode = "NL",
                    Region = "EUROPE",
                    SlaAckToDebitMinutes = 90,
                    SlaDebitToInboundMinutes = 240,
                    SlaInboundToCreditMinutes = 90,
                    SlaTotalMaxMinutes = 720,
                    SlaHighSeverityEscalationMinutes = 720,
                    UseBusinessHours = true,
                    BusinessHoursStart = new TimeOnly(8, 0),
                    BusinessHoursEnd = new TimeOnly(18, 0),
                    BusinessHoursTimezone = "Europe/Amsterdam",
                    ExcludeWeekends = true,
                    PollIntervalSeconds = 180,
                    MaxPollAttempts = 150,
                    RetryDelaySeconds = 30,
                    MaxRetryAttempts = 5,
                    CircuitBreakerThreshold = 3,
                    CircuitBreakerTimeoutSeconds = 180,
                    AutoEscalate = true,
                    AutoCloseOnSettlement = true,
                    DuplicateDetectionEnabled = true,
                    DuplicateGuardExpiryHours = 168,
                    IsActive = true,
                    Priority = 100,
                    CreatedAt = now,
                    CreatedBy = "SYSTEM"
                },
                new CorridorConfigurationEntity
                {
                    Id = 3,
                    CorridorCode = "RABOBANK-EUR",
                    CorridorName = "Rabobank EUR Corridor",
                    Description = "Rabobank EUR corridor configuration",
                    SenderBankCode = "RABONL2U",
                    SenderBankName = "Coöperatieve Rabobank U.A.",
                    Currency = "EUR",
                    CountryCode = "NL",
                    Region = "EUROPE",
                    SlaAckToDebitMinutes = 90,
                    SlaDebitToInboundMinutes = 240,
                    SlaInboundToCreditMinutes = 90,
                    SlaTotalMaxMinutes = 720,
                    SlaHighSeverityEscalationMinutes = 720,
                    UseBusinessHours = true,
                    BusinessHoursStart = new TimeOnly(8, 0),
                    BusinessHoursEnd = new TimeOnly(18, 0),
                    BusinessHoursTimezone = "Europe/Amsterdam",
                    ExcludeWeekends = true,
                    PollIntervalSeconds = 180,
                    MaxPollAttempts = 150,
                    RetryDelaySeconds = 30,
                    MaxRetryAttempts = 5,
                    CircuitBreakerThreshold = 3,
                    CircuitBreakerTimeoutSeconds = 180,
                    AutoEscalate = true,
                    AutoCloseOnSettlement = true,
                    DuplicateDetectionEnabled = true,
                    DuplicateGuardExpiryHours = 168,
                    IsActive = true,
                    Priority = 100,
                    CreatedAt = now,
                    CreatedBy = "SYSTEM"
                },
                new CorridorConfigurationEntity
                {
                    Id = 4,
                    CorridorCode = "MALTA-EUR",
                    CorridorName = "Malta EUR Corridor",
                    Description = "Malta EUR corridor configuration",
                    Currency = "EUR",
                    CountryCode = "MT",
                    Region = "EUROPE",
                    SlaAckToDebitMinutes = 120,
                    SlaDebitToInboundMinutes = 360,
                    SlaInboundToCreditMinutes = 120,
                    SlaTotalMaxMinutes = 1440,
                    SlaHighSeverityEscalationMinutes = 1440,
                    UseBusinessHours = true,
                    BusinessHoursStart = new TimeOnly(8, 0),
                    BusinessHoursEnd = new TimeOnly(17, 0),
                    BusinessHoursTimezone = "Europe/Malta",
                    ExcludeWeekends = true,
                    PollIntervalSeconds = 300,
                    MaxPollAttempts = 100,
                    RetryDelaySeconds = 60,
                    MaxRetryAttempts = 3,
                    CircuitBreakerThreshold = 5,
                    CircuitBreakerTimeoutSeconds = 300,
                    AutoEscalate = true,
                    AutoCloseOnSettlement = true,
                    DuplicateDetectionEnabled = true,
                    DuplicateGuardExpiryHours = 168,
                    IsActive = true,
                    Priority = 100,
                    CreatedAt = now,
                    CreatedBy = "SYSTEM"
                },
                new CorridorConfigurationEntity
                {
                    Id = 5,
                    CorridorCode = "SOUTH-AFRICA-ZAR",
                    CorridorName = "South Africa ZAR Corridor",
                    Description = "South Africa ZAR corridor configuration",
                    Currency = "ZAR",
                    CountryCode = "ZA",
                    Region = "AFRICA",
                    SlaAckToDebitMinutes = 180,
                    SlaDebitToInboundMinutes = 480,
                    SlaInboundToCreditMinutes = 180,
                    SlaTotalMaxMinutes = 1440,
                    SlaHighSeverityEscalationMinutes = 1440,
                    UseBusinessHours = true,
                    BusinessHoursStart = new TimeOnly(8, 0),
                    BusinessHoursEnd = new TimeOnly(17, 0),
                    BusinessHoursTimezone = "Africa/Johannesburg",
                    ExcludeWeekends = true,
                    PollIntervalSeconds = 300,
                    MaxPollAttempts = 100,
                    RetryDelaySeconds = 60,
                    MaxRetryAttempts = 3,
                    CircuitBreakerThreshold = 5,
                    CircuitBreakerTimeoutSeconds = 300,
                    AutoEscalate = true,
                    AutoCloseOnSettlement = true,
                    DuplicateDetectionEnabled = true,
                    DuplicateGuardExpiryHours = 168,
                    IsActive = true,
                    Priority = 100,
                    CreatedAt = now,
                    CreatedBy = "SYSTEM"
                },
                new CorridorConfigurationEntity
                {
                    Id = 6,
                    CorridorCode = "UAE-AED",
                    CorridorName = "UAE AED Corridor",
                    Description = "UAE AED corridor configuration",
                    Currency = "AED",
                    CountryCode = "AE",
                    Region = "MIDDLE_EAST",
                    SlaAckToDebitMinutes = 120,
                    SlaDebitToInboundMinutes = 360,
                    SlaInboundToCreditMinutes = 120,
                    SlaTotalMaxMinutes = 1440,
                    SlaHighSeverityEscalationMinutes = 1440,
                    UseBusinessHours = true,
                    BusinessHoursStart = new TimeOnly(8, 0),
                    BusinessHoursEnd = new TimeOnly(17, 0),
                    BusinessHoursTimezone = "Asia/Dubai",
                    ExcludeWeekends = false,
                    PollIntervalSeconds = 300,
                    MaxPollAttempts = 100,
                    RetryDelaySeconds = 60,
                    MaxRetryAttempts = 3,
                    CircuitBreakerThreshold = 5,
                    CircuitBreakerTimeoutSeconds = 300,
                    AutoEscalate = true,
                    AutoCloseOnSettlement = true,
                    DuplicateDetectionEnabled = true,
                    DuplicateGuardExpiryHours = 168,
                    IsActive = true,
                    Priority = 100,
                    CreatedAt = now,
                    CreatedBy = "SYSTEM"
                }
        );
    }
}
