using Microsoft.EntityFrameworkCore;
using KoreReconcile.Data.Entities;

namespace KoreReconcile.Data
{
    /// <summary>
    /// Entity Framework Core DbContext for the KoreReconcile module.
    /// Manages reconciliation transactions, legs, evidence, incidents, and configuration.
    /// </summary>
    public class ReconcileDbContext : DbContext
    {
        public ReconcileDbContext(DbContextOptions<ReconcileDbContext> options)
            : base(options)
        {
        }

        public DbSet<ReconcileTransactionEntity> Transactions { get; set; } = null!;
        public DbSet<ReconcileLegEntity> Legs { get; set; } = null!;
        public DbSet<ReconcileEvidenceEntity> Evidence { get; set; } = null!;
        public DbSet<ReconcilePollRunEntity> PollRuns { get; set; } = null!;
        public DbSet<ReconcileIncidentEntity> Incidents { get; set; } = null!;
        public DbSet<ReconcileIncidentHistoryEntity> IncidentHistory { get; set; } = null!;
        public DbSet<DuplicateGuardEntity> DuplicateGuards { get; set; } = null!;
        public DbSet<CorridorConfigurationEntity> CorridorConfigurations { get; set; } = null!;

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            modelBuilder.HasDefaultSchema("reconcile");

            ConfigureReconcileTransaction(modelBuilder);
            ConfigureReconcileLeg(modelBuilder);
            ConfigureReconcileEvidence(modelBuilder);
            ConfigureReconcilePollRun(modelBuilder);
            ConfigureReconcileIncident(modelBuilder);
            ConfigureReconcileIncidentHistory(modelBuilder);
            ConfigureDuplicateGuard(modelBuilder);
            ConfigureCorridorConfiguration(modelBuilder);

            SeedCorridorConfigurations(modelBuilder);
        }

