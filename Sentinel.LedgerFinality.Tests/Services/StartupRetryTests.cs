using FluentAssertions;
using Sentinel.LedgerFinality;
using Xunit;

namespace Sentinel.LedgerFinality.Tests.Services;

public class StartupRetryTests
{
    private static readonly Func<int, TimeSpan> NoDelay = _ => TimeSpan.Zero;

    [Fact]
    public async Task Retries_transient_failure_then_succeeds()
    {
        var calls = 0;
        await DependencyInjection.RetryStartupAsync(() =>
        {
            calls++;
            if (calls < 3) throw new InvalidOperationException("wrap", new TaskCanceledException("token request timed out"));
            return Task.CompletedTask;
        }, maxAttempts: 6, delay: NoDelay);

        calls.Should().Be(3);
    }

    [Fact]
    public async Task Rethrows_after_attempts_exhausted()
    {
        var calls = 0;
        var act = () => DependencyInjection.RetryStartupAsync(() =>
        {
            calls++;
            throw new TimeoutException("still down");
        }, maxAttempts: 3, delay: NoDelay);

        await act.Should().ThrowAsync<TimeoutException>();
        calls.Should().Be(3);
    }

    [Fact]
    public async Task Does_not_retry_non_transient_failure()
    {
        var calls = 0;
        var act = () => DependencyInjection.RetryStartupAsync(() =>
        {
            calls++;
            throw new InvalidOperationException("bad migration");
        }, maxAttempts: 6, delay: NoDelay);

        await act.Should().ThrowAsync<InvalidOperationException>();
        calls.Should().Be(1);
    }
}
