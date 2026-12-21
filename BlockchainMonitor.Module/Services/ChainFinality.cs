using System;
using System.Collections.Generic;

namespace BlockchainMonitor.Module.Services;

/// <summary>
/// Minimum confirmation depth before a deposit may be credited, per chain.
///
/// A single global ConfirmationsRequired was applied identically to ETH, USDT,
/// BTC, BNB and TRON. Chains do not agree on what finality means, so one number
/// is necessarily wrong somewhere: at the configured default of 12, Bitcoin is
/// over-conservative and harmless, but BSC and TRON are credited BEFORE their
/// chains consider the block final, and a reorg can reverse a credited deposit.
///
/// The configured value is treated as a floor an operator may raise, never one
/// that can undercut the chain minimum.
/// </summary>
public static class ChainFinality
{
    /// <summary>
    /// Per-chain minimums. Each is the depth that chain's own consensus or its
    /// long-standing operational convention treats as settled:
    ///
    ///   BTC   6  - probabilistic finality; the long-standing exchange convention.
    ///   ETH  12  - the widely used convention. Post-merge finality is two epochs
    ///              (64 slots), so an operator wanting true finality should raise it.
    ///   BNB  15  - BSC reaches finality at roughly 15 blocks under its consensus.
    ///   TRON 19  - TRON super-representative consensus finalises at 19 blocks.
    ///
    /// USDT is deliberately absent: it is a token, not a chain, and it is scanned
    /// on both TRON and Ethereum. Resolving it to one number would apply the wrong
    /// depth to one of them, so each sub-scan resolves its own chain instead.
    /// </summary>
    private static readonly IReadOnlyDictionary<string, int> Minimums =
        new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase)
        {
            ["BTC"] = 6,
            ["ETH"] = 12,
            ["BNB"] = 15,
            ["TRON"] = 19,
        };

    /// <summary>Chains this monitor knows how to wait for.</summary>
    public static IReadOnlyCollection<string> KnownChains => (IReadOnlyCollection<string>)Minimums.Keys;

    /// <summary>
    /// The depth to require for <paramref name="chain"/>, given a configured value.
    /// Returns the greater of the two so configuration can only tighten the rule.
    /// </summary>
    /// <exception cref="ArgumentOutOfRangeException">
    /// The chain has no declared minimum. Crediting on an unknown chain's default
    /// depth is how a deposit gets credited before that chain considers it final,
    /// so this refuses rather than guessing.
    /// </exception>
    public static int RequiredConfirmations(string chain, int configured)
    {
        if (string.IsNullOrWhiteSpace(chain))
        {
            throw new ArgumentException("Chain is required to resolve a finality depth.", nameof(chain));
        }

        if (!Minimums.TryGetValue(chain.Trim(), out var minimum))
        {
            throw new ArgumentOutOfRangeException(
                nameof(chain),
                chain,
                "No finality depth is declared for this chain. Declare one in ChainFinality "
                + "before crediting deposits on it; defaulting would credit before finality.");
        }

        return configured > minimum ? configured : minimum;
    }

    /// <summary>True when a finality depth is declared for the chain.</summary>
    public static bool IsKnown(string chain) =>
        !string.IsNullOrWhiteSpace(chain) && Minimums.ContainsKey(chain.Trim());
}
