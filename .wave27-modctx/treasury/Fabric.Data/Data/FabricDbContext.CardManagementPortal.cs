using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── CardManagementPortal domain (migrated from CardManagementPortal.Module's private "cardmgmt" schema) ──
        public DbSet<CardSettingsEntity> CardSettings { get; set; }
        public DbSet<NotificationPreferencesEntity> NotificationPreferences { get; set; }
        public DbSet<CardManagementPortalDisputeEntity> CardManagementPortalDisputes { get; set; }
    }
}
