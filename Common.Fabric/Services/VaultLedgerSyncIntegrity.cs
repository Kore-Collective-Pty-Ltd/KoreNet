using System;
using System.Collections.Generic;
using System.Linq;

namespace Common.Fabric.Services
{
    // Reconciliation only: this policy never writes balances, dispatches a payment,
    // authenticates a bank, or establishes legal/beneficiary settlement finality.
    public static class VaultLedgerSyncIntegrity
    {
        public static bool IsComplete(LedgerSyncResult result, bool requireVaults, bool requireBroadcast)
        {
            var steps = result.SyncSteps;
            if (steps.Count == 0 && !requireVaults)
                return false;
            if (steps.Any(s => !s.Success || s.EntriesSynced < 0 ||
                string.IsNullOrWhiteSpace(s.SyncHash)))
                return false;
            if (requireVaults && (result.VaultSyncResult is not { Success: true } vault ||
                vault.VaultTypeResults.Count == 0 ||
                vault.VaultTypeResults.Any(v => !v.Success || v.VaultCount < 0 ||
                    string.IsNullOrWhiteSpace(v.SyncHash))))
                return false;
            if (requireBroadcast && (result.BroadcastResult is not { Success: true } broadcast ||
                broadcast.TargetResults.Count == 0 ||
                broadcast.FailedBroadcasts != 0 ||
                broadcast.TargetResults.Any(t => !t.Success)))
                return false;
            return true;
        }

        // Input must originate from independently authenticated journal/projection
        // readers, not caller-supplied balances. Amounts are exact minor units.
        public sealed record Entry(string JournalId, string AccountId, string Currency,
            long Sequence, long AmountMinor, string CommitDigest);

        public sealed record Reconciliation(bool Matched, string[] Errors);

        public static Reconciliation Compare(IReadOnlyList<Entry> authoritative,
            IReadOnlyList<Entry> projection)
        {
            var errors = new List<string>();
            if (authoritative.Count == 0)
                errors.Add("No authoritative journal entries supplied.");
            Validate(authoritative, "authoritative", errors);
            Validate(projection, "projection", errors);
            // Each entry identity is scoped to account and currency.
            var expected = authoritative.ToLookup(e => (e.AccountId, e.Currency, e.Sequence));
            var observed = projection.ToLookup(e => (e.AccountId, e.Currency, e.Sequence));
            foreach (var entry in authoritative)
            {
                var key = (entry.AccountId, entry.Currency, entry.Sequence);
                var matches = observed[key].ToArray();
                if (matches.Length != 1 || matches[0] != entry)
                    errors.Add("Missing, duplicate or divergent projection entry.");
            }
            foreach (var entry in projection)
                if (!expected.Contains((entry.AccountId, entry.Currency, entry.Sequence)))
                    errors.Add("Unexpected projection entry.");
            return new Reconciliation(errors.Count == 0, errors.Distinct().ToArray());
        }

        private static void Validate(IReadOnlyList<Entry> entries, string name, List<string> errors)
        {
            if (entries.Any(e => string.IsNullOrWhiteSpace(e.JournalId) ||
                string.IsNullOrWhiteSpace(e.AccountId) || string.IsNullOrWhiteSpace(e.Currency) ||
                string.IsNullOrWhiteSpace(e.CommitDigest) || e.Sequence <= 0))
                errors.Add(name + ": missing journal identity or commit evidence.");
            foreach (var group in entries.GroupBy(e => (e.AccountId, e.Currency)))
            {
                var sequences = group.Select(e => e.Sequence).OrderBy(n => n).ToArray();
                for (var i = 1; i < sequences.Length; i++)
                    if (sequences[i] - sequences[i - 1] != 1)
                        errors.Add(name + ": sequence gap or duplicate.");
            }
        }
    }
}