        private static void ConfigureReconcileTransaction(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<ReconcileTransactionEntity>(entity =>
            {
                entity.HasKey(e => e.Id);

                entity.Property(e => e.Uetr)
                    .IsRequired()
                    .HasMaxLength(36);

                entity.Property(e => e.IdempotencyKey)
                    .IsRequired()
                    .HasMaxLength(64);

                entity.Property(e => e.Amount)
                    .HasPrecision(18, 4);

                entity.Property(e => e.Currency)
                    .IsRequired()
                    .HasMaxLength(3);

                entity.Property(e => e.State)
                    .IsRequired()
                    .HasMaxLength(50)
                    .HasDefaultValue("NEW");

                entity.Property(e => e.CreatedAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");

                entity.Property(e => e.StateEnteredAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");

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
            });
        }

        private static void ConfigureReconcileLeg(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<ReconcileLegEntity>(entity =>
            {
                entity.HasKey(e => e.Id);

                entity.Property(e => e.LegType)
                    .IsRequired()
                    .HasMaxLength(20);

                entity.Property(e => e.BankCode)
                    .IsRequired()
                    .HasMaxLength(20);

                entity.Property(e => e.Status)
                    .IsRequired()
                    .HasMaxLength(30)
                    .HasDefaultValue("PENDING");

                entity.Property(e => e.Amount)
                    .HasPrecision(18, 4);

                entity.Property(e => e.CreatedAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");

                entity.HasMany(e => e.Evidence)
                    .WithOne(ev => ev.Leg)
                    .HasForeignKey(ev => ev.LegId)
                    .OnDelete(DeleteBehavior.ClientSetNull);
            });
        }

        private static void ConfigureReconcileEvidence(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<ReconcileEvidenceEntity>(entity =>
            {
                entity.HasKey(e => e.Id);

                entity.Property(e => e.EvidenceType)
                    .IsRequired()
                    .HasMaxLength(50);

                entity.Property(e => e.SourceType)
                    .IsRequired()
                    .HasMaxLength(50);

                entity.Property(e => e.SourceBank)
                    .IsRequired()
                    .HasMaxLength(20);

                entity.Property(e => e.ParsedAmount)
                    .HasPrecision(18, 4);

                entity.Property(e => e.ObservedAt)
                    .IsRequired();

                entity.Property(e => e.CreatedAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");
            });
        }

        private static void ConfigureReconcilePollRun(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<ReconcilePollRunEntity>(entity =>
            {
                entity.HasKey(e => e.Id);

                entity.Property(e => e.PollType)
                    .IsRequired()
                    .HasMaxLength(50);

                entity.Property(e => e.ConnectorName)
                    .IsRequired()
                    .HasMaxLength(100);

                entity.Property(e => e.Outcome)
                    .IsRequired()
                    .HasMaxLength(30)
                    .HasDefaultValue("PENDING");

                entity.Property(e => e.StartedAt)
                    .IsRequired();

                entity.Property(e => e.CreatedAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");

                entity.HasMany(e => e.Evidence)
                    .WithOne(ev => ev.PollRun)
                    .HasForeignKey(ev => ev.PollRunId)
                    .OnDelete(DeleteBehavior.ClientSetNull);
            });
        }

        private static void ConfigureReconcileIncident(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<ReconcileIncidentEntity>(entity =>
            {
                entity.HasKey(e => e.Id);

                entity.Property(e => e.IncidentId)
                    .IsRequired()
                    .HasMaxLength(50);

                entity.Property(e => e.Severity)
                    .IsRequired()
                    .HasMaxLength(20)
                    .HasDefaultValue("MEDIUM");

                entity.Property(e => e.Category)
                    .IsRequired()
                    .HasMaxLength(50);

                entity.Property(e => e.Status)
                    .IsRequired()
                    .HasMaxLength(30)
                    .HasDefaultValue("OPEN");

                entity.Property(e => e.EscalationTarget)
                    .IsRequired()
                    .HasMaxLength(30);

                entity.Property(e => e.Title)
                    .IsRequired()
                    .HasMaxLength(500);

                entity.Property(e => e.CreatedAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");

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
            });
        }

        private static void ConfigureReconcileIncidentHistory(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<ReconcileIncidentHistoryEntity>(entity =>
            {
                entity.HasKey(e => e.Id);

                entity.Property(e => e.ActionType)
                    .IsRequired()
                    .HasMaxLength(50);

                entity.Property(e => e.CreatedAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");
            });
        }

        private static void ConfigureDuplicateGuard(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<DuplicateGuardEntity>(entity =>
            {
                entity.HasKey(e => e.Id);

                entity.Property(e => e.IdempotencyKey)
                    .IsRequired()
                    .HasMaxLength(64);

                entity.Property(e => e.Uetr)
                    .IsRequired()
                    .HasMaxLength(36);

                entity.Property(e => e.Amount)
                    .HasPrecision(18, 4);

                entity.Property(e => e.Currency)
                    .IsRequired()
                    .HasMaxLength(3);

                entity.Property(e => e.BeneficiaryKey)
                    .IsRequired()
                    .HasMaxLength(255);

                entity.Property(e => e.Status)
                    .IsRequired()
                    .HasMaxLength(30)
                    .HasDefaultValue("ACTIVE");

                entity.Property(e => e.CreatedAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");

                entity.HasOne(e => e.Transaction)
                    .WithMany()
                    .HasForeignKey(e => e.TransactionId)
                    .OnDelete(DeleteBehavior.Cascade);

                entity.HasOne(e => e.PriorTransaction)
                    .WithMany()
                    .HasForeignKey(e => e.PriorTransactionId)
                    .OnDelete(DeleteBehavior.ClientSetNull);
            });
        }

        private static void ConfigureCorridorConfiguration(ModelBuilder modelBuilder)
        {
            modelBuilder.Entity<CorridorConfigurationEntity>(entity =>
            {
                entity.HasKey(e => e.Id);

                entity.Property(e => e.CorridorCode)
                    .IsRequired()
                    .HasMaxLength(50);

                entity.Property(e => e.CorridorName)
                    .IsRequired()
                    .HasMaxLength(255);

                entity.Property(e => e.SlaAckToDebitMinutes)
                    .HasDefaultValue(120);

                entity.Property(e => e.SlaDebitToInboundMinutes)
                    .HasDefaultValue(360);

                entity.Property(e => e.SlaInboundToCreditMinutes)
                    .HasDefaultValue(120);

                entity.Property(e => e.SlaTotalMaxMinutes)
                    .HasDefaultValue(1440);

                entity.Property(e => e.SlaHighSeverityEscalationMinutes)
                    .HasDefaultValue(1440);

                entity.Property(e => e.PollIntervalSeconds)
                    .HasDefaultValue(300);

                entity.Property(e => e.MaxPollAttempts)
                    .HasDefaultValue(100);

                entity.Property(e => e.RetryDelaySeconds)
                    .HasDefaultValue(60);

                entity.Property(e => e.MaxRetryAttempts)
                    .HasDefaultValue(3);

                entity.Property(e => e.CircuitBreakerThreshold)
                    .HasDefaultValue(5);

                entity.Property(e => e.CircuitBreakerTimeoutSeconds)
                    .HasDefaultValue(300);

                entity.Property(e => e.IsActive)
                    .HasDefaultValue(true);

                entity.Property(e => e.Priority)
                    .HasDefaultValue(100);

                entity.Property(e => e.CreatedAt)
                    .HasDefaultValueSql("CURRENT_TIMESTAMP");
            });
        }

        private static void SeedCorridorConfigurations(ModelBuilder modelBuilder)
        {
            var now = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc);

            modelBuilder.Entity<CorridorConfigurationEntity>().HasData(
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
}
