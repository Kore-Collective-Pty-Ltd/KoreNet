using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data.Models;

namespace CardManagementPortal.Module.Data;

/// <summary>
/// EF Core persistence context for the Card Management Portal module. Replaces the
/// previous in-memory ConcurrentDictionary stores so card settings, notification
/// preferences and disputes survive process restarts.
/// </summary>
public class CardManagementPortalDbContext : DbContext
{
    public CardManagementPortalDbContext(DbContextOptions<CardManagementPortalDbContext> options) : base(options) { }

    public DbSet<CardSettingsEntity> CardSettings { get; set; } = null!;
    public DbSet<NotificationPreferencesEntity> NotificationPreferences { get; set; } = null!;
    public DbSet<CardManagementPortalDisputeEntity> Disputes { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.HasDefaultSchema("cardmgmt");

        modelBuilder.Entity<CardSettingsEntity>(entity =>
        {
            entity.ToTable("card_settings");
            entity.HasKey(e => e.CardId);
            entity.Property(e => e.CardId).ValueGeneratedNever();
            entity.Property(e => e.DailySpendLimit).HasPrecision(38, 18);
            entity.Property(e => e.DailyAtmLimit).HasPrecision(38, 18);
            entity.Property(e => e.SingleTransactionLimit).HasPrecision(38, 18);
            entity.Property(e => e.OnlineTransactionLimit).HasPrecision(38, 18);
            entity.Property(e => e.AutoPayAmount).HasPrecision(38, 18);
        });

        modelBuilder.Entity<NotificationPreferencesEntity>(entity =>
        {
            entity.ToTable("notification_preferences");
            entity.HasKey(e => e.UserId);
            entity.Property(e => e.UserId).ValueGeneratedNever();
            entity.Property(e => e.TransactionAlertThreshold).HasPrecision(38, 18);
        });

        modelBuilder.Entity<CardManagementPortalDisputeEntity>(entity =>
        {
            entity.ToTable("disputes");
            entity.HasKey(e => e.DisputeId);
            entity.Property(e => e.DisputeId).ValueGeneratedNever();
            entity.Property(e => e.Amount).HasPrecision(38, 18);
            entity.HasIndex(e => e.CardId);
            entity.HasIndex(e => e.TransactionId);
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.CreatedAt);
        });
    }
}
