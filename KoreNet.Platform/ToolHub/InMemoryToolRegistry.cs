using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;

namespace KoreNet.Platform.ToolHub;

/// <summary>
/// Thread-safe in-memory Tool Hub. Holds every tool's full version history, the active
/// version pointer, a rollback stack, and last-known health. All mutations are hot-swaps
/// visible immediately to discovery and MCP generation without any restart, and each
/// mutation publishes the matching domain event.
/// </summary>
public sealed class InMemoryToolRegistry : IToolRegistry
{
    private sealed class Entry
    {
        public readonly object Gate = new();
        public readonly Dictionary<string, ToolDescriptor> Versions = new(StringComparer.OrdinalIgnoreCase);
        public readonly Stack<string> ActiveHistory = new();
        public string ActiveVersion = string.Empty;
        public ToolHealthStatus Health = null!;
    }

    private readonly ConcurrentDictionary<string, Entry> _tools = new(StringComparer.OrdinalIgnoreCase);
    private readonly IEventPublisher _events;
    private readonly ILogger<InMemoryToolRegistry> _logger;

    public InMemoryToolRegistry(IEventPublisher events, ILogger<InMemoryToolRegistry> logger)
    {
        _events = events;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<ToolDescriptor> RegisterAsync(ToolDescriptor descriptor, CorrelationContext context, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(descriptor);
        var problems = descriptor.Metadata.Validate();
        if (problems.Count > 0)
            throw new ArgumentException($"Invalid tool metadata: {string.Join("; ", problems)}", nameof(descriptor));

        var entry = _tools.GetOrAdd(descriptor.Tool, _ => new Entry
        {
            Health = new ToolHealthStatus(descriptor.Tool, ToolHealth.Unknown, null, DateTimeOffset.UtcNow),
        });

        bool isNew;
        lock (entry.Gate)
        {
            isNew = entry.Versions.Count == 0;
            if (!string.IsNullOrEmpty(entry.ActiveVersion) &&
                !string.Equals(entry.ActiveVersion, descriptor.Version, StringComparison.OrdinalIgnoreCase))
            {
                entry.ActiveHistory.Push(entry.ActiveVersion);
            }

            entry.Versions[descriptor.Version] = descriptor;
            entry.ActiveVersion = descriptor.Version;
        }

        _logger.LogInformation(
            "toolhub.register tool={Tool}@{Version} new={IsNew} correlationId={CorrelationId}",
            descriptor.Tool, descriptor.Version, isNew, context.CorrelationId);

        if (isNew)
        {
            await _events.PublishAsync(new ToolRegistered
            {
                CorrelationId = context.CorrelationId,
                CausationId = context.CausationId,
                TenantId = context.TenantId,
                Tool = descriptor.Tool,
                Version = descriptor.Version,
                Category = descriptor.Metadata.Category,
            }, cancellationToken).ConfigureAwait(false);
        }
        else
        {
            await _events.PublishAsync(new ToolUpdated
            {
                CorrelationId = context.CorrelationId,
                CausationId = context.CausationId,
                TenantId = context.TenantId,
                Tool = descriptor.Tool,
                Version = descriptor.Version,
                Change = "version-activated",
            }, cancellationToken).ConfigureAwait(false);
        }

        return descriptor;
    }

    /// <inheritdoc />
    public async Task<bool> RemoveAsync(string tool, CorrelationContext context, CancellationToken cancellationToken = default)
    {
        if (!_tools.TryRemove(tool, out _)) return false;

        await _events.PublishAsync(new ToolRemoved
        {
            CorrelationId = context.CorrelationId,
            CausationId = context.CausationId,
            TenantId = context.TenantId,
            Tool = tool,
        }, cancellationToken).ConfigureAwait(false);
        return true;
    }

    /// <inheritdoc />
    public Task<ToolDescriptor?> EnableAsync(string tool, CorrelationContext context, CancellationToken cancellationToken = default)
        => MutateActiveAsync(tool, d => d.With(lifecycle: ToolLifecycle.Enabled), "enabled", context, cancellationToken);

    /// <inheritdoc />
    public Task<ToolDescriptor?> DisableAsync(string tool, CorrelationContext context, CancellationToken cancellationToken = default)
        => MutateActiveAsync(tool, d => d.With(lifecycle: ToolLifecycle.Disabled), "disabled", context, cancellationToken);

    /// <inheritdoc />
    public Task<ToolDescriptor?> SetFeatureFlagAsync(string tool, bool enabled, CorrelationContext context, CancellationToken cancellationToken = default)
        => MutateActiveAsync(tool, d => d.With(featureEnabled: enabled), enabled ? "feature-on" : "feature-off", context, cancellationToken);

    /// <inheritdoc />
    public async Task<ToolDescriptor?> RollbackAsync(string tool, CorrelationContext context, CancellationToken cancellationToken = default)
    {
        if (!_tools.TryGetValue(tool, out var entry)) return null;

        ToolDescriptor? rolledBackTo;
        lock (entry.Gate)
        {
            if (entry.ActiveHistory.Count == 0) return null;
            var previous = entry.ActiveHistory.Pop();
            if (!entry.Versions.TryGetValue(previous, out rolledBackTo)) return null;
            entry.ActiveVersion = previous;
        }

        await _events.PublishAsync(new ToolUpdated
        {
            CorrelationId = context.CorrelationId,
            CausationId = context.CausationId,
            TenantId = context.TenantId,
            Tool = tool,
            Version = rolledBackTo.Version,
            Change = "rolled-back",
        }, cancellationToken).ConfigureAwait(false);
        return rolledBackTo;
    }

    /// <inheritdoc />
    public async Task<ToolDescriptor?> PromoteAsync(string tool, string version, ReleaseChannel channel, CorrelationContext context, CancellationToken cancellationToken = default)
    {
        if (!_tools.TryGetValue(tool, out var entry)) return null;

        ToolDescriptor promoted;
        lock (entry.Gate)
        {
            if (!entry.Versions.TryGetValue(version, out var existing)) return null;
            promoted = existing.With(channel: channel);
            entry.Versions[version] = promoted;
        }

        await _events.PublishAsync(new ToolUpdated
        {
            CorrelationId = context.CorrelationId,
            CausationId = context.CausationId,
            TenantId = context.TenantId,
            Tool = tool,
            Version = version,
            Change = $"promoted-to-{channel}",
        }, cancellationToken).ConfigureAwait(false);
        return promoted;
    }

    /// <inheritdoc />
    public ToolDescriptor? Get(string tool)
    {
        if (!_tools.TryGetValue(tool, out var entry)) return null;
        lock (entry.Gate)
        {
            return entry.Versions.TryGetValue(entry.ActiveVersion, out var d) ? d : null;
        }
    }

    /// <inheritdoc />
    public ToolDescriptor? GetVersion(string tool, string version)
    {
        if (!_tools.TryGetValue(tool, out var entry)) return null;
        lock (entry.Gate)
        {
            return entry.Versions.TryGetValue(version, out var d) ? d : null;
        }
    }

    /// <inheritdoc />
    public IReadOnlyList<ToolDescriptor> GetVersions(string tool)
    {
        if (!_tools.TryGetValue(tool, out var entry)) return Array.Empty<ToolDescriptor>();
        lock (entry.Gate)
        {
            return entry.Versions.Values
                .OrderByDescending(d => SemanticVersion.TryParse(d.Version, out var v) ? v : default)
                .ToList();
        }
    }

    /// <inheritdoc />
    public IReadOnlyList<ToolDescriptor> Discover(ToolQuery query)
    {
        ArgumentNullException.ThrowIfNull(query);
        var results = new List<ToolDescriptor>();
        foreach (var entry in _tools.Values)
        {
            ToolDescriptor? active;
            lock (entry.Gate)
            {
                active = entry.Versions.TryGetValue(entry.ActiveVersion, out var d) ? d : null;
            }
            if (active is not null && query.Matches(active))
                results.Add(active);
        }
        return results
            .OrderBy(d => d.Metadata.Category, StringComparer.OrdinalIgnoreCase)
            .ThenBy(d => d.Tool, StringComparer.OrdinalIgnoreCase)
            .ToList();
    }

    /// <inheritdoc />
    public IReadOnlyList<string> Categories()
    {
        var set = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var entry in _tools.Values)
        {
            lock (entry.Gate)
            {
                if (entry.Versions.TryGetValue(entry.ActiveVersion, out var d))
                    set.Add(d.Metadata.Category);
            }
        }
        return set.OrderBy(c => c, StringComparer.OrdinalIgnoreCase).ToList();
    }

