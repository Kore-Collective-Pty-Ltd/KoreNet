using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// Six NowPayments actions - transfer-usdt-with-override, vault-to-wallet-transfer,
/// fund-payment, transfer-5000-trc20-forced, transfer-multi-currency-forced and
/// execute-all-requested-transfers - required two approvals from "Bryan" and "GeneralBenjii"
/// and then built those approvals themselves:
///
///     var signature = Environment.GetEnvironmentVariable($"AUTO_SIGNATURE_{approver.ToUpper()}")
///         ?? Environment.GetEnvironmentVariable("DEFAULT_AUTO_SIGNATURE")
///         ?? Convert.ToBase64String(RandomNumberGenerator.GetBytes(32));
///
/// With the variables unset it minted random bytes and recorded them as an approval from a named
/// person. The loop always appended one entry per approver, so the `Count < 2` guard could never
/// fail, and the signatures were never verified against anything before a live payment was made.
///
/// The controller exists as two copies, so these guards cover both.
/// </summary>
public sealed class ManufacturedApprovalFailClosedTests
{
    private static readonly string[] Controllers =
    [
        "Sentinel/API/Controllers/NowPaymentsController.cs",
        "SentinelWebApi/Controllers/NowPaymentsController.cs",
    ];

    public static TheoryData<string> BothCopies()
    {
        var data = new TheoryData<string>();
        foreach (var c in Controllers)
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

    /// <summary>
    /// Matches the call, not the word, so a comment explaining what was removed does not trip this.
    /// </summary>
    private const string MintFromEnvironment = "GetEnvironmentVariable($\"AUTO_SIGNATURE_";
    private const string MintFromDefault = "GetEnvironmentVariable(\"DEFAULT_AUTO_SIGNATURE\")";

    [Theory]
    [MemberData(nameof(BothCopies))]
    public void No_payment_action_mints_its_own_approval(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain(MintFromEnvironment, src, StringComparison.Ordinal);
        Assert.DoesNotContain(MintFromDefault, src, StringComparison.Ordinal);
    }

    /// <summary>
    /// The fallback that turned an absent approval into a random 32-byte string attributed to a
    /// named approver.
    /// </summary>
    [Theory]
    [MemberData(nameof(BothCopies))]
    public void No_random_bytes_are_recorded_as_an_approval(string relative)
    {
        var src = Source(relative);

        Assert.DoesNotContain("RandomNumberGenerator.GetBytes(32)", src, StringComparison.Ordinal);
        Assert.DoesNotContain("autoSignatures", src, StringComparison.Ordinal);
    }

    /// <summary>
    /// Every approver list must be accompanied by a verification call, so a new action cannot
    /// declare approvers and then proceed without checking them.
    /// </summary>
    [Theory]
    [MemberData(nameof(BothCopies))]
    public void Every_declared_approver_set_is_verified(string relative)
    {
        var src = Source(relative);
        var declared = Occurrences(src, "var approvers = new[]");
        var verified = Occurrences(src, "await UnverifiedApprovalReason(approvers)");

        Assert.True(declared > 0, "no approver sets found; the guard would pass vacuously");
        Assert.Equal(declared, verified);
    }

    /// <summary>Verification must decide the outcome, not merely be called.</summary>
    [Theory]
    [MemberData(nameof(BothCopies))]
    public void A_failed_verification_refuses_the_action(string relative)
    {
        var src = Source(relative);
        var verified = Occurrences(src, "await UnverifiedApprovalReason(approvers)");
        var refusals = Occurrences(src, "return StatusCode(403, new { error = \"Approval not verified\"");

        Assert.Equal(verified, refusals);
    }

    /// <summary>
    /// LICK is what makes an approval verifiable; without this call the header would only need to
    /// be well-formed.
    /// </summary>
    [Theory]
    [MemberData(nameof(BothCopies))]
    public void Approvals_are_checked_against_lick(string relative)
    {
        var src = Source(relative);

        Assert.Contains("_lickValidation.ValidateSignatureAsync(signature, supplied.SignerId)", src, StringComparison.Ordinal);
    }

    /// <summary>Fixing one copy and not the other leaves a live endpoint on the old behaviour.</summary>
    [Fact]
    public void Both_controller_copies_carry_the_same_verification()
    {
        var counts = Controllers
            .Select(c => (c, minted: Occurrences(Source(c), MintFromEnvironment),
                             verified: Occurrences(Source(c), "await UnverifiedApprovalReason(approvers)")))
            .ToArray();

        Assert.All(counts, x => Assert.Equal(0, x.minted));
        Assert.Equal(counts[0].verified, counts[1].verified);
        Assert.True(counts[0].verified > 0, "no verification calls found; the guard would pass vacuously");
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
