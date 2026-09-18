using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// Why KRPT.CRYPTO.HSM_FAILURE has no producer, pinned so the gap announces itself.
///
/// It is reachable: an ALERT declared OBSERVE runs when a caller dispatches it under VALIDATE,
/// which <see cref="KrptObserveOnlyContractTests"/> asserts by name. So its absence is not a
/// design decision - it is a missing producer, and the producer is missing because the KRPT host
/// performs no HSM operation that could fail. KoreNet.API deliberately wires no HSM signing;
/// VaultHandler.ValidateMultiSignatureAsync denies with "no-verifiable-signatures-supplied"
/// rather than accept a signature it cannot verify.
///
/// That is a precondition, not a permanent fact, and nothing announced it. If HSM signing is
/// wired into the host, an in-process failure becomes observable and this trigger needs the
/// producer KRPT.CRYPTO.SIGNATURE_FAILURE already has: a wrapper that classifies only the
/// terminal audit it observed itself, never a caller-asserted failure. These tests fail at that
/// moment and say so, instead of leaving a CRITICAL trigger in a SECURITY-classified domain
/// silently unproduced.
/// </summary>
public sealed class KrptHsmFailureProducerContractTests
{
    private const string HsmFailure = "KRPT.CRYPTO.HSM_FAILURE";
    private const string SignatureFailure = "KRPT.CRYPTO.SIGNATURE_FAILURE";

    private static string RepoFile(params string[] segments)
    {
        var dir = AppContext.BaseDirectory;
        while (dir is not null)
        {
            var candidate = Path.Combine(new[] { dir }.Concat(segments).ToArray());
            if (File.Exists(candidate))
            {
                return candidate;
            }

            dir = Directory.GetParent(dir)?.FullName;
        }

        throw new FileNotFoundException($"Could not locate {string.Join('/', segments)}.");
    }

    private static string HostDirectory() => Path.GetDirectoryName(RepoFile("KoreNet.API", "Program.cs"))!;

    /// <summary>
    /// The precondition. No HSM signing is resolvable in the host, so no in-process HSM failure
    /// can occur for a producer to classify.
    /// </summary>
    [Fact]
    public void The_krpt_host_wires_no_hsm_signing_so_no_in_process_failure_exists_to_produce()
    {
        var registrations = Directory
            .EnumerateFiles(HostDirectory(), "*.cs", SearchOption.AllDirectories)
            .Where(path => File.ReadAllText(path).Contains("ILICKKeyService", StringComparison.Ordinal))
            .Where(path => File.ReadAllText(path).Contains("AddScoped<ILICKKeyService", StringComparison.Ordinal)
                || File.ReadAllText(path).Contains("AddSingleton<ILICKKeyService", StringComparison.Ordinal)
                || File.ReadAllText(path).Contains("AddTransient<ILICKKeyService", StringComparison.Ordinal))
            .ToArray();

        Assert.True(registrations.Length == 0,
            "KoreNet.API now wires ILICKKeyService, so an in-process HSM operation can fail and be "
            + $"observed: {string.Join(", ", registrations)}. {HsmFailure} needs the producer that "
            + $"{SignatureFailure} has - see SignatureFailureProducer in KrptValidationController.");
    }

    /// <summary>
    /// The other half of the precondition: the real HSM implementations live in hosts the KRPT
    /// composition root cannot reach, so wiring one is a deliberate act rather than a side effect.
    /// </summary>
    [Fact]
    public void The_krpt_host_cannot_reach_the_projects_that_perform_real_hsm_operations()
    {
        var project = File.ReadAllText(RepoFile("KoreNet.API", "KoreNet.API.csproj"));

        Assert.DoesNotContain("Sentinel.Core/Sentinel.Core.csproj", project, StringComparison.Ordinal);
    }

    /// <summary>
    /// Keeps the two facts joined. If HSM_FAILURE ever acquires a handler, the producer questions
    /// above must have been answered first.
    /// </summary>
    [Fact]
    public void Hsm_failure_is_reachable_and_unproduced_while_its_sibling_is_both()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        Assert.True(registry.TryGet(HsmFailure, out var hsmFailure));
        Assert.True(registry.TryGet(SignatureFailure, out var signatureFailure));

        Assert.Equal(KrptExecutionMode.Observe, hsmFailure.Mode);
        Assert.NotEqual(KrptKind.Command, hsmFailure.Kind);
        Assert.Equal(signatureFailure.Kind, hsmFailure.Kind);

        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(IKrptTriggerHandler).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .ToArray();

        Assert.Contains(signatureFailure.Id, implemented);
        Assert.DoesNotContain(hsmFailure.Id, implemented);
    }
}