    /// <inheritdoc />
    public void ReportHealth(ToolHealthStatus status)
    {
        ArgumentNullException.ThrowIfNull(status);
        if (_tools.TryGetValue(status.Tool, out var entry))
        {
            lock (entry.Gate)
            {
                entry.Health = status;
            }
        }
    }

    /// <inheritdoc />
    public ToolHealthStatus GetHealth(string tool)
    {
        if (_tools.TryGetValue(tool, out var entry))
        {
            lock (entry.Gate)
            {
                return entry.Health;
            }
        }
        return new ToolHealthStatus(tool, ToolHealth.Unknown, "not registered", DateTimeOffset.UtcNow);
    }

    private async Task<ToolDescriptor?> MutateActiveAsync(
        string tool,
        Func<ToolDescriptor, ToolDescriptor> mutate,
        string change,
        CorrelationContext context,
        CancellationToken cancellationToken)
    {
        if (!_tools.TryGetValue(tool, out var entry)) return null;

        ToolDescriptor mutated;
        lock (entry.Gate)
        {
            if (!entry.Versions.TryGetValue(entry.ActiveVersion, out var current)) return null;
            mutated = mutate(current);
            entry.Versions[entry.ActiveVersion] = mutated;
        }

        await _events.PublishAsync(new ToolUpdated
        {
            CorrelationId = context.CorrelationId,
            CausationId = context.CausationId,
            TenantId = context.TenantId,
            Tool = tool,
            Version = mutated.Version,
            Change = change,
        }, cancellationToken).ConfigureAwait(false);
        return mutated;
    }
}
