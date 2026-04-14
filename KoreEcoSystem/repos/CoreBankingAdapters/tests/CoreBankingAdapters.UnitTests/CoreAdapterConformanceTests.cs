using System.Reflection;
using Xunit;
using CoreBankingAdapters.Core;
using CoreBankingAdapters.Core.Adapters;
using CoreBankingAdapters.Infrastructure;
using Microsoft.Extensions.Logging.Abstractions;

namespace CoreBankingAdapters.UnitTests;

/// <summary>
/// Reflection-driven conformance suite that automatically covers every ICoreAdapter
/// implementation in the core assembly. New adapter files are discovered without any
/// changes to this file.
/// </summary>
public class CoreAdapterConformanceTests
{
    // Anchor type used to locate the adapter assembly at test-discovery time.
    private static readonly Assembly AdapterAssembly = typeof(FlexcubeAdapter).Assembly;

    /// <summary>
    /// Returns one entry per concrete ICoreAdapter type, ordered by type name.
    /// The string element gives xunit a readable test-display name.
    /// </summary>
    public static IEnumerable<object[]> AllAdapterTypes() =>
        AdapterAssembly
            .GetTypes()
            .Where(t => t.IsClass && !t.IsAbstract && typeof(ICoreAdapter).IsAssignableFrom(t))
            .OrderBy(t => t.Name)
            .Select(t => new object[] { t.Name, t });

    /// <summary>
    /// Constructs an adapter instance using NullLogger&lt;T&gt;.Instance via reflection,
    /// matching the single-argument ILogger&lt;T&gt; constructor every adapter exposes.
    /// </summary>
    private static ICoreAdapter CreateAdapter(Type adapterType)
    {
        var nullLoggerType = typeof(NullLogger<>).MakeGenericType(adapterType);
        var logger = Activator.CreateInstance(nullLoggerType)!;
        return (ICoreAdapter)Activator.CreateInstance(adapterType, logger)!;
    }

    // ── State invariants ─────────────────────────────────────────────────────

    [Theory]
    [MemberData(nameof(AllAdapterTypes))]
    public void AllAdapters_IsConfigured_IsFalseByDefault(string adapterName, Type adapterType)
    {
        var adapter = CreateAdapter(adapterType);

        Assert.False(adapter.IsConfigured,
            $"{adapterName}: IsConfigured must default to false (fail-closed discipline).");
    }

    [Theory]
    [MemberData(nameof(AllAdapterTypes))]
    public void AllAdapters_AdapterName_IsNonEmpty(string adapterName, Type adapterType)
    {
        var adapter = CreateAdapter(adapterType);

        Assert.False(string.IsNullOrWhiteSpace(adapter.AdapterName),
            $"{adapterName}: AdapterName must not be null or whitespace.");
    }

    // ── ICoreAdapter operation contracts ─────────────────────────────────────

    [Theory]
    [MemberData(nameof(AllAdapterTypes))]
    public async Task AllAdapters_UnconfiguredHealthCheck_ReturnsFalseWithNotConfiguredMessage(
        string adapterName, Type adapterType)
    {
        var adapter = CreateAdapter(adapterType);

        var result = await adapter.HealthCheckAsync();

        Assert.False(result.IsHealthy,
            $"{adapterName}: expected IsHealthy=false when unconfigured.");
        Assert.NotNull(result.ErrorMessage);
        Assert.Contains("Not configured", result.ErrorMessage, StringComparison.OrdinalIgnoreCase);
    }

