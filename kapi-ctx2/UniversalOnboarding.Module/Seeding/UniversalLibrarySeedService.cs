using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Seeding;

/// <summary>
/// Universal Library hosted seeder — runs the idempotent library upsert on
/// startup alongside the catalogue seeder. Auto-registered as IHostedService
/// by convention (FEATURE_CONTRACT); gated by
/// Onboarding:UniversalLibrarySeedEnabled (default true).
/// </summary>
public class UniversalLibrarySeedService : IHostedService
{
    private readonly IServiceProvider _services;
    private readonly IConfiguration _config;
    private readonly ILogger<UniversalLibrarySeedService> _logger;

    public UniversalLibrarySeedService(IServiceProvider services, IConfiguration config,
        ILogger<UniversalLibrarySeedService> logger)
    {
        _services = services; _config = config; _logger = logger;
    }

    public async Task StartAsync(CancellationToken ct)
    {
        if (!_config.GetValue("Onboarding:UniversalLibrarySeedEnabled", true)) return;
        try
        {
            using var scope = _services.CreateScope();
            var svc = scope.ServiceProvider.GetRequiredService<UniversalLibraryService>();
            var result = await svc.SeedAsync("system:library-seeder", ct);
            _logger.LogInformation(
                "Universal library seeded: {Objects} objects ({Added} new, {Updated} refreshed), {Rels} edges ({RelAdded} new).",
                result.Objects, result.Added, result.Updated, result.Relationships, result.RelationshipsAdded);
        }
        catch (Exception ex)
        {
            // Fail closed but do not kill the host — the API surfaces the gap.
            _logger.LogError(ex, "Universal library seed failed.");
        }
    }

    public Task StopAsync(CancellationToken ct) => Task.CompletedTask;
}
