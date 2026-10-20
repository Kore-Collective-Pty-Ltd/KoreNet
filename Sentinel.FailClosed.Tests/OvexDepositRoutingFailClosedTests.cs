using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// OvexApiService.TransferVaultToWalletAsync defaulted every currency to a hardcoded BTC
/// example address when the caller supplied no wallet address:
///
///     WalletAddress = string.IsNullOrEmpty(walletAddress)
///         ? "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"
///         : walletAddress,
///
/// execute-all-requested-transfers passes "" on purpose, so USDT, USDC, BNB and GENERIC
/// were all stamped with a Bitcoin destination no one controls. The replacement must
/// resolve a per-currency deposit address from Ovex:DepositAddresses:{CURRENCY} and
/// refuse - not default - when neither the caller nor configuration provides one.
///
/// The service exists as two copies, so these guards cover both.
/// </summary>
public sealed class OvexDepositRoutingFailClosedTests
{
    private static readonly string[] Services =
    [
        "Sentinel/Core/Services/OvexApiService.cs",
        "Sentinel.Core/Services/OvexApiService.cs",
    ];

    public static TheoryData<string> BothCopies()
    {
        var data = new TheoryData<string>();
        foreach (var c in Services)
        {
            data.Add(c);
        }

        return data;
    }

    private static string Source(string relative)
    {
        var dir = AppContext.BaseDirectory;
        while (dir is not null)
        {
            var candidate = Path.Combine(dir, relative.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(candidate))
            {
                return File.ReadAllText(candidate);
            }

            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException($"Could not locate {relative}.");
    }

    /// <summary>The hardcoded example address and the silent-default expression are both gone.</summary>
    [Theory]
    [MemberData(nameof(BothCopies))]
    public void No_currency_defaults_to_a_bitcoin_address(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh", src, StringComparison.Ordinal);
        Assert.DoesNotContain("IsNullOrEmpty(walletAddress) ?", src, StringComparison.Ordinal);
    }

    /// <summary>Empty addresses must be resolved per currency or refused.</summary>
    [Theory]
    [MemberData(nameof(BothCopies))]
    public void Empty_address_resolves_per_currency_or_throws(string relative)
    {
        var src = Source(relative);

        Assert.Contains("ResolveDepositAddress(currency, walletAddress)", src, StringComparison.Ordinal);
        Assert.Contains("Ovex:DepositAddresses:", src, StringComparison.Ordinal);
    }

    /// <summary>A caller-supplied address must still match the currency's chain.</summary>
    [Theory]
    [MemberData(nameof(BothCopies))]
    public void Destination_is_validated_against_currency(string relative)
    {
        var src = Source(relative);

        Assert.Contains("ValidateDestinationForCurrency(normalized, address)", src, StringComparison.Ordinal);
    }

    /// <summary>Fixing one copy and not the other leaves a live path on the old behaviour.</summary>
    [Fact]
    public void Both_service_copies_carry_the_same_guard()
    {
        var counts = Services
            .Select(c => (c, resolver: Occurrences(Source(c), "ResolveDepositAddress(currency, walletAddress)")))
            .ToArray();

        Assert.Equal(counts[0].resolver, counts[1].resolver);
        Assert.True(counts[0].resolver > 0, "no resolver call found; the guard would pass vacuously");
    }

    private static int Occurrences(string haystack, string needle)
    {
        var count = 0;
        for (var i = haystack.IndexOf(needle, StringComparison.Ordinal); i >= 0;
             i = haystack.IndexOf(needle, i + needle.Length, StringComparison.Ordinal))
        {
            count++;
        }

        return count;
    }
}
