using Common.Fabric.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class VaultLedgerSyncIntegrityTests
{
    [Fact]
    public void EmptySyncCannotSucceed()
    {
        Assert.False(VaultLedgerSyncIntegrity.IsComplete(new LedgerSyncResult(), false, false));
    }

    [Fact]
    public void FailedVaultSyncCannotSucceed()
    {
        var result = CompletedLedger();
        result.VaultSyncResult = new VaultSyncResult { Success = false };
        Assert.False(VaultLedgerSyncIntegrity.IsComplete(result, true, false));
    }

    [Fact]
    public void MissingBroadcastCannotSucceed()
    {
        Assert.False(VaultLedgerSyncIntegrity.IsComplete(CompletedLedger(), false, true));
    }

    [Fact]
    public void LedgerOnlySyncCanCompleteWithEvidence()
    {
        Assert.True(VaultLedgerSyncIntegrity.IsComplete(CompletedLedger(), false, false));
    }

    [Fact]
    public void MissingCommitHashCannotSucceed()
    {
        var result = CompletedLedger();
        result.SyncSteps[0].SyncHash = "";
        Assert.False(VaultLedgerSyncIntegrity.IsComplete(result, false, false));
    }

    [Fact]
    public void ExactProjectionMatches()
    {
        var entry = Entry(1);
        Assert.True(VaultLedgerSyncIntegrity.Compare(new[] { entry }, new[] { entry }).Matched);
    }

    [Fact]
    public void ChangedAmountOrDigestDoesNotMatch()
    {
        var entry = Entry(1);
        Assert.False(VaultLedgerSyncIntegrity.Compare(new[] { entry },
            new[] { entry with { AmountMinor = 101 } }).Matched);
        Assert.False(VaultLedgerSyncIntegrity.Compare(new[] { entry },
            new[] { entry with { CommitDigest = "other" } }).Matched);
    }

    [Fact]
    public void DuplicateAndMissingEntriesAreRejected()
    {
        var entry = Entry(1);
        Assert.False(VaultLedgerSyncIntegrity.Compare(new[] { entry },
            new[] { entry, entry }).Matched);
        Assert.False(VaultLedgerSyncIntegrity.Compare(new[] { entry, Entry(2) },
            new[] { entry }).Matched);
    }

    [Fact]
    public void MatchingButGappedStreamsAreRejected()
    {
        var entries = new[] { Entry(1), Entry(3) };
        Assert.False(VaultLedgerSyncIntegrity.Compare(entries, entries).Matched);
    }

    private static VaultLedgerSyncIntegrity.Entry Entry(long sequence) =>
        new($"journal-{sequence}", "vault-A", "ZAR", sequence, 100, $"digest-{sequence}");

    private static LedgerSyncResult CompletedLedger() => new()
    {
        SyncSteps = new() { new LedgerSyncStepResult
        {
            LedgerType = "KoreLedger", Success = true, EntriesSynced = 1, SyncHash = "commit-digest"
        } }
    };
}