    [Theory]
    [MemberData(nameof(AllAdapterTypes))]
    public async Task AllAdapters_UnconfiguredPostTransaction_ThrowsInvalidOperation(
        string adapterName, Type adapterType)
    {
        _ = adapterName;
        var adapter = CreateAdapter(adapterType);

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            adapter.PostTransactionAsync(
                new PostingRequest("ACC001", 100m, "USD", "REF001", "Conformance test")));
    }

    [Theory]
    [MemberData(nameof(AllAdapterTypes))]
    public async Task AllAdapters_UnconfiguredGetBalance_ThrowsInvalidOperation(
        string adapterName, Type adapterType)
    {
        _ = adapterName;
        var adapter = CreateAdapter(adapterType);

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            adapter.GetBalanceAsync("ACC001"));
    }

    [Theory]
    [MemberData(nameof(AllAdapterTypes))]
    public async Task AllAdapters_UnconfiguredGetGLEntry_ThrowsInvalidOperation(
        string adapterName, Type adapterType)
    {
        _ = adapterName;
        var adapter = CreateAdapter(adapterType);

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            adapter.GetGLEntryAsync("TXN001"));
    }

    // ── AdapterRegistry fail-gate ─────────────────────────────────────────────

    private static AdapterRegistry BuildRegistry(params ICoreAdapter[] adapters)
    {
        var registry = new AdapterRegistry(NullLogger<AdapterRegistry>.Instance);
        foreach (var a in adapters)
            registry.Register(a);
        return registry;
    }

    [Fact]
    public async Task Registry_ExecutePost_Throws_WhenAdapterNotRegistered()
    {
        var registry = BuildRegistry();
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecutePostAsync("NONEXISTENT", new PostingRequest("ACC", 1m, "USD", "REF", "Test")));
        Assert.Equal("NONEXISTENT", ex.AdapterName);
    }

    [Fact]
    public async Task Registry_ExecuteGetBalance_Throws_WhenAdapterNotRegistered()
    {
        var registry = BuildRegistry();
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecuteGetBalanceAsync("NONEXISTENT", "ACC001"));
        Assert.Equal("NONEXISTENT", ex.AdapterName);
    }

    [Fact]
    public async Task Registry_ExecuteGetGLEntry_Throws_WhenAdapterNotRegistered()
    {
        var registry = BuildRegistry();
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecuteGetGLEntryAsync("NONEXISTENT", "TXN001"));
        Assert.Equal("NONEXISTENT", ex.AdapterName);
    }

    [Fact]
    public async Task Registry_ExecutePost_Throws_WhenAdapterNotConfigured()
    {
        var adapter = new StubAdapter("StubBank", configured: false, healthy: false);
        var registry = BuildRegistry(adapter);
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecutePostAsync("StubBank", new PostingRequest("ACC", 1m, "USD", "REF", "Test")));
        Assert.Equal("StubBank", ex.AdapterName);
        Assert.Contains("not configured", ex.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Registry_ExecuteGetBalance_Throws_WhenAdapterNotConfigured()
    {
        var adapter = new StubAdapter("StubBank", configured: false, healthy: false);
        var registry = BuildRegistry(adapter);
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecuteGetBalanceAsync("StubBank", "ACC001"));
        Assert.Equal("StubBank", ex.AdapterName);
    }

    [Fact]
    public async Task Registry_ExecuteGetGLEntry_Throws_WhenAdapterNotConfigured()
    {
        var adapter = new StubAdapter("StubBank", configured: false, healthy: false);
        var registry = BuildRegistry(adapter);
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecuteGetGLEntryAsync("StubBank", "TXN001"));
        Assert.Equal("StubBank", ex.AdapterName);
    }

    [Fact]
    public async Task Registry_ExecutePost_Throws_WhenAdapterUnhealthy()
    {
        // Adapter is configured but health check returns unhealthy
        var adapter = new StubAdapter("StubBank", configured: true, healthy: false);
        var registry = BuildRegistry(adapter);
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecutePostAsync("StubBank", new PostingRequest("ACC", 1m, "USD", "REF", "Test")));
        Assert.Equal("StubBank", ex.AdapterName);
        Assert.Contains("health check failed", ex.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Registry_ExecuteGetBalance_Throws_WhenAdapterUnhealthy()
    {
        var adapter = new StubAdapter("StubBank", configured: true, healthy: false);
        var registry = BuildRegistry(adapter);
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecuteGetBalanceAsync("StubBank", "ACC001"));
        Assert.Contains("health check failed", ex.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Registry_ExecuteGetGLEntry_Throws_WhenAdapterUnhealthy()
    {
        var adapter = new StubAdapter("StubBank", configured: true, healthy: false);
        var registry = BuildRegistry(adapter);
        var ex = await Assert.ThrowsAsync<AdapterFailGateException>(() =>
            registry.ExecuteGetGLEntryAsync("StubBank", "TXN001"));
        Assert.Contains("health check failed", ex.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Registry_Execute_Succeeds_WhenAdapterConfiguredAndHealthy()
    {
        var adapter = new StubAdapter("StubBank", configured: true, healthy: true);
        var registry = BuildRegistry(adapter);
        var postResult = await registry.ExecutePostAsync("StubBank", new PostingRequest("ACC", 1m, "USD", "REF", "Test"));
        var balResult = await registry.ExecuteGetBalanceAsync("StubBank", "ACC001");
        var glResult = await registry.ExecuteGetGLEntryAsync("StubBank", "TXN001");
        Assert.True(postResult.Success);
        Assert.Equal(100m, balResult.Available);
        Assert.Equal("Posted", glResult.Status);
    }

    // ── Stub adapter used only by registry gate tests ─────────────────────────

    private sealed class StubAdapter : ICoreAdapter
    {
        private readonly bool _healthy;

        public string AdapterName { get; }
        public bool IsConfigured { get; }

        public StubAdapter(string name, bool configured, bool healthy)
        {
            AdapterName = name;
            IsConfigured = configured;
            _healthy = healthy;
        }

        public Task<AdapterHealthResult> HealthCheckAsync(CancellationToken ct = default)
            => Task.FromResult(new AdapterHealthResult(_healthy, AdapterName, _healthy ? null : "stub unhealthy"));

        public Task<PostingResult> PostTransactionAsync(PostingRequest request, CancellationToken ct = default)
            => Task.FromResult(new PostingResult(true, "stub-txn", null));

        public Task<BalanceResult> GetBalanceAsync(string accountId, CancellationToken ct = default)
            => Task.FromResult(new BalanceResult(100m, 100m, "USD"));

        public Task<GLEntryResult> GetGLEntryAsync(string transactionId, CancellationToken ct = default)
            => Task.FromResult(new GLEntryResult(transactionId, 100m, "Posted", DateTimeOffset.UtcNow));
    }
}
