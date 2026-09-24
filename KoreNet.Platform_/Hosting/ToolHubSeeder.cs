using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.ToolHub;

namespace KoreNet.Platform.Hosting;

/// <summary>
/// Configures the initial tools seeded into the Tool Hub at startup ("the tools plugin").
/// The seed is configuration-bound — nothing is hardcoded — but the platform-native
/// <c>verification</c> tool is always ensured as a first-class initial tool so agents and
/// orchestrations can verify work from the moment the platform starts.
/// </summary>
public sealed class ToolSeedOptions
{
    /// <summary>Ordered list of tools registered into the Tool Hub on startup.</summary>
    public IList<ToolRegistrationDto> Seed { get; } = new List<ToolRegistrationDto>();

    /// <summary>When true (default), the built-in <c>verification</c> tool is ensured present as the first tool.</summary>
    public bool EnsureVerification { get; set; } = true;

    /// <summary>Absolute execute endpoint for the built-in verification tool. Override per environment.</summary>
    public string VerificationEndpoint { get; set; } = "https://verification.korenet.cloud/api/tools/verification/execute";

    /// <summary>Version advertised for the built-in verification tool.</summary>
    public string VerificationVersion { get; set; } = "1.0.0";

    /// <summary>Builds the platform-native verification tool registration.</summary>
    public ToolRegistrationDto BuildVerificationTool() => new()
    {
        Tool = "verification",
        Name = "Verification",
        Description = "Runs platform verification checks (schema, governance, receipt) and returns a signed verification receipt.",
        Version = VerificationVersion,
        Category = "platform",
        Endpoint = VerificationEndpoint,
        McpEnabled = true,
        Orchestratable = true,
        RequiresApproval = false,
        SupportsBatch = true,
        SupportsStreaming = false,
        TimeoutSeconds = 60,
        Tags = new[] { "verification", "quality", "receipt", "platform" },
    };
}

/// <summary>
/// Hosted service that registers the initial tool set into the Tool Hub on startup. The
/// built-in <c>verification</c> tool is registered first (unless already provided by config),
/// making it one of the initial tools inside the tools plugin. Seed failures are logged and
/// routed but never crash the host.
/// </summary>
public sealed class ToolHubSeeder : IHostedService
{
    private readonly IToolRegistry _registry;
    private readonly IOptions<ToolSeedOptions> _options;
    private readonly ILogger<ToolHubSeeder> _logger;

    public ToolHubSeeder(IToolRegistry registry, IOptions<ToolSeedOptions> options, ILogger<ToolHubSeeder> logger)
    {
        _registry = registry;
        _options = options;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task StartAsync(CancellationToken cancellationToken)
    {
        var opts = _options.Value;
        var context = CorrelationContext.Create(principal: new PlatformPrincipal { Id = "platform-seeder" });

        // Verification is ensured as the first initial tool unless the seed already defines it.
        var seed = new List<ToolRegistrationDto>(opts.Seed);
        var hasVerification = seed.Any(t => string.Equals(t.Tool, "verification", StringComparison.OrdinalIgnoreCase));
        if (opts.EnsureVerification && !hasVerification)
            seed.Insert(0, opts.BuildVerificationTool());

        var registered = 0;
        foreach (var dto in seed)
        {
            try
            {
                var descriptor = dto.ToDescriptor();
                await _registry.RegisterAsync(descriptor, context, cancellationToken).ConfigureAwait(false);
                registered++;
            }
            catch (Exception ex) when (ex is ArgumentException or FormatException)
            {
                _logger.LogError(ex,
                    "toolhub.seed.invalid tool={Tool} correlationId={CorrelationId}",
                    dto.Tool, context.CorrelationId);
            }
        }

        _logger.LogInformation(
            "toolhub.seed.complete registered={Registered} of={Total} verificationEnsured={Ensured} correlationId={CorrelationId}",
            registered, seed.Count, opts.EnsureVerification, context.CorrelationId);
    }

    /// <inheritdoc />
    public Task StopAsync(CancellationToken cancellationToken) => Task.CompletedTask;
}
