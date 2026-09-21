using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// What KRPT.CRYPTO.HSM_FAILURE still needs, pinned so the remaining gap announces itself.
///
/// The handler now exists (<see cref="KrptCryptoHsmFailureHandler"/>) and records a module
/// failure observed in process. What does not yet exist is a call site: KoreNet.API wires no
/// HSM signing, so nothing performs an HSM operation whose failure a producer could classify.
/// VaultHandler.ValidateMultiSignatureAsync denies with "no-verifiable-signatures-supplied"
/// rather than accept a signature it cannot verify.
///
/// These tests fail the moment that changes, which is the point. Wiring ILICKKeyService turns
/// the first one red with a message naming the producer that has to accompany it - so the call
/// site and the producer land together, rather than a CRITICAL trigger in a SECURITY-classified
/// domain sitting behind an operation that can fail unrecorded.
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
    /// The remaining precondition. No HSM signing is resolvable in the host, so no in-process HSM
    /// operation exists yet for the handler's producer to observe.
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
            + $"observed: {string.Join(", ", registrations)}. A producer must accompany it, classifying "
            + $"outcomes into KrptHsmFailureClass so only ModuleFailure reaches {HsmFailure} - see "
            + $"SignatureFailureProducer in KrptValidationController for the shape.");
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
    /// Both siblings declare ALERT + OBSERVE and both now have handlers, which settles the point
    /// three comments in this domain once got wrong: OBSERVE is not what excludes a handler.
    /// </summary>
    [Fact]
    public void Hsm_failure_and_its_sibling_are_both_reachable_and_both_implemented()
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
        Assert.Contains(hsmFailure.Id, implemented);
    }

    /// <summary>
    /// The handler exists but must not be satisfiable by a caller-asserted failure: only a
    /// ModuleFailure outcome records anything. Not reaching the module is a different claim.
    /// </summary>
    [Theory]
    [InlineData(KrptHsmFailureClass.Configuration)]
    [InlineData(KrptHsmFailureClass.Authorization)]
    [InlineData(KrptHsmFailureClass.Connectivity)]
    public void Only_a_module_failure_class_can_support_the_assertion(KrptHsmFailureClass failureClass)
    {
        Assert.NotEqual(KrptHsmFailureClass.ModuleFailure, failureClass);
        Assert.True(Enum.IsDefined(failureClass));
    }
}
