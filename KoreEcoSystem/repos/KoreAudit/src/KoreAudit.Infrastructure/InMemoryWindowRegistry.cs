using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using KoreAudit.Core.Models;
using KoreAudit.Core.Services;

namespace KoreAudit.Infrastructure;

/// <summary>
/// In-memory window registry. Tracks every AuditEntry appended during this
/// process lifetime, bins them into hourly windows, and computes merkle roots
/// on demand. All state is process-local — no external dependencies.
/// Failgated: invalid / unknown window IDs return null (caller maps to 400/404).
/// </summary>
public sealed class InMemoryWindowRegistry
{
    // windowId → ordered list of entry hashes captured in that window
    private readonly ConcurrentDictionary<string, List<string>> _windowEntries = new();

    // windowId → sealed MerkleNode (only set after SealWindow is called)
    private readonly ConcurrentDictionary<string, MerkleNode> _sealedWindows = new();

    private readonly HashChainService _hashChain;

    // Last anchor written via AnchorWindow()
    private volatile AnchorStatus? _lastAnchor;

    public InMemoryWindowRegistry(HashChainService hashChain)
    {
        _hashChain = hashChain ?? throw new ArgumentNullException(nameof(hashChain));
    }

    /// <summary>
    /// Track a newly appended entry — called by the decorated store.
    /// Thread-safe: multiple appenders can call concurrently.
    /// </summary>
    public void Track(AuditEntry entry)
    {
        if (entry is null) throw new ArgumentNullException(nameof(entry));
        var windowId = ToWindowId(entry.Timestamp);
        var bucket = _windowEntries.GetOrAdd(windowId, _ => new List<string>());
        lock (bucket)
        {
            bucket.Add(entry.EntryHash);
        }
    }

    /// <summary>
    /// Returns the MerkleNode for the given window, computing it on demand from
    /// the in-memory entry list. Returns null if the windowId is syntactically
    /// valid but no entries have been tracked in that window.
    /// Throws <see cref="FormatException"/> for syntactically invalid windowIds.
    /// </summary>
    public MerkleNode? GetWindow(string windowId)
    {
        ValidateWindowId(windowId); // throws FormatException if malformed

        // Return pre-sealed node if available
        if (_sealedWindows.TryGetValue(windowId, out var sealed_))
            return sealed_;

        // Compute live from in-memory entry list
        if (!_windowEntries.TryGetValue(windowId, out var bucket))
            return null; // no entries tracked yet — not an error, just 404

        List<string> snapshot;
        lock (bucket) { snapshot = bucket.ToList(); }
        if (snapshot.Count == 0) return null;

        var (windowStart, windowEnd) = ParseWindow(windowId);
        var root = _hashChain.ComputeMerkleRoot(snapshot);

        return new MerkleNode
        {
            Hash        = root,
            WindowId    = windowId,
            WindowStart = windowStart,
            WindowEnd   = windowEnd,
            EntryCount  = snapshot.Count,
            RootHash    = root
        };
    }

    /// <summary>
    /// Seals the current window and records it as the last anchored window.
    /// Failgated: throws if the window has no entries.
    /// </summary>
    public AnchorStatus AnchorWindow(string windowId)
    {
        var node = GetWindow(windowId)
            ?? throw new InvalidOperationException(
                $"Cannot anchor window '{windowId}': no entries tracked in this window.");

        _sealedWindows[windowId] = node;

        var status = new AnchorStatus
        {
            LastAnchoredWindowId = windowId,
            LastAnchoredAt       = DateTimeOffset.UtcNow,
            AnchorHash           = node.RootHash,
            ChainProvider        = "InMemory",
            Status               = "ANCHORED"
        };
        _lastAnchor = status;
        return status;
    }

    /// <summary>
    /// Returns the current anchor status.
    /// Failgated: throws if no window has ever been anchored.
    /// </summary>
    public AnchorStatus GetAnchorStatus()
    {
        var anchor = _lastAnchor;
        if (anchor is null)
            throw new InvalidOperationException(
                "No windows have been anchored yet. POST to /merkle/anchor first.");
        return anchor;
    }

    public IReadOnlyList<string> ListWindowIds() =>
        _windowEntries.Keys.OrderBy(k => k).ToList();

    // ── Helpers ──────────────────────────────────────────────────────────────

    /// <summary>
    /// Converts a UTC timestamp to a window id in the format yyyy-MM-ddTHH (hourly).
    /// </summary>
    private static string ToWindowId(DateTimeOffset ts) =>
        ts.UtcDateTime.ToString("yyyy-MM-ddTHH");

    /// <summary>
    /// Parses a window id of the form yyyy-MM-ddTHH into its [start, end) bounds.
    /// </summary>
    private static (DateTimeOffset start, DateTimeOffset end) ParseWindow(string windowId)
    {
        if (!DateTimeOffset.TryParseExact(windowId, "yyyy-MM-ddTHH",
                System.Globalization.CultureInfo.InvariantCulture,
                System.Globalization.DateTimeStyles.AssumeUniversal, out var start))
        {
            throw new FormatException(
                $"Invalid window id '{windowId}'. Expected format: yyyy-MM-ddTHH (e.g. 2026-05-06T14).");
        }
        return (start, start.AddHours(1));
    }

    private static void ValidateWindowId(string windowId)
    {
        if (string.IsNullOrWhiteSpace(windowId))
            throw new FormatException("Window id must not be null or empty.");
        ParseWindow(windowId); // throws FormatException on bad format
    }
}
