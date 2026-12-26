using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// PayLocksX persistence mappings. Locks are keyed by LockId; approvals are
/// composite-keyed (LockId, ApproverAddress) so a signer can only ever hold
/// one approval slot per lock.
/// </summary>
public class PayLockXLockEntityConfiguration : IEntityTypeConfiguration<PayLockXLockEntity>
{
    public void Configure(EntityTypeBuilder<PayLockXLockEntity> entity)
    {
        entity.ToTable("PayLockXLocks", "dbo");
        entity.HasKey(e => e.LockId);
        entity.Property(e => e.Amount).HasPrecision(38, 18);
        entity.HasIndex(e => e.OwnerAddress);
        entity.HasIndex(e => e.BeneficiaryAddress);
        entity.HasIndex(e => new { e.Status, e.ExpiresAtUtc });
        entity.HasIndex(e => e.LinkedEscrowId);
    }
}

public class PayLockXApprovalEntityConfiguration : IEntityTypeConfiguration<PayLockXApprovalEntity>
{
    public void Configure(EntityTypeBuilder<PayLockXApprovalEntity> entity)
    {
        entity.ToTable("PayLockXApprovals", "dbo");
        entity.HasKey(e => new { e.LockId, e.ApproverAddress });
        entity.HasIndex(e => e.LockId);
    }
}

public class PayLockXDisputeEntityConfiguration : IEntityTypeConfiguration<PayLockXDisputeEntity>
{
    public void Configure(EntityTypeBuilder<PayLockXDisputeEntity> entity)
    {
        entity.ToTable("PayLockXDisputes", "dbo");
        entity.HasKey(e => e.DisputeId);
        entity.HasIndex(e => e.LockId);
        entity.HasIndex(e => new { e.LockId, e.Status });
    }
}

public class PayLockXAuditEventEntityConfiguration : IEntityTypeConfiguration<PayLockXAuditEventEntity>
{
    public void Configure(EntityTypeBuilder<PayLockXAuditEventEntity> entity)
    {
        entity.ToTable("PayLockXAuditEvents", "dbo");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedOnAdd();
        entity.HasIndex(e => e.LockId);
        entity.HasIndex(e => e.TimestampUtc);
    }
}
