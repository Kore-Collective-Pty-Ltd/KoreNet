using Xunit;
using KoreNet.Common.Core.Extensions;
using KoreNet.Common.Core.Models;

namespace KoreNet.Common.UnitTests;

public class GuardExtensionTests
{
    [Fact]
    public void NotNullOrEmpty_ThrowsOnNull()
    {
        Assert.Throws<ArgumentException>(() => GuardExtensions.NotNullOrEmpty(null, "test"));
    }

    [Fact]
    public void NotNullOrEmpty_ThrowsOnEmpty()
    {
        Assert.Throws<ArgumentException>(() => GuardExtensions.NotNullOrEmpty("", "test"));
    }

    [Fact]
    public void NotNullOrEmpty_ReturnsValueWhenValid()
    {
        var result = GuardExtensions.NotNullOrEmpty("hello", "test");
        Assert.Equal("hello", result);
    }

    [Fact]
    public void MustBePositive_ThrowsOnZero()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => GuardExtensions.MustBePositive(0, "amount"));
    }

    [Fact]
    public void MustBePositive_ThrowsOnNegative()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => GuardExtensions.MustBePositive(-1, "amount"));
    }

    [Fact]
    public void MustBePositive_AcceptsPositive()
    {
        var result = GuardExtensions.MustBePositive(100m, "amount");
        Assert.Equal(100m, result);
    }

    [Fact]
    public void ResultOk_HasSuccessTrue()
    {
        var result = Result<string>.Ok("value");
        Assert.True(result.Success);
        Assert.Equal("value", result.Value);
    }

    [Fact]
    public void ResultFail_HasSuccessFalse()
    {
        var result = Result<string>.Fail("ERR001", "something failed");
        Assert.False(result.Success);
        Assert.Equal("ERR001", result.ErrorCode);
    }

    [Fact]
    public void AddBusinessDays_SkipsWeekends()
    {
        // Friday March 6, 2026
        var friday = new DateTimeOffset(2026, 3, 6, 12, 0, 0, TimeSpan.Zero);
        var result = friday.AddBusinessDays(1);
        // Should be Monday March 9, 2026
        Assert.Equal(DayOfWeek.Monday, result.DayOfWeek);
    }

    [Fact]
    public void AddBusinessDays_ThrowsOnNegative()
    {
        var date = DateTimeOffset.UtcNow;
        Assert.Throws<ArgumentOutOfRangeException>(() => date.AddBusinessDays(-1));
    }
}
