using Microsoft.EntityFrameworkCore;

namespace KoreCardOrchestrator.Module.Data;

/// <summary>
/// EF Core DbContext for KoreCardOrchestrator module
/// Provides persistent storage for cards and transactions using Azure PostgreSQL
/// </summary>
public class CardOrchestratorDbContext : DbContext
{
    public CardOrchestratorDbContext(DbContextOptions<CardOrchestratorDbContext> options)
        : base(options)
    {
    }

    public DbSet<CardEntity> Cards { get; set; } = null!;
    public DbSet<CardTransactionEntity> CardTransactions { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        // Card entity configuration
        modelBuilder.Entity<CardEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            
            // Indexes for common queries
            entity.HasIndex(e => e.UserId).HasDatabaseName("ix_cards_user_id");
            entity.HasIndex(e => e.Status).HasDatabaseName("ix_cards_status");
            entity.HasIndex(e => e.CardType).HasDatabaseName("ix_cards_card_type");
            entity.HasIndex(e => new { e.UserId, e.Status }).HasDatabaseName("ix_cards_user_status");
            
            // JSONB column for metadata
            entity.Property(e => e.MetadataJson)
                .HasColumnType("jsonb")
                .HasDefaultValue("{}");
        });

        // Card transaction entity configuration
        modelBuilder.Entity<CardTransactionEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            
            // Indexes for common queries
            entity.HasIndex(e => e.CardId).HasDatabaseName("ix_card_transactions_card_id");
            entity.HasIndex(e => e.Timestamp).HasDatabaseName("ix_card_transactions_timestamp");
            entity.HasIndex(e => e.Status).HasDatabaseName("ix_card_transactions_status");
            entity.HasIndex(e => new { e.CardId, e.Timestamp }).HasDatabaseName("ix_card_transactions_card_timestamp");
            
            // Foreign key relationship
            entity.HasOne(e => e.Card)
                .WithMany()
                .HasForeignKey(e => e.CardId)
                .OnDelete(DeleteBehavior.Cascade);
        });
    }
}
