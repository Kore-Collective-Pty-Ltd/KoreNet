using System.Reflection;
using Xunit;
using CoreBankingAdapters.Core;
using CoreBankingAdapters.Core.Adapters;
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
}
