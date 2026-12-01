using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// KoreCardOrchestrator schema — migrated from
/// <c>KoreCardOrchestrator.Module.Data.CardOrchestratorDbContext.OnModelCreating</c>
/// (Postgres) into the shared Fabric store. Postgres <c>jsonb</c> columns are
/// mapped to <c>nvarchar(max)</c>; original snake_case column and index names
/// are preserved.
/// </summary>
public class CardOrchestratorCardEntityConfiguration : IEntityTypeConfiguration<CardOrchestratorCardEntity>
{
    public void Configure(EntityTypeBuilder<CardOrchestratorCardEntity> entity)
    {
        entity.ToTable("cards", "korecard");
        entity.HasKey(e => e.Id);

        entity.Property(e => e.Id).HasColumnName("id").ValueGeneratedNever();
        entity.Property(e => e.UserId).HasColumnName("user_id").HasMaxLength(100);
        entity.Property(e => e.MaskedPan).HasColumnName("masked_pan").HasMaxLength(50);
        entity.Property(e => e.CardType).HasColumnName("card_type").HasMaxLength(50);
        entity.Property(e => e.Status).HasColumnName("status").HasMaxLength(50);
        entity.Property(e => e.Currency).HasColumnName("currency").HasMaxLength(10);
        entity.Property(e => e.IssuedAt).HasColumnName("issued_at");
        entity.Property(e => e.ExpiresAt).HasColumnName("expires_at");
        entity.Property(e => e.DailyLimit).HasColumnName("daily_limit").HasColumnType("decimal(18,2)");
        entity.Property(e => e.MonthlyLimit).HasColumnName("monthly_limit").HasColumnType("decimal(18,2)");
        entity.Property(e => e.TransactionLimit).HasColumnName("transaction_limit").HasColumnType("decimal(18,2)");
        entity.Property(e => e.MaxTransactionsPerDay).HasColumnName("max_transactions_per_day");
        entity.Property(e => e.OnlineEnabled).HasColumnName("online_enabled");
        entity.Property(e => e.InternationalEnabled).HasColumnName("international_enabled");
        entity.Property(e => e.ContactlessEnabled).HasColumnName("contactless_enabled");
        // jsonb -> nvarchar(max); Postgres default '{}' preserved.
        entity.Property(e => e.MetadataJson)
            .HasColumnName("metadata")
            .HasColumnType("nvarchar(max)")
            .HasDefaultValue("{}");
        entity.Property(e => e.CreatedAt).HasColumnName("created_at");
        entity.Property(e => e.UpdatedAt).HasColumnName("updated_at");

        // Indexes for common queries (names preserved from the Postgres schema)
        entity.HasIndex(e => e.UserId).HasDatabaseName("ix_cards_user_id");
        entity.HasIndex(e => e.Status).HasDatabaseName("ix_cards_status");
        entity.HasIndex(e => e.CardType).HasDatabaseName("ix_cards_card_type");
        entity.HasIndex(e => new { e.UserId, e.Status }).HasDatabaseName("ix_cards_user_status");
    }
}

public class CardOrchestratorCardTransactionEntityConfiguration : IEntityTypeConfiguration<CardOrchestratorCardTransactionEntity>
{
    public void Configure(EntityTypeBuilder<CardOrchestratorCardTransactionEntity> entity)
    {
        entity.ToTable("card_transactions", "korecard");
        entity.HasKey(e => e.Id);

        entity.Property(e => e.Id).HasColumnName("id").ValueGeneratedNever();
        // No HasMaxLength: SQL Server requires FK referencing/referenced columns
        // to share type, length and scale - cards.id is the EF key default
        // nvarchar(450), and an explicit nvarchar(100) here makes CREATE TABLE
        // fail outright (PostgreSQL never enforced this, which is why the
        // module-private schema carried the mismatch unnoticed). Leaving the
        // length unset lets EF size the FK column to the principal key.
        entity.Property(e => e.CardId).HasColumnName("card_id");
        entity.Property(e => e.Timestamp).HasColumnName("timestamp");
        entity.Property(e => e.TransactionType).HasColumnName("transaction_type").HasMaxLength(50);
        entity.Property(e => e.Amount).HasColumnName("amount").HasColumnType("decimal(18,2)");
        entity.Property(e => e.Currency).HasColumnName("currency").HasMaxLength(10);
        entity.Property(e => e.MerchantName).HasColumnName("merchant_name").HasMaxLength(200);
        entity.Property(e => e.Status).HasColumnName("status").HasMaxLength(50);
        entity.Property(e => e.AuthCode).HasColumnName("auth_code").HasMaxLength(50);
        entity.Property(e => e.DeclineReason).HasColumnName("decline_reason").HasMaxLength(500);
        entity.Property(e => e.CreatedAt).HasColumnName("created_at");

        // Indexes for common queries (names preserved from the Postgres schema)
        entity.HasIndex(e => e.CardId).HasDatabaseName("ix_card_transactions_card_id");
        entity.HasIndex(e => e.Timestamp).HasDatabaseName("ix_card_transactions_timestamp");
        entity.HasIndex(e => e.Status).HasDatabaseName("ix_card_transactions_status");
        entity.HasIndex(e => new { e.CardId, e.Timestamp }).HasDatabaseName("ix_card_transactions_card_timestamp");

        // Foreign key relationship
        entity.HasOne(e => e.Card)
            .WithMany()
            .HasForeignKey(e => e.CardId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}
