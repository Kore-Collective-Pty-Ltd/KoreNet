using Microsoft.EntityFrameworkCore;
using Sentinel.Escalation.Module.Data.Entities;

namespace Sentinel.Escalation.Module.Data;

/// <summary>
/// EF Core DbContext for Sentinel Escalation Workflow.
/// Includes proper indexes for querying by KoreId, Tier, State, SlaDeadline, Bank, Currency, Materiality.
/// </summary>
public class SentinelDbContext : DbContext
{
    public SentinelDbContext(DbContextOptions<SentinelDbContext> options) : base(options)
    {
    }

    public DbSet<SentinelCaseEntity> Cases { get; set; } = null!;
    public DbSet<SentinelEscalationEventEntity> Events { get; set; } = null!;
    public DbSet<SentinelTimerEntity> Timers { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        // SentinelCase configuration
        modelBuilder.Entity<SentinelCaseEntity>(entity =>
        {
            entity.ToTable("SentinelCases");
            
            entity.HasKey(e => e.Id);
            
            // Unique index on KoreId
            entity.HasIndex(e => e.KoreId)
                .IsUnique()
                .HasDatabaseName("IX_SentinelCases_KoreId");
            
            // Index on Tier for filtering
            entity.HasIndex(e => e.CurrentTier)
                .HasDatabaseName("IX_SentinelCases_Tier");
            
            // Index on State for filtering
            entity.HasIndex(e => e.CurrentState)
                .HasDatabaseName("IX_SentinelCases_State");
            
            // Index on SlaDeadlineAtUtc for timer queries
            entity.HasIndex(e => e.SlaDeadlineAtUtc)
                .HasDatabaseName("IX_SentinelCases_SlaDeadlineAtUtc");
            
            // Index on Bank for filtering
            entity.HasIndex(e => e.Bank)
                .HasDatabaseName("IX_SentinelCases_Bank");
            
            // Index on Currency for filtering
            entity.HasIndex(e => e.Currency)
                .HasDatabaseName("IX_SentinelCases_Currency");
            
            // Index on Materiality for filtering
            entity.HasIndex(e => e.Materiality)
                .HasDatabaseName("IX_SentinelCases_Materiality");
            
            // Composite index for dashboard queries
            entity.HasIndex(e => new { e.CurrentState, e.CurrentTier, e.SlaDeadlineAtUtc })
                .HasDatabaseName("IX_SentinelCases_State_Tier_SlaDeadline");
            
            // Composite index for bank-specific queries
            entity.HasIndex(e => new { e.Bank, e.CurrentState, e.CurrentTier })
                .HasDatabaseName("IX_SentinelCases_Bank_State_Tier");
            
            // Index on CorrelationId for tracing
            entity.HasIndex(e => e.CorrelationId)
                .HasDatabaseName("IX_SentinelCases_CorrelationId");
            
            // Index on IsTerminal for filtering active cases
            entity.HasIndex(e => e.IsTerminal)
                .HasDatabaseName("IX_SentinelCases_IsTerminal");
            
            // Configure enum conversions
            entity.Property(e => e.AckStatus)
                .HasConversion<string>();
            
            entity.Property(e => e.CurrentState)
                .HasConversion<string>();
            
            entity.Property(e => e.LastResponseClassification)
                .HasConversion<string>();
            
            entity.Property(e => e.Materiality)
                .HasConversion<string>();
        });

        // SentinelEscalationEvent configuration
        modelBuilder.Entity<SentinelEscalationEventEntity>(entity =>
        {
            entity.ToTable("SentinelEscalationEvents");
            
            entity.HasKey(e => e.Id);
            
            // Index on EventId
            entity.HasIndex(e => e.EventId)
                .IsUnique()
                .HasDatabaseName("IX_SentinelEscalationEvents_EventId");
            
            // Index on KoreId for case lookup
            entity.HasIndex(e => e.KoreId)
                .HasDatabaseName("IX_SentinelEscalationEvents_KoreId");
            
            // Index on CaseId for navigation
            entity.HasIndex(e => e.CaseId)
                .HasDatabaseName("IX_SentinelEscalationEvents_CaseId");
            
            // Index on TimestampUtc for chronological queries
            entity.HasIndex(e => e.TimestampUtc)
                .HasDatabaseName("IX_SentinelEscalationEvents_TimestampUtc");
            
            // Index on CorrelationId for tracing
            entity.HasIndex(e => e.CorrelationId)
                .HasDatabaseName("IX_SentinelEscalationEvents_CorrelationId");
            
            // Index on RequestId for idempotency
            entity.HasIndex(e => e.RequestId)
                .HasDatabaseName("IX_SentinelEscalationEvents_RequestId");
            
            // Configure enum conversions
            entity.Property(e => e.ActorType)
                .HasConversion<string>();
            
            entity.Property(e => e.PreviousState)
                .HasConversion<string>();
            
            entity.Property(e => e.NewState)
                .HasConversion<string>();
            
            // Configure relationship
            entity.HasOne(e => e.Case)
                .WithMany(c => c.Events)
                .HasForeignKey(e => e.CaseId)
                .OnDelete(DeleteBehavior.Cascade);
        });

        // SentinelTimer configuration
        modelBuilder.Entity<SentinelTimerEntity>(entity =>
        {
            entity.ToTable("SentinelTimers");
            
            entity.HasKey(e => e.Id);
            
            // Index on KoreId
            entity.HasIndex(e => e.KoreId)
                .HasDatabaseName("IX_SentinelTimers_KoreId");
            
            // Index on CaseId
            entity.HasIndex(e => e.CaseId)
                .HasDatabaseName("IX_SentinelTimers_CaseId");
            
            // Index on DueAtUtc for scheduler queries
            entity.HasIndex(e => e.DueAtUtc)
                .HasDatabaseName("IX_SentinelTimers_DueAtUtc");
            
            // Composite index for pending timer queries
            entity.HasIndex(e => new { e.IsProcessed, e.IsCancelled, e.DueAtUtc })
                .HasDatabaseName("IX_SentinelTimers_Pending");
            
            // Configure relationship
            entity.HasOne(e => e.Case)
                .WithMany(c => c.Timers)
                .HasForeignKey(e => e.CaseId)
                .OnDelete(DeleteBehavior.Cascade);
        });
    }
}
