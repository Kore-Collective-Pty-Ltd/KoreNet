using System.Diagnostics;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// Source of live actual-state snapshots for DSM evaluation. Implementations
/// return null whenever the snapshot cannot be produced — the evaluation
/// pipeline treats null as SNAPSHOT_UNAVAILABLE and never fabricates state.
/// </summary>
public interface IActualStateSnapshotSource
{
    /// <summary>Capture the current actual state for <paramref name="scopeKey"/>.</summary>
    Task<ActualStateSnapshot?> GetAsync(string scopeKey, CancellationToken ct = default);
}

/// <summary>
/// Snapshot source backed by <c>kubectl get deploy -o json</c>.
///
/// ScopeKey convention: <c>&lt;context&gt;[/&lt;namespace&gt;]</c> — a context-only
/// key snapshots all namespaces (<c>-A</c>); a <c>context/namespace</c> key
/// scopes to one namespace. The <c>global</c> scope spans clusters and has no
/// single kubectl context; it returns null (unsupported) rather than guessing.
///
/// Fail closed: missing kubectl, unreachable cluster, non-zero exit or
/// unparsable output all produce a null snapshot, never a partial one.
/// </summary>
public sealed class KubectlActualStateSnapshotSource(
    ILogger<KubectlActualStateSnapshotSource> logger,
    TimeSpan? timeout = null) : IActualStateSnapshotSource
{
    private static readonly TimeSpan DefaultTimeout = TimeSpan.FromSeconds(20);
    private readonly TimeSpan _timeout = timeout ?? DefaultTimeout;

    /// <summary>Resolved kubectl binary; overridable for environments with kubectl elsewhere.</summary>
    public static string KubectlPath =>
        Environment.GetEnvironmentVariable("OMEGA_KUBECTL_PATH") ?? "kubectl";

    public async Task<ActualStateSnapshot?> GetAsync(string scopeKey, CancellationToken ct = default)
    {
        var (context, ns) = ParseScopeKey(scopeKey);
        if (context is null)
        {
            logger.LogWarning(
                "DSM snapshot skipped: scope key '{ScopeKey}' does not name a kubectl context", scopeKey);
            return null;
        }

        var namespaceArg = ns is null ? "-A" : $"-n {ns}";

        string? deployOut;
        string? cronJobOut;
        try
        {
            // kubectl rejects global flags placed before the command verb
            // ("flags cannot be placed before plugin name") — the verb must
            // come first, with --context / namespace flags after it.
            deployOut = await RunKubectlAsync(
                $"get deploy {namespaceArg} -o json --context {context}", ct).ConfigureAwait(false);
            cronJobOut = await RunKubectlAsync(
                $"get cronjobs {namespaceArg} -o json --context {context}", ct).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "DSM snapshot failed for scope '{ScopeKey}'", scopeKey);
            return null;
        }

        if (deployOut is null) return null;

        try
        {
            var snapshot = ActualStateSnapshot.FromKubectlDeploymentsJson(deployOut, context);
            if (cronJobOut is not null)
            {
                snapshot = ActualStateSnapshot.Merge(
                    snapshot, ActualStateSnapshot.FromKubectlCronJobsJson(cronJobOut, context));
            }
            else
            {
                // A failed CronJob capture must not masquerade as "no
                // CronJobs" — record the gap so desired CronJob components
                // surface as missing rather than silently exempt.
                snapshot = ActualStateSnapshot.Merge(snapshot, new ActualStateSnapshot(
                    "snap-cronjob-unavailable", context, snapshot.CapturedAtUtc, [],
                    [$"kubectl get cronjobs failed for scope '{scopeKey}'; CronJob observations unavailable"]));
            }
            return snapshot;
        }
        catch (Exception ex)
        {
            logger.LogWarning(ex, "DSM snapshot for scope '{ScopeKey}' produced unparsable kubectl output", scopeKey);
            return null;
        }
    }

    /// <summary>Split a scope key into kubectl context and optional namespace.</summary>
    public static (string? Context, string? Namespace) ParseScopeKey(string scopeKey)
    {
        if (string.IsNullOrWhiteSpace(scopeKey) || scopeKey == "global")
            return (null, null);
        var idx = scopeKey.IndexOf('/', StringComparison.Ordinal);
        return idx < 0
            ? (scopeKey, null)
            : (scopeKey[..idx], scopeKey[(idx + 1)..]);
    }

    private async Task<string?> RunKubectlAsync(string args, CancellationToken ct)
    {
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct);
        linked.CancelAfter(_timeout);

        var psi = new ProcessStartInfo(KubectlPath, args)
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
        };

        try
        {
            using var process = Process.Start(psi)
                ?? throw new InvalidOperationException("kubectl failed to start");
            var stdout = await process.StandardOutput.ReadToEndAsync(linked.Token).ConfigureAwait(false);
            var stderr = await process.StandardError.ReadToEndAsync(linked.Token).ConfigureAwait(false);
            await process.WaitForExitAsync(linked.Token).ConfigureAwait(false);

            if (process.ExitCode != 0)
            {
                logger.LogWarning("kubectl exited {ExitCode} for '{Args}': {Stderr}",
                    process.ExitCode, args, stderr.Length > 512 ? stderr[..512] : stderr);
                return null;
            }

            return stdout;
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested)
        {
            logger.LogWarning("kubectl timed out after {Timeout} for '{Args}'", _timeout, args);
            return null;
        }
        catch (System.ComponentModel.Win32Exception ex)
        {
            logger.LogWarning(ex, "kubectl not found ({Path})", KubectlPath);
            return null;
        }
    }
}
