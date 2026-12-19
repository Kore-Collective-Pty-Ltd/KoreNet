using System;
using System.Net;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Coordination
{
    /// <summary>
    /// Single-writer leader election over an <see cref="ILeaderLeaseStore"/>.
    ///
    /// Holding a lease at T0 proves nothing about T1: call
    /// <see cref="RequireLeader"/> at the moment of the privileged action
    /// (signing, submission, sweep) and stamp <see cref="FencingToken"/> onto
    /// the artefact so downstream can detect a stale writer.
    ///
    /// Deployment posture: workloads that still assume singleton carry the
    /// manifest annotation <c>requires: single-active-leader</c> until they
    /// elect through this elector. See docs/omega-master-directive/fleet/IDEMP.md.
    /// </summary>
    public sealed class LeaderElector
    {
        public const string RequiresSingleActiveLeaderAnnotation = "requires: single-active-leader";

        private readonly string _name;
        private readonly ILeaderLeaseStore _store;
        private readonly string _holder;
        private readonly TimeSpan _ttl;
        private readonly ILogger? _logger;
        private readonly object _gate = new();
        private LeaderLease? _lease;

        public LeaderElector(
            string name,
            ILeaderLeaseStore store,
            string? holder = null,
            TimeSpan? ttl = null,
            ILogger? logger = null)
        {
            _name = name ?? throw new ArgumentNullException(nameof(name));
            _store = store ?? throw new ArgumentNullException(nameof(store));
            _holder = holder ?? $"{name}@{Dns.GetHostName()}/{Environment.ProcessId}";
            _ttl = ttl ?? TimeSpan.FromSeconds(15);
            _logger = logger;
        }

        public string Name => _name;
        public string Holder => _holder;

        /// <summary>Current epoch, or 0 when not leader.</summary>
        public long FencingToken
        {
            get { lock (_gate) return _lease?.Epoch ?? 0; }
        }

        /// <summary>One tick of the election loop. True = we hold the lease now.</summary>
        public async Task<bool> AcquireOrRenewAsync(CancellationToken ct = default)
        {
            try
            {
                LeaderLease? lease;
                lock (_gate) lease = _lease;
                if (lease != null)
                {
                    var renewed = await _store.RenewAsync(lease, _ttl, ct);
                    if (renewed != null)
                    {
                        lock (_gate) _lease = renewed;
                        return true;
                    }
                    lock (_gate) _lease = null; // lost/fenced — re-acquire below
                }
                var acquired = await _store.TryAcquireAsync(_name, _holder, _ttl, ct);
                lock (_gate) _lease = acquired;
                return acquired != null;
            }
            catch (Exception ex)
            {
                _logger?.LogWarning(ex, "leader election tick failed for {Lease}", _name);
                return false;
            }
        }

        public bool IsLeader
        {
            get { lock (_gate) return _lease != null && _lease.IsLive(); }
        }

        /// <summary>
        /// Throws <see cref="NotLeaderException"/> unless we hold a live lease.
        /// Returns the fencing token for the caller to stamp on its work.
        /// </summary>
        public long RequireLeader()
        {
            if (IsLeader) return FencingToken;
            throw new NotLeaderException(
                $"{_holder} does not hold the '{_name}' lease; " +
                "leader-only work refused (fencing)");
        }

        public async Task ReleaseAsync(CancellationToken ct = default)
        {
            LeaderLease? lease;
            lock (_gate) { lease = _lease; _lease = null; }
            if (lease == null) return;
            try { await _store.ReleaseAsync(lease, ct); }
            catch { /* best effort */ }
        }
    }
}
