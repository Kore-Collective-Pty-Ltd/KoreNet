using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── QUEST domain — training attestation projection ────────────────────
        public DbSet<QuestTrainingAttestationEntity> QuestTrainingAttestations { get; set; }
    }
}
