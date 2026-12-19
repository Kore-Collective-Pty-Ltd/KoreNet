using System;
using System.IO;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Coordination
{
    /// <summary>
    /// File-backed fencing-token lease store — dev/test, or a shared volume
    /// (e.g. Azure Files PVC) for multi-replica leases without SQL.
    /// Cross-process mutual exclusion comes from <see cref="FileStream"/>
    /// share-mode locking on a sidecar lock file; writes are tmp-file +
    /// <see cref="File.Move(string, string, bool)"/> atomic replace.
    /// </summary>
    public sealed class FileLeaderLeaseStore : ILeaderLeaseStore
    {
        private sealed class LeaseDoc
        {
            public string Name { get; set; } = "";
            public string Holder { get; set; } = "";
            public long Epoch { get; set; }
            public DateTimeOffset AcquiredAt { get; set; }
            public DateTimeOffset ExpiresAt { get; set; }
        }

        private readonly string _directory;
        private readonly string _lockPath;

        public FileLeaderLeaseStore(string directory)
        {
            _directory = directory ?? throw new ArgumentNullException(nameof(directory));
            Directory.CreateDirectory(_directory);
            _lockPath = Path.Combine(_directory, "leases.lock");
        }

        private string PathFor(string name)
        {
            var safe = string.Join("_", name.Split(Path.GetInvalidFileNameChars()));
            return Path.Combine(_directory, safe + ".lease.json");
        }

        private static LeaderLease? Read(string path)
        {
            if (!File.Exists(path)) return null;
            var doc = JsonSerializer.Deserialize<LeaseDoc>(File.ReadAllText(path));
            if (doc == null) return null;
            return new LeaderLease(doc.Name, doc.Holder, doc.Epoch, doc.AcquiredAt, doc.ExpiresAt);
        }

        private static void WriteAtomic(string path, LeaderLease lease)
        {
            var doc = new LeaseDoc
            {
                Name = lease.Name,
                Holder = lease.Holder,
                Epoch = lease.Epoch,
                AcquiredAt = lease.AcquiredAtUtc,
                ExpiresAt = lease.ExpiresAtUtc,
            };
            var tmp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
            File.WriteAllText(tmp, JsonSerializer.Serialize(doc));
            File.Move(tmp, path, overwrite: true);
        }

        /// <summary>Cross-process lock: exclusive FileStream on a sidecar file.</summary>
        private FileStream AcquireLock()
        {
            // FileShare.None fails fast on Unix? No — .NET translates share modes
            // to flock-style advisory semantics on POSIX and mandatory sharing
            // on Windows; either way only one process holds the stream at once.
            while (true)
            {
                try
                {
                    return new FileStream(
                        _lockPath, FileMode.OpenOrCreate, FileAccess.ReadWrite,
                        FileShare.None);
                }
                catch (IOException)
                {
                    Thread.Sleep(10);
                }
            }
        }

        public Task<LeaderLease?> TryAcquireAsync(
            string name, string holder, TimeSpan ttl,
            CancellationToken cancellationToken = default)
        {
            var now = DateTimeOffset.UtcNow;
            using (AcquireLock())
            {
                var path = PathFor(name);
                var record = Read(path);
                if (record != null && record.Holder != holder && record.IsLive(now))
                    return Task.FromResult<LeaderLease?>(null);

                var lease = new LeaderLease(
                    name, holder, (record?.Epoch ?? 0) + 1, now, now + ttl);
                WriteAtomic(path, lease);
                return Task.FromResult<LeaderLease?>(lease);
            }
        }

        public Task<LeaderLease?> RenewAsync(
            LeaderLease lease, TimeSpan ttl,
            CancellationToken cancellationToken = default)
        {
            var now = DateTimeOffset.UtcNow;
            using (AcquireLock())
            {
                var stored = Read(PathFor(lease.Name));
                // Fencing check: only the current epoch holder may renew.
                if (stored == null || stored.Holder != lease.Holder || stored.Epoch != lease.Epoch)
                    return Task.FromResult<LeaderLease?>(null);
                var renewed = new LeaderLease(
                    lease.Name, lease.Holder, lease.Epoch,
                    lease.AcquiredAtUtc, now + ttl);
                WriteAtomic(PathFor(lease.Name), renewed);
                return Task.FromResult<LeaderLease?>(renewed);
            }
        }

        public Task ReleaseAsync(LeaderLease lease, CancellationToken cancellationToken = default)
        {
            using (AcquireLock())
            {
                var stored = Read(PathFor(lease.Name));
                if (stored != null && stored.Holder == lease.Holder && stored.Epoch == lease.Epoch)
                {
                    try { File.Delete(PathFor(lease.Name)); }
                    catch (IOException) { /* best effort */ }
                }
            }
            return Task.CompletedTask;
        }

        public Task<LeaderLease?> CurrentAsync(string name, CancellationToken cancellationToken = default)
            => Task.FromResult(Read(PathFor(name)));
    }
}
