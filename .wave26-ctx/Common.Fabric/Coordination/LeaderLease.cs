using System;

namespace Common.Fabric.Coordination
{
    /// <summary>
    /// One fencing-token leader lease. <see cref="Epoch"/> is the fencing token:
    /// it increments on every ownership change, so a stale holder presenting an
    /// old epoch is detectably fenced and must not sign or originate work.
    /// </summary>
    public sealed class LeaderLease
    {
        public string Name { get; }
        public string Holder { get; }
        public long Epoch { get; }
        public DateTimeOffset AcquiredAtUtc { get; }
        public DateTimeOffset ExpiresAtUtc { get; }

        public LeaderLease(
            string name,
            string holder,
            long epoch,
            DateTimeOffset acquiredAtUtc,
            DateTimeOffset expiresAtUtc)
        {
            Name = name ?? throw new ArgumentNullException(nameof(name));
            Holder = holder ?? throw new ArgumentNullException(nameof(holder));
            Epoch = epoch;
            AcquiredAtUtc = acquiredAtUtc;
            ExpiresAtUtc = expiresAtUtc;
        }

        public bool IsLive(DateTimeOffset? now = null) =>
            ExpiresAtUtc > (now ?? DateTimeOffset.UtcNow);

        public override string ToString() =>
            $"{Name} holder={Holder} epoch={Epoch} expires={ExpiresAtUtc:O}";
    }

    /// <summary>
    /// Raised when leader-only work (signing, submission, sweep cycles) is
    /// attempted without holding a live fencing-token lease.
    /// </summary>
    public sealed class NotLeaderException : InvalidOperationException
    {
        public NotLeaderException(string message) : base(message) { }
    }
}
