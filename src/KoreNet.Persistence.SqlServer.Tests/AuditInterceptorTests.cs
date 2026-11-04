using FluentAssertions;
using KoreNet.Persistence.SqlServer.Interceptors;
using KoreNet.Persistence.SqlServer.MultiTenancy;
using KoreNet.Persistence.SqlServer.Tests.TestSupport;
using Microsoft.EntityFrameworkCore;
using Xunit;

namespace KoreNet.Persistence.SqlServer.Tests;

public class AuditInterceptorTests
{
    private static readonly Guid AmbientTenant = Guid.Parse("11111111-2222-3333-4444-555555555555");

    private static SubstrateDbContext NewContext(ITenantContextAccessor accessor)
    {
        var options = new DbContextOptionsBuilder<SubstrateDbContext>()
            .UseInMemoryDatabase($"audit-{Guid.NewGuid()}")
            .AddInterceptors(new AuditInterceptor(accessor))
            .Options;
        return new SubstrateDbContext(options);
    }

    [Fact]
    public async Task Added_entity_is_stamped_with_created_at_and_created_by()
    {
        var accessor = new TenantContextAccessor();
        using var scope = TenantContextAccessor.SetContext(AmbientTenant, "worker-01");
        await using var db = NewContext(accessor);

        var before = DateTime.UtcNow;
        var widget = new TestWidget { Name = "alpha" };
        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        widget.CreatedAt.Should().BeOnOrAfter(before).And.BeOnOrBefore(DateTime.UtcNow);
        widget.CreatedBy.Should().Be("worker-01");
        widget.UpdatedAt.Should().BeNull();
        widget.UpdatedBy.Should().BeNull();
    }

    [Fact]
    public async Task Actor_defaults_to_system_when_no_ambient_context()
    {
        var accessor = new TenantContextAccessor();
        await using var db = NewContext(accessor);

        var widget = new TestWidget { Name = "alpha" };
        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        widget.CreatedBy.Should().Be("system");
    }

    [Fact]
    public async Task Ambient_tenant_is_assigned_to_new_tenant_entities()
    {
        var accessor = new TenantContextAccessor();
        using var scope = TenantContextAccessor.SetContext(AmbientTenant, "worker-01");
        await using var db = NewContext(accessor);

        var widget = new TestWidget { Name = "alpha" };
        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        widget.TenantId.Should().Be(AmbientTenant);
    }

    [Fact]
    public async Task No_ambient_tenant_leaves_TenantId_unset()
    {
        var accessor = new TenantContextAccessor();
        await using var db = NewContext(accessor);

        var widget = new TestWidget { Name = "alpha" };
        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        widget.TenantId.Should().Be(Guid.Empty);
    }

    [Fact]
    public async Task Modified_entity_stamps_updated_fields_and_preserves_created_fields()
    {
        var accessor = new TenantContextAccessor();
        using var scope = TenantContextAccessor.SetContext(AmbientTenant, "worker-01");
        await using var db = NewContext(accessor);

        var widget = new TestWidget { Name = "alpha" };
        db.Widgets.Add(widget);
        await db.SaveChangesAsync();

        var createdAt = widget.CreatedAt;
        var createdBy = widget.CreatedBy;

        widget.Name = "beta";
        await db.SaveChangesAsync();

        widget.UpdatedAt.Should().NotBeNull();
        widget.UpdatedAt!.Value.Should().BeOnOrAfter(createdAt);
        widget.UpdatedBy.Should().Be("worker-01");
        widget.CreatedAt.Should().Be(createdAt);
        widget.CreatedBy.Should().Be(createdBy);
    }

    [Fact]
    public async Task Append_only_entity_update_is_rejected()
    {
        var accessor = new TenantContextAccessor();
        using var scope = TenantContextAccessor.SetContext(AmbientTenant, "worker-01");
        await using var db = NewContext(accessor);

        var entry = new TestLedgerEntry { Note = "genesis" };
        db.LedgerEntries.Add(entry);
        await db.SaveChangesAsync();

        entry.Note = "tampered";
        var act = () => db.SaveChangesAsync();

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*IMMUTABILITY VIOLATION*");
    }

    [Fact]
    public async Task Append_only_entity_delete_is_rejected()
    {
        var accessor = new TenantContextAccessor();
        using var scope = TenantContextAccessor.SetContext(AmbientTenant, "worker-01");
        await using var db = NewContext(accessor);

        var entry = new TestLedgerEntry { Note = "genesis" };
        db.LedgerEntries.Add(entry);
        await db.SaveChangesAsync();

        db.LedgerEntries.Remove(entry);
        var act = () => db.SaveChangesAsync();

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*IMMUTABILITY VIOLATION*");
    }
}
