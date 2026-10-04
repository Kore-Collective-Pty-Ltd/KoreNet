using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;

namespace UniversalOnboarding.Module.Seeding;

/// <summary>
/// Idempotent catalogue seeder — upserts templates, capabilities, modules,
/// jurisdiction packs and policies keyed by their business keys. Safe to run
/// on every startup; content changes update in place and re-hash templates.
/// </summary>
public class CatalogueSeedService : IHostedService
{
    private readonly IServiceProvider _services;
    private readonly IConfiguration _config;
    private readonly ILogger<CatalogueSeedService> _logger;

    public CatalogueSeedService(IServiceProvider services, IConfiguration config,
        ILogger<CatalogueSeedService> logger)
    {
        _services = services; _config = config; _logger = logger;
    }

    public async Task StartAsync(CancellationToken ct)
    {
        using var scope = _services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<OnboardingDbContext>();
        var hasher = scope.ServiceProvider.GetRequiredService<DsmHasher>();

        // Dev/test convenience — production schemas are applied via the shipped
        // MSSQL DDL / EF migrations; EnsureCreated only runs when explicitly enabled.
        if (_config.GetValue("Onboarding:EnsureSchemaOnStartup", true))
            await db.Database.EnsureCreatedAsync(ct);

        if (!_config.GetValue("Onboarding:CatalogueSeedEnabled", true)) return;

        await SeedCapabilities(db, ct);
        await SeedModules(db, ct);
        await SeedTemplates(db, hasher, ct);
        await SeedJurisdictions(db, ct);
        await SeedPolicies(db, ct);
        await db.SaveChangesAsync(ct);
        _logger.LogInformation("Onboarding catalogue seeded.");
    }

    public Task StopAsync(CancellationToken ct) => Task.CompletedTask;

    private static async Task SeedCapabilities(OnboardingDbContext db, CancellationToken ct)
    {
        var existing = await db.Capabilities.ToDictionaryAsync(c => c.CapabilityKey, ct);
        foreach (var cap in CatalogueSeed.Capabilities())
        {
            if (existing.TryGetValue(cap.CapabilityKey, out var row))
            {
                row.Name = cap.Name; row.Domain = cap.Domain; row.Description = cap.Description;
                row.ModuleKeysJson = cap.ModuleKeysJson; row.Maturity = cap.Maturity;
            }
            else db.Capabilities.Add(cap);
        }
    }

    private static async Task SeedModules(OnboardingDbContext db, CancellationToken ct)
    {
        var existing = await db.ModuleCatalog.ToDictionaryAsync(m => m.ModuleKey, ct);
        foreach (var mod in CatalogueSeed.Modules())
        {
            if (existing.TryGetValue(mod.ModuleKey, out var row))
            {
                row.Name = mod.Name; row.Category = mod.Category; row.Version = mod.Version;
                row.RequiresMssql = mod.RequiresMssql; row.DependenciesJson = mod.DependenciesJson;
                row.IncompatibleModulesJson = mod.IncompatibleModulesJson;
                row.ApisJson = mod.ApisJson; row.EventsJson = mod.EventsJson;
                row.RolesJson = mod.RolesJson; row.InfrastructureJson = mod.InfrastructureJson;
                row.SecurityLevel = mod.SecurityLevel; row.TrainingJson = mod.TrainingJson;
                row.Maturity = mod.Maturity; row.ProductionStatus = mod.ProductionStatus;
                row.UpdatedAt = DateTime.UtcNow;
            }
            else db.ModuleCatalog.Add(mod);
        }
    }

    private static async Task SeedTemplates(OnboardingDbContext db, DsmHasher hasher, CancellationToken ct)
    {
        var existing = await db.Templates.ToDictionaryAsync(t => t.TemplateKey, ct);
        foreach (var tpl in CatalogueSeed.Templates())
        {
            tpl.ContentHash = hasher.HashJson(
                $"{{\"capabilities\":{tpl.CapabilitiesJson},\"definition\":{tpl.DefinitionJson},\"topology\":\"{tpl.DatabaseTopology}\"}}");
            if (existing.TryGetValue(tpl.TemplateKey, out var row))
            {
                row.Name = tpl.Name; row.Category = tpl.Category; row.Layer = tpl.Layer;
                row.ParentTemplateKey = tpl.ParentTemplateKey; row.EntityKindsJson = tpl.EntityKindsJson;
                row.CapabilitiesJson = tpl.CapabilitiesJson; row.DatabaseTopology = tpl.DatabaseTopology;
                row.SecurityTier = tpl.SecurityTier; row.JurisdictionKey = tpl.JurisdictionKey;
                row.ApprovalChainJson = tpl.ApprovalChainJson; row.TrainingJson = tpl.TrainingJson;
                row.DefinitionJson = tpl.DefinitionJson; row.IsGolden = tpl.IsGolden;
                row.Status = tpl.Status; row.ContentHash = tpl.ContentHash;
                row.UpdatedAt = DateTime.UtcNow;
            }
            else db.Templates.Add(tpl);
        }
    }

    private static async Task SeedJurisdictions(OnboardingDbContext db, CancellationToken ct)
    {
        var existing = await db.JurisdictionPacks.ToDictionaryAsync(j => j.JurisdictionKey, ct);
        foreach (var pack in CatalogueSeed.Jurisdictions())
        {
            if (existing.TryGetValue(pack.JurisdictionKey, out var row))
            {
                row.Name = pack.Name; row.KycJson = pack.KycJson; row.KybJson = pack.KybJson;
                row.AmlJson = pack.AmlJson; row.PrivacyJson = pack.PrivacyJson;
                row.DataResidencyJson = pack.DataResidencyJson; row.RetentionJson = pack.RetentionJson;
                row.SanctionsJson = pack.SanctionsJson; row.IdentifiersJson = pack.IdentifiersJson;
                row.ReportingJson = pack.ReportingJson;
                row.DocumentRequirementsJson = pack.DocumentRequirementsJson;
            }
            else db.JurisdictionPacks.Add(pack);
        }
    }

    private static async Task SeedPolicies(OnboardingDbContext db, CancellationToken ct)
    {
        var existing = await db.Policies.ToDictionaryAsync(p => p.PolicyKey, ct);
        foreach (var pol in CatalogueSeed.Policies())
        {
            if (existing.TryGetValue(pol.PolicyKey, out var row))
            {
                row.Name = pol.Name; row.Phase = pol.Phase; row.RuleJson = pol.RuleJson;
                row.Decision = pol.Decision; row.Reason = pol.Reason;
                row.Severity = pol.Severity; row.Enabled = true;
            }
            else db.Policies.Add(pol);
        }
    }
}
