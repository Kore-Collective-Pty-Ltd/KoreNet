using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// A credit line created by the activation route must not be drawable until an approver moves it
/// to APPROVED. Creation previously persisted APPROVED + spendable in a single unapproved call.
/// </summary>
public sealed class CreditLineDrawdownGuardTests
{
    private static CreditLineEntity ApprovedLine() => new()
    {
        Status = LimitProfileService.ApprovedStatus,
        IsActive = true,
        IsSpendable = true,
        ExpiresAt = DateTime.UtcNow.AddYears(1),
        Currency = "USD",
        AvailableAmount = 1_000m
    };

    [Fact]
    public void ApprovedActiveSpendableUnexpiredLineIsDrawable()
    {
        Assert.True(LimitProfileService.IsDrawable(ApprovedLine(), out var reason));
        Assert.Equal(string.Empty, reason);
    }

    [Fact]
    public void PendingApprovalLineIsNotDrawable()
    {
        var line = ApprovedLine();
        line.Status = LimitProfileService.PendingApprovalStatus;

        Assert.False(LimitProfileService.IsDrawable(line, out var reason));
        Assert.Contains(LimitProfileService.PendingApprovalStatus, reason, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("DECLINED")]
    [InlineData("SUSPENDED")]
    [InlineData("")]
    public void NonApprovedStatusIsNotDrawable(string status)
    {
        var line = ApprovedLine();
        line.Status = status;

        Assert.False(LimitProfileService.IsDrawable(line, out _));
    }

    [Fact]
    public void InactiveLineIsNotDrawable()
    {
        var line = ApprovedLine();
        line.IsActive = false;

        Assert.False(LimitProfileService.IsDrawable(line, out var reason));
        Assert.Contains("not active", reason, StringComparison.Ordinal);
    }

    [Fact]
    public void NonSpendableLineIsNotDrawable()
    {
        var line = ApprovedLine();
        line.IsSpendable = false;

        Assert.False(LimitProfileService.IsDrawable(line, out var reason));
        Assert.Contains("not spendable", reason, StringComparison.Ordinal);
    }

    [Fact]
    public void ExpiredLineIsNotDrawable()
    {
        var line = ApprovedLine();
        line.ExpiresAt = DateTime.UtcNow.AddSeconds(-1);

        Assert.False(LimitProfileService.IsDrawable(line, out var reason));
        Assert.Contains("expired", reason, StringComparison.Ordinal);
    }
}
