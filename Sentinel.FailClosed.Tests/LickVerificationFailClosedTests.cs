using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// LICK verification gates payment_instruction and infrastructure_deployment dispatch, and feeds
/// AuthorityValidationResult.IsValid for ULTRA_CRITICAL operations. The verifier
/// (KoreNet.API LickApiController, POST api/lick/verify) answers HTTP 200 for BOTH outcomes and
/// carries the verdict in the body:
///
///     return Ok(new { status = verificationResult ? "VERIFIED" : "INVALID", ... });
///
/// so testing `response.IsSuccessStatusCode` accepts a signature the verifier has just declared
/// INVALID. These are source-level guards because two of the four call sites are private and one
/// exists as a duplicated copy - a behavioural test of one would leave the others free to rot.
/// </summary>
public sealed class LickVerificationFailClosedTests
{
    private const string TriggerProcessorA = "Sentinel.Core/Services/SentinelTriggerProcessor.cs";
    private const string TriggerProcessorB = "Sentinel/Core/Services/SentinelTriggerProcessor.cs";
    private const string LiveMonitor = "Sentinel.Core/Services/SentinelLiveMonitorService.cs";
    private const string Mass = "Sentinel/Core/Services/MASSOrchestrationService.cs";

    public static TheoryData<string, string> VerificationMethods() => new()
    {
        { TriggerProcessorA, "ValidateLICK" },
        { TriggerProcessorB, "ValidateLICK" },
        { LiveMonitor, "VerifyLICKAsync" },
        { Mass, "ValidateLICKSignatureAsync" },
    };

    private static string RepoFile(string relative)
    {
        var dir = AppContext.BaseDirectory;
        while (dir is not null)
        {
            var candidate = Path.Combine(dir, relative.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(candidate))
            {
                return candidate;
            }

            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException($"Could not locate {relative} from {AppContext.BaseDirectory}.");
    }

    /// <summary>Extracts a method body by brace counting from its declaration.</summary>
    private static string MethodBody(string relative, string methodName)
    {
        var source = File.ReadAllText(RepoFile(relative));
        // Anchor on the return type so a call site earlier in the file is not mistaken for the
        // declaration - ValidateLICK is invoked at the top of ProcessAsync, well above its body.
        var declaration = source.IndexOf($"> {methodName}(", StringComparison.Ordinal);
        Assert.True(declaration >= 0, $"{methodName} declaration not found in {relative}");

        var open = source.IndexOf('{', declaration);
        Assert.True(open >= 0, $"no body found for {methodName} in {relative}");

        var depth = 0;
        for (var i = open; i < source.Length; i++)
        {
            if (source[i] == '{') depth++;
            else if (source[i] == '}' && --depth == 0) return source[open..(i + 1)];
        }

        throw new InvalidOperationException($"unbalanced braces reading {methodName} in {relative}");
    }

    [Theory]
    [MemberData(nameof(VerificationMethods))]
    public void No_lick_verification_treats_a_status_code_as_a_verdict(string relative, string methodName)
    {
        var body = MethodBody(relative, methodName);

        Assert.DoesNotContain("return response.IsSuccessStatusCode", body, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(VerificationMethods))]
    public void Every_lick_verification_requires_an_explicit_verified_verdict(string relative, string methodName)
    {
        var body = MethodBody(relative, methodName);

        Assert.Contains("\"VERIFIED\"", body, StringComparison.Ordinal);
    }

    /// <summary>
    /// SentinelConfig.LICKVerifyUrl defaults to string.Empty, so "unconfigured" is the state a
    /// fresh deployment starts in. It previously logged "skipping verification" and returned true.
    /// </summary>
    [Fact]
    public void An_unconfigured_verifier_never_reports_verified()
    {
        var body = MethodBody(LiveMonitor, "VerifyLICKAsync");
        var unconfigured = body.IndexOf("LICKVerifyUrl))", StringComparison.Ordinal);
        Assert.True(unconfigured >= 0, "the unconfigured guard is gone; verification may now proceed with no URL");

        var branch = body[unconfigured..Math.Min(body.Length, unconfigured + 400)];
        Assert.DoesNotContain("return true", branch, StringComparison.Ordinal);
    }

    /// <summary>
    /// The trigger processor exists as two copies. Fixing one and not the other leaves a live
    /// payment gate on the old behaviour, so they must stay byte-identical.
    /// </summary>
    [Fact]
    public void The_duplicated_payment_gate_stays_identical_in_both_copies()
    {
        var a = Normalise(MethodBody(TriggerProcessorA, "ValidateLICK"));
        var b = Normalise(MethodBody(TriggerProcessorB, "ValidateLICK"));

        Assert.Equal(a, b);

        static string Normalise(string body) =>
            string.Join('\n', body.Split('\n').Select(line => line.Trim()).Where(line => line.Length > 0));
    }

    /// <summary>
    /// Not checked and verified are different claims; recording the first as the second puts an
    /// unearned attestation into the observation record returned by POST /api/observe.
    /// </summary>
    [Fact]
    public void An_unperformed_lick_check_is_not_recorded_as_verified()
    {
        var body = MethodBody(LiveMonitor, "ObserveAsync");
        var elseBranch = body.IndexOf("result.LICKVerified = true", StringComparison.Ordinal);

        Assert.True(elseBranch < 0,
            "ObserveAsync records LICKVerified = true on a path where no verification was performed.");
    }
}
