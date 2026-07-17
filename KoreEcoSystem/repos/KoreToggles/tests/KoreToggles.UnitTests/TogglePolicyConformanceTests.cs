using Xunit;
using KoreToggles.Core.Models;
using KoreToggles.Core.Services;
using KoreToggles.Infrastructure;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreToggles.UnitTests;

public class TogglePolicyConformanceTests
{
    private readonly ToggleHierarchyResolver _resolver;
    private readonly ToggleChangeService _changeSvc;
    private readonly InMemoryToggleStore _store;

    public TogglePolicyConformanceTests()
    {
        _store = new InMemoryToggleStore();
        _resolver = new ToggleHierarchyResolver(_store, NullLogger<ToggleHierarchyResolver>.Instance);
        _changeSvc = new ToggleChangeService(_store, NullLogger<ToggleChangeService>.Instance);
    }

    [Fact]
    public async Task Resolve_ReturnsGlobalDefault_WhenNoSpecificScope()
    {
        var result = await _resolver.ResolveAsync(new ResolveRequest { ToggleName = "RailEnabled" });
        Assert.NotNull(result);
        Assert.False(result.Enabled); // Default: fail closed
    }

    [Fact]
    public async Task Resolve_SpecificScopeOverridesGlobal()
    {
        await _store.SetAsync(new Toggle { Name = "RailEnabled", Scope = "Institution:BANK1", Enabled = true });
        var result = await _resolver.ResolveAsync(new ResolveRequest
        {
            ToggleName = "RailEnabled", InstitutionId = "BANK1"
        });
        Assert.True(result!.Enabled);
    }

    [Fact]
    public async Task Resolve_MostSpecificScopeWins()
    {
        await _store.SetAsync(new Toggle { Name = "RailEnabled", Scope = "Global", Enabled = false });
        await _store.SetAsync(new Toggle { Name = "RailEnabled", Scope = "Institution:BANK1", Enabled = true });
        await _store.SetAsync(new Toggle { Name = "RailEnabled", Scope = "Corridor:ZAR-USD", Enabled = false });

        var result = await _resolver.ResolveAsync(new ResolveRequest
        {
            ToggleName = "RailEnabled", InstitutionId = "BANK1", CorridorId = "ZAR-USD"
        });
        Assert.False(result!.Enabled); // Corridor is more specific
    }

    [Fact]
    public async Task Resolve_KoreIdScopeUsesCanonicalPrefix()
    {
        await _store.SetAsync(new Toggle
        {
            Name = "RailEnabled", Scope = "KoreID:KID-0123456789ABCD", Enabled = true
        });

        var result = await _resolver.ResolveAsync(new ResolveRequest
        {
            ToggleName = "RailEnabled", KoreId = "KID-0123456789ABCD"
        });

        Assert.NotNull(result);
        Assert.True(result.Enabled);
        Assert.Equal("KoreID:KID-0123456789ABCD", result.Scope);
    }

    [Fact]
    public async Task Change_RequiresApproval()
    {
        var change = await _changeSvc.RequestChangeAsync(new ToggleChangeRequest
        {
            ToggleName = "RailEnabled", Scope = "Global",
            Enabled = true, RequestedBy = "admin",
            LickSignature = "sig123", LickKeyId = "key1"
        });
        Assert.Equal("PendingApproval", change.Status);
    }

    [Fact]
    public async Task Approve_CompletesChange()
    {
        var change = await _changeSvc.RequestChangeAsync(new ToggleChangeRequest
        {
            ToggleName = "RailEnabled", Scope = "Global",
            Enabled = true, RequestedBy = "admin",
            LickSignature = "sig123", LickKeyId = "key1"
        });
        var approved = await _changeSvc.ApproveChangeAsync(new ToggleApproveRequest
        {
            ChangeId = change.ChangeId, ApprovedBy = "approver1",
            LickSignature = "sig456", LickKeyId = "key1"
        });
        Assert.Equal("Approved", approved.Status);
    }

    [Fact]
    public async Task UnknownToggle_DefaultsToDisabled()
    {
        var result = await _resolver.ResolveAsync(new ResolveRequest { ToggleName = "NonExistent" });
        Assert.NotNull(result);
        Assert.False(result.Enabled);
    }

    [Fact]
    public async Task SelfApproval_IsRejected()
    {
        var change = await _changeSvc.RequestChangeAsync(new ToggleChangeRequest
        {
            ToggleName = "RailEnabled", Scope = "Global",
            Enabled = true, RequestedBy = "admin",
            LickSignature = "sig123", LickKeyId = "key1"
        });
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            _changeSvc.ApproveChangeAsync(new ToggleApproveRequest
            {
                ChangeId = change.ChangeId, ApprovedBy = "admin",
                LickSignature = "sig456", LickKeyId = "key1"
            }));
    }

    [Fact]
    public async Task Approve_AppliesToggleValue()
    {
        var change = await _changeSvc.RequestChangeAsync(new ToggleChangeRequest
        {
            ToggleName = "RailEnabled", Scope = "Global",
            Enabled = true, RequestedBy = "admin",
            LickSignature = "sig123", LickKeyId = "key1"
        });
        await _changeSvc.ApproveChangeAsync(new ToggleApproveRequest
        {
            ChangeId = change.ChangeId, ApprovedBy = "approver1",
            LickSignature = "sig456", LickKeyId = "key1"
        });
        // Verify the toggle was actually applied
        var resolved = await _resolver.ResolveAsync(new ResolveRequest { ToggleName = "RailEnabled" });
        Assert.True(resolved!.Enabled);
    }
}
