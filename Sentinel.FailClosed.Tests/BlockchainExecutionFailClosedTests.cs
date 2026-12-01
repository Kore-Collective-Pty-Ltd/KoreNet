using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// The previous BlockchainTransactionService read raw private keys from environment
/// variables, signed TRON transactions with nistP256 (TRON requires secp256k1),
/// sent USDC to a non-USDC contract at 18 decimals (real USDC is 6), and reported
/// "confirmed" for any hash without querying a chain. One endpoint also flipped
/// process-global BLOCKCHAIN_MODE=PRODUCTION per request.
///
/// These guards cover both copies of the service and both controllers.
/// </summary>
public sealed class BlockchainExecutionFailClosedTests
{
    private static readonly string[] Services =
    [
        "Sentinel/Core/Services/BlockchainTransactionService.cs",
        "Sentinel.Core/Services/BlockchainTransactionService.cs",
    ];

    private static readonly string[] Controllers =
    [
        "Sentinel/API/Controllers/NowPaymentsController.cs",
        "SentinelWebApi/Controllers/NowPaymentsController.cs",
    ];

    public static TheoryData<string> BothServices()
    {
        var data = new TheoryData<string>();
        foreach (var c in Services) data.Add(c);
        return data;
    }

    public static TheoryData<string> BothControllers()
    {
        var data = new TheoryData<string>();
        foreach (var c in Controllers) data.Add(c);
        return data;
    }

    private static string Source(string relative)
    {
        var dir = AppContext.BaseDirectory;
        while (dir is not null)
        {
            var candidate = Path.Combine(dir, relative.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(candidate)) return File.ReadAllText(candidate);
            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException($"Could not locate {relative}.");
    }

    /// <summary>Key material comes from Key Vault, never the environment.</summary>
    [Theory]
    [MemberData(nameof(BothServices))]
    public void No_private_keys_are_read_from_the_environment(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("ETHEREUM_PRIVATE_KEY", src, StringComparison.Ordinal);
        Assert.DoesNotContain("BSC_PRIVATE_KEY", src, StringComparison.Ordinal);
        Assert.DoesNotContain("TRON_PRIVATE_KEY", src, StringComparison.Ordinal);
        Assert.Contains("SecretClient", src, StringComparison.Ordinal);
    }

    /// <summary>TRON must sign with secp256k1; nistP256 signatures are invalid on-chain.</summary>
    [Theory]
    [MemberData(nameof(BothServices))]
    public void Tron_signing_uses_secp256k1(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("nistP256", src, StringComparison.Ordinal);
        Assert.Contains("EthECKey", src, StringComparison.Ordinal);
    }

    /// <summary>The fake USDC contract and the 18-decimal USDC conversion are gone.</summary>
    [Theory]
    [MemberData(nameof(BothServices))]
    public void Usdc_uses_the_real_contract_at_six_decimals(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("0xA0b86a33E6417c8f2c8B758628E6C8f8f8f8f8f8", src, StringComparison.Ordinal);
        Assert.Contains("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", src, StringComparison.Ordinal);
    }

    /// <summary>Simulation must be identifiable - TEST- prefix, and status cannot claim confirmation without a chain query.</summary>
    [Theory]
    [MemberData(nameof(BothServices))]
    public void Simulated_results_are_labelled_and_status_is_verified(string relative)
    {
        var src = Source(relative);

        Assert.Contains("TEST-", src, StringComparison.Ordinal);
        Assert.Contains("\"simulated\"", src, StringComparison.Ordinal);
        Assert.Contains("IsFinalizedAsync", src, StringComparison.Ordinal);
        Assert.Contains("\"unverifiable\"", src, StringComparison.Ordinal);
    }

    /// <summary>Live transfers must reject cross-chain incompatible destinations.</summary>
    [Theory]
    [MemberData(nameof(BothServices))]
    public void Destination_is_validated_before_broadcast(string relative)
    {
        var src = Source(relative);

        Assert.Contains("ValidateDestination(", src, StringComparison.Ordinal);
    }

    /// <summary>No endpoint may flip process-global execution mode at request time.</summary>
    [Theory]
    [MemberData(nameof(BothControllers))]
    public void No_controller_mutates_global_blockchain_mode(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("SetEnvironmentVariable(\"BLOCKCHAIN_MODE\"", src, StringComparison.Ordinal);
    }

    /// <summary>Response status must reflect simulation instead of claiming execution.</summary>
    [Theory]
    [MemberData(nameof(BothControllers))]
    public void Status_reflects_the_execution_mode(string relative)
    {
        var src = Source(relative);

        Assert.Contains("StatusForHash(", src, StringComparison.Ordinal);
        Assert.DoesNotContain("Status = \"executed_forced\",", src, StringComparison.Ordinal);
        Assert.DoesNotContain("Status = \"executed_production\",", src, StringComparison.Ordinal);
    }

    /// <summary>The production endpoint gained the same approval verification as the rest.</summary>
    [Theory]
    [MemberData(nameof(BothControllers))]
    public void Production_endpoint_verifies_approvals(string relative)
    {
        var src = Source(relative);
        var declared = Occurrences(src, "var approvers = new[]");
        var verified = Occurrences(src, "await UnverifiedApprovalReason(approvers)");

        Assert.True(declared > 0, "no approver sets found; the guard would pass vacuously");
        Assert.Equal(declared, verified);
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
