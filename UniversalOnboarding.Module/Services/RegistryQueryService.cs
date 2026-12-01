using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>Read/query surface over the Template, Capability, Module, Policy and Jurisdiction registries.</summary>
public class RegistryQueryService
{
    private readonly OnboardingDbContext _db;

    public RegistryQueryService(OnboardingDbContext db) => _db = db;

    public Task<List<TemplateEntity>> ListTemplatesAsync(string? category = null, string? status = null, CancellationToken ct = default)
        => _db.Templates
            .Where(t => category == null || t.Category == category)
            .Where(t => status == null || t.Status == status)
            .OrderBy(t => t.Category).ThenBy(t => t.TemplateKey)
            .ToListAsync(ct);

    public Task<TemplateEntity?> GetTemplateAsync(string key, CancellationToken ct = default)
        => _db.Templates.FirstOrDefaultAsync(t => t.TemplateKey == key, ct);

    public async Task<Dictionary<string, TemplateEntity>> TemplateMapAsync(CancellationToken ct = default)
        => await _db.Templates.ToDictionaryAsync(t => t.TemplateKey, ct);

    public Task<List<CapabilityEntity>> ListCapabilitiesAsync(CancellationToken ct = default)
        => _db.Capabilities.OrderBy(c => c.Domain).ThenBy(c => c.CapabilityKey).ToListAsync(ct);

    public async Task<Dictionary<string, CapabilityEntity>> CapabilityMapAsync(CancellationToken ct = default)
        => await _db.Capabilities.ToDictionaryAsync(c => c.CapabilityKey, ct);

    public Task<List<ModuleCatalogEntity>> ListModulesAsync(string? category = null, string? status = null, CancellationToken ct = default)
        => _db.ModuleCatalog
            .Where(m => category == null || m.Category == category)
            .Where(m => status == null || m.ProductionStatus == status)
            .OrderBy(m => m.Category).ThenBy(m => m.ModuleKey)
            .ToListAsync(ct);

    public async Task<Dictionary<string, ModuleCatalogEntity>> ModuleMapAsync(CancellationToken ct = default)
        => await _db.ModuleCatalog.ToDictionaryAsync(m => m.ModuleKey, ct);

    public Task<List<PolicyEntity>> ListPoliciesAsync(string? phase = null, CancellationToken ct = default)
        => _db.Policies
            .Where(p => phase == null || p.Phase == phase)
            .Where(p => p.Enabled)
            .OrderBy(p => p.PolicyKey)
            .ToListAsync(ct);

    public Task<JurisdictionPackEntity?> GetJurisdictionAsync(string key, CancellationToken ct = default)
        => _db.JurisdictionPacks.FirstOrDefaultAsync(j => j.JurisdictionKey == key, ct);

    public Task<List<JurisdictionPackEntity>> ListJurisdictionsAsync(CancellationToken ct = default)
        => _db.JurisdictionPacks.OrderBy(j => j.JurisdictionKey).ToListAsync(ct);
}
