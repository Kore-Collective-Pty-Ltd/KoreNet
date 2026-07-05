using Microsoft.EntityFrameworkCore;
using PaymentFinality.Module.Entities;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Database context for Payment Finality module.
    /// Uses Azure PostgreSQL for production deployments.
    /// </summary>
    public class PaymentFinalityDbContext : DbContext
    {
        public PaymentFinalityDbContext(DbContextOptions<PaymentFinalityDbContext> options)
            : base(options)
        {
        }

        /// <summary>Payment finality records</summary>
        public DbSet<PaymentFinalityEntity> PaymentFinalities { get; set; } = null!;

        /// <summary>Payment finality state transitions (immutable audit trail)</summary>
        public DbSet<PaymentFinalityTransitionEntity> PaymentFinalityTransitions { get; set; } = null!;

        /// <summary>Booking instructions for explicit treasury booking</summary>
        public DbSet<BookingInstructionEntity> BookingInstructions { get; set; } = null!;

        /// <summary>Reconciliation records for continuous balance verification</summary>
        public DbSet<ReconciliationRecordEntity> ReconciliationRecords { get; set; } = null!;

        /// <summary>Sentinel alerts for settlement and posting monitoring</summary>
        public DbSet<SentinelAlertEntity> SentinelAlerts { get; set; } = null!;

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            // Configure schema
            modelBuilder.HasDefaultSchema("finality");

            // PaymentFinalityEntity configuration
            modelBuilder.Entity<PaymentFinalityEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.KoreId).IsUnique();
                entity.HasIndex(e => e.UETR);
                entity.HasIndex(e => e.CurrentState);
                entity.HasIndex(e => e.EconomicallyFinal);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.Rail, e.CurrentState });

                entity.Property(e => e.Amount).HasPrecision(38, 4);
                entity.Property(e => e.MetadataJson).HasColumnType("jsonb");
            });

            // PaymentFinalityTransitionEntity configuration
            modelBuilder.Entity<PaymentFinalityTransitionEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentFinalityId);
                entity.HasIndex(e => e.TransitionedAt);
                entity.HasIndex(e => e.ToState);
                entity.HasIndex(e => e.CorrelationId);

                entity.Property(e => e.EvidenceJson).HasColumnType("jsonb");

                entity.HasOne(e => e.PaymentFinality)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentFinalityId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // BookingInstructionEntity configuration
            modelBuilder.Entity<BookingInstructionEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentFinalityId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.CreatedAt);

                entity.Property(e => e.Amount).HasPrecision(38, 4);
                entity.Property(e => e.MetadataJson).HasColumnType("jsonb");

                entity.HasOne(e => e.PaymentFinality)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentFinalityId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // ReconciliationRecordEntity configuration
            modelBuilder.Entity<ReconciliationRecordEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentFinalityId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.ReconciliationType);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => e.HasMismatch);

                entity.Property(e => e.NostroBalance).HasPrecision(38, 4);
                entity.Property(e => e.GLBalance).HasPrecision(38, 4);
                entity.Property(e => e.SubledgerBalance).HasPrecision(38, 4);
                entity.Property(e => e.SubledgerSum).HasPrecision(38, 4);
                entity.Property(e => e.NostroGLDifference).HasPrecision(38, 4);
                entity.Property(e => e.GLSubledgerDifference).HasPrecision(38, 4);
                entity.Property(e => e.MetadataJson).HasColumnType("jsonb");

                entity.HasOne(e => e.PaymentFinality)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentFinalityId)
                    .OnDelete(DeleteBehavior.Cascade);
            });

            // SentinelAlertEntity configuration
            modelBuilder.Entity<SentinelAlertEntity>(entity =>
            {
                entity.HasKey(e => e.Id);
                entity.HasIndex(e => e.PaymentFinalityId);
                entity.HasIndex(e => e.KoreId);
                entity.HasIndex(e => e.SentinelType);
                entity.HasIndex(e => e.AlertType);
                entity.HasIndex(e => e.Status);
                entity.HasIndex(e => e.EscalationLevel);
                entity.HasIndex(e => e.CreatedAt);

                entity.Property(e => e.MetadataJson).HasColumnType("jsonb");

                entity.HasOne(e => e.PaymentFinality)
                    .WithMany()
                    .HasForeignKey(e => e.PaymentFinalityId)
                    .OnDelete(DeleteBehavior.Cascade);
            });
        }
    }
}
