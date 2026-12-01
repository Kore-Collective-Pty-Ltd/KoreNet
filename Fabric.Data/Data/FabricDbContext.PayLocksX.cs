using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── PayLocksX domain — payment locks, approvals, disputes, audit ──────
        public DbSet<PayLockXLockEntity> PayLockXLocks { get; set; }
        public DbSet<PayLockXApprovalEntity> PayLockXApprovals { get; set; }
        public DbSet<PayLockXDisputeEntity> PayLockXDisputes { get; set; }
        public DbSet<PayLockXAuditEventEntity> PayLockXAuditEvents { get; set; }
    }
}
