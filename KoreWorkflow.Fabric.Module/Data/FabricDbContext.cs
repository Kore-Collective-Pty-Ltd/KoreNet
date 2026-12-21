using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Data;

public sealed class FabricDbContext(DbContextOptions<FabricDbContext> options) : DbContext(options)
{
    public const string Schema = "kwf";

    public DbSet<ActionRegistration> Actions => Set<ActionRegistration>();
    public DbSet<WorkflowRun> Runs => Set<WorkflowRun>();
    public DbSet<GateRequest> Gates => Set<GateRequest>();
    public DbSet<GateDecision> GateDecisions => Set<GateDecision>();
    public DbSet<SignerKey> SignerKeys => Set<SignerKey>();
    public DbSet<IdempotencyRecord> IdempotencyRecords => Set<IdempotencyRecord>();
    public DbSet<ActionAttempt> Attempts => Set<ActionAttempt>();
    public DbSet<DeadLetter> DeadLetters => Set<DeadLetter>();
    public DbSet<OutboxMessage> Outbox => Set<OutboxMessage>();
    public DbSet<AuditEntry> Audit => Set<AuditEntry>();
    public DbSet<UsedNonce> Nonces => Set<UsedNonce>();
    public DbSet<WorkflowDefinition> Definitions => Set<WorkflowDefinition>();
    public DbSet<WorkflowDefinitionVersion> DefinitionVersions => Set<WorkflowDefinitionVersion>();

    protected override void OnModelCreating(ModelBuilder b)
    {
        b.HasDefaultSchema(Schema);

        b.Entity<ActionRegistration>(e =>
        {
            e.HasKey(x => x.Key);
            e.Property(x => x.Key).HasMaxLength(128);
            e.Property(x => x.DisplayName).HasMaxLength(256);
            e.Property(x => x.Category).HasMaxLength(64);
            e.Property(x => x.UpdatedBy).HasMaxLength(256);
        });

        b.Entity<WorkflowRun>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).HasMaxLength(128);
            e.Property(x => x.ActionKey).HasMaxLength(128);
            e.Property(x => x.ElsaInstanceId).HasMaxLength(64);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(32);
            e.Property(x => x.CorrelationId).HasMaxLength(128);
            e.Property(x => x.IdempotencyKey).HasMaxLength(128);
            e.Property(x => x.InitiatedBy).HasMaxLength(256);
            e.Property(x => x.ParametersDigest).HasMaxLength(64);
            e.Property(x => x.Reason).HasMaxLength(1024);
            e.Property(x => x.RowVersion).IsRowVersion();
            e.HasIndex(x => new { x.TenantId, x.Status, x.CreatedAt });
            e.HasIndex(x => x.ElsaInstanceId);
            e.HasIndex(x => x.CorrelationId);
        });

        b.Entity<GateRequest>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).HasMaxLength(128);
            e.Property(x => x.Kind).HasConversion<string>().HasMaxLength(16);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(16);
            e.Property(x => x.RequiredRole).HasMaxLength(64);
            e.Property(x => x.PayloadDigest).HasMaxLength(64);
            e.Property(x => x.BookmarkId).HasMaxLength(64);
            e.Property(x => x.RowVersion).IsRowVersion();
            e.HasIndex(x => new { x.RunId, x.Kind }).IsUnique();
            e.HasIndex(x => new { x.TenantId, x.Status });
        });

        b.Entity<GateDecision>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.Actor).HasMaxLength(256);
            e.Property(x => x.Comment).HasMaxLength(1024);
            e.Property(x => x.SignerKeyId).HasMaxLength(64);
            e.Property(x => x.Signature).HasMaxLength(512);
            e.HasIndex(x => new { x.GateId, x.Actor }).IsUnique();
        });

        b.Entity<SignerKey>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.Id).HasMaxLength(64);
            e.Property(x => x.Owner).HasMaxLength(256);
            e.Property(x => x.TenantId).HasMaxLength(128);
            e.Property(x => x.PublicKeySpki).HasMaxLength(1024);
            e.Property(x => x.ActivatedBy).HasMaxLength(256);
            e.HasIndex(x => new { x.TenantId, x.Owner });
        });

        b.Entity<IdempotencyRecord>(e =>
        {
            e.HasKey(x => new { x.TenantId, x.Key });
            e.Property(x => x.TenantId).HasMaxLength(128);
            e.Property(x => x.Key).HasMaxLength(128);
            e.Property(x => x.RequestDigest).HasMaxLength(64);
        });

        b.Entity<ActionAttempt>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.Outcome).HasMaxLength(32);
            e.HasIndex(x => new { x.RunId, x.AttemptNumber }).IsUnique();
        });

        b.Entity<DeadLetter>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).HasMaxLength(128);
            e.Property(x => x.ActionKey).HasMaxLength(128);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(16);
            e.Property(x => x.BookmarkId).HasMaxLength(64);
            e.Property(x => x.ResolvedBy).HasMaxLength(256);
            e.Property(x => x.RowVersion).IsRowVersion();
            e.HasIndex(x => new { x.TenantId, x.Status });
            e.HasIndex(x => x.RunId);
        });

        b.Entity<OutboxMessage>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.Topic).HasMaxLength(128);
            e.Property(x => x.EventType).HasMaxLength(128);
            e.Property(x => x.CorrelationId).HasMaxLength(128);
            e.HasIndex(x => x.MessageId).IsUnique();
            e.HasIndex(x => x.DispatchedAt);
        });

        b.Entity<AuditEntry>(e =>
        {
            e.HasKey(x => x.Sequence);
            e.Property(x => x.Sequence).ValueGeneratedNever();
            e.Property(x => x.TenantId).HasMaxLength(128);
            e.Property(x => x.Actor).HasMaxLength(256);
            e.Property(x => x.EventType).HasMaxLength(128);
            e.Property(x => x.CorrelationId).HasMaxLength(128);
            e.Property(x => x.PreviousHash).HasMaxLength(64);
            e.Property(x => x.Hash).HasMaxLength(64);
            e.HasIndex(x => x.RunId);
        });

        b.Entity<UsedNonce>(e =>
        {
            e.HasKey(x => x.Nonce);
            e.Property(x => x.Nonce).HasMaxLength(128);
            e.HasIndex(x => x.ExpiresAt);
        });

        b.Entity<WorkflowDefinition>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).HasMaxLength(128);
            e.Property(x => x.Name).HasMaxLength(128);
            e.Property(x => x.Description).HasMaxLength(1024);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.RowVersion).IsRowVersion();
            e.HasIndex(x => new { x.TenantId, x.Name }).IsUnique();
        });

        b.Entity<WorkflowDefinitionVersion>(e =>
        {
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).HasMaxLength(128);
            e.Property(x => x.Digest).HasMaxLength(64);
            e.Property(x => x.ActionKey).HasMaxLength(128);
            e.Property(x => x.Status).HasConversion<string>().HasMaxLength(16);
            e.Property(x => x.ChangeNote).HasMaxLength(1024);
            e.Property(x => x.CreatedBy).HasMaxLength(256);
            e.Property(x => x.RowVersion).IsRowVersion();
            e.HasIndex(x => new { x.DefinitionId, x.Version }).IsUnique();
            e.HasIndex(x => new { x.TenantId, x.Status });
            e.HasOne<WorkflowDefinition>().WithMany().HasForeignKey(x => x.DefinitionId).OnDelete(DeleteBehavior.Restrict);
        });
    }
}
