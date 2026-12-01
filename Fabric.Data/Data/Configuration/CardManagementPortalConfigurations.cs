using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>CardManagementPortal schema — migrated from CardManagementPortal.Module's private "cardmgmt" schema into the shared Fabric store.</summary>
public class CardSettingsEntityConfiguration : IEntityTypeConfiguration<CardSettingsEntity>
{
    public void Configure(EntityTypeBuilder<CardSettingsEntity> entity)
    {
        entity.ToTable("card_settings", "cardmgmt");
        entity.HasKey(e => e.CardId);
        entity.Property(e => e.CardId).ValueGeneratedNever();
        entity.Property(e => e.DailySpendLimit).HasPrecision(38, 18);
        entity.Property(e => e.DailyAtmLimit).HasPrecision(38, 18);
        entity.Property(e => e.SingleTransactionLimit).HasPrecision(38, 18);
        entity.Property(e => e.OnlineTransactionLimit).HasPrecision(38, 18);
        entity.Property(e => e.AutoPayAmount).HasPrecision(38, 18);
    }
}

public class NotificationPreferencesEntityConfiguration : IEntityTypeConfiguration<NotificationPreferencesEntity>
{
    public void Configure(EntityTypeBuilder<NotificationPreferencesEntity> entity)
    {
        entity.ToTable("notification_preferences", "cardmgmt");
        entity.HasKey(e => e.UserId);
        entity.Property(e => e.UserId).ValueGeneratedNever();
        entity.Property(e => e.TransactionAlertThreshold).HasPrecision(38, 18);
    }
}

public class CardManagementPortalDisputeEntityConfiguration : IEntityTypeConfiguration<CardManagementPortalDisputeEntity>
{
    public void Configure(EntityTypeBuilder<CardManagementPortalDisputeEntity> entity)
    {
        entity.ToTable("disputes", "cardmgmt");
        entity.HasKey(e => e.DisputeId);
        entity.Property(e => e.DisputeId).ValueGeneratedNever();
        entity.Property(e => e.Amount).HasPrecision(38, 18);
        entity.HasIndex(e => e.CardId);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.CreatedAt);
    }
}
