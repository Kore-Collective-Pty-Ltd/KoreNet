using System.Text.Json;
using KoreNet.Config.Services;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.Shared.Contracts.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 1 — Institution Registration.
/// Creates STANLIB institutional record and registers every bank in the BIC directory
/// as a full InstitutionRecord. Uses IBankProfileRegistry to load all bank profiles
/// from the /config/banks YAML directory.
/// </summary>
public sealed class S01_InstitutionRegistrationExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.InstitutionRegistration;
    public int Order => 1;

    private readonly IInstitutionRepository _institutionRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly IBankProfileRegistry _bankProfileRegistry;
    private readonly ILogger<S01_InstitutionRegistrationExecutor> _logger;

    public S01_InstitutionRegistrationExecutor(
        IInstitutionRepository institutionRepo,
        IGenesisAuditRepository auditRepo,
        IBankProfileRegistry bankProfileRegistry,
        ILogger<S01_InstitutionRegistrationExecutor> logger)
    {
        _institutionRepo = institutionRepo;
        _auditRepo = auditRepo;
        _bankProfileRegistry = bankProfileRegistry;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 1: Registering STANLIB institution and all BIC directory institutions");

        var entitiesCreated = 0;
        Guid stanlibId;

        // 1) Register STANLIB (idempotent)
        var existing = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (existing is not null)
        {
            _logger.LogInformation("STANLIB institution already exists: {Id}", existing.Id);
            context.InstitutionId = existing.Id;
            stanlibId = existing.Id;

            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "InstitutionAlreadyExists", "InstitutionRecord", existing.Id,
                "STANLIB", true,
                JsonSerializer.Serialize(new { institutionId = existing.Id }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);
        }
        else
        {
            var institution = InstitutionRecord.Create(
                context.TenantId,
                "STANLIB",
                "South Africa",
                InstitutionType.AssetManager);

            institution.RegisterInSystem(
                governance: true,
                treasury: true,
                vault: true,
                router: true,
                ledger: true,
                compliance: true,
                pulse: true);

            institution.SetMetadata(JsonSerializer.Serialize(new
            {
                type = "Asset Manager / Investment Institution",
                country = "South Africa",
                registeredSystems = new[]
                {
                    "KoreGovernance", "KoreTreasury", "KoreVault",
                    "KoreRouter", "KoreLedger", "KoreCompliance", "KorePulse"
                },
                registeredAt = DateTime.UtcNow
            }));

            await _institutionRepo.AddAsync(institution, ct);
            await _institutionRepo.SaveChangesAsync(ct);

            context.InstitutionId = institution.Id;
            stanlibId = institution.Id;

            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "InstitutionCreated", "InstitutionRecord", institution.Id,
                "STANLIB", true,
                JsonSerializer.Serialize(new
                {
                    institutionId = institution.Id,
                    name = "STANLIB",
                    country = "South Africa",
                    type = "AssetManager"
                }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);

            entitiesCreated++;
        }

        // 2) Register every bank in the BIC directory
        var allProfiles = _bankProfileRegistry.GetAllProfiles();
        _logger.LogInformation("BIC directory contains {Count} bank profiles", allProfiles.Count);

        foreach (var profile in allProfiles)
        {
            var bankName = profile.BankName;
            if (string.IsNullOrWhiteSpace(bankName))
            {
                _logger.LogWarning("Skipping BIC entry with empty BankName (code: {Code})", profile.BankCode);
                continue;
            }

            var existingBank = await _institutionRepo.GetByNameAsync(bankName, ct);
            if (existingBank is not null)
            {
                _logger.LogInformation("Bank {Name} already exists: {Id}", bankName, existingBank.Id);
                continue;
            }

            var country = ResolveCountryName(profile.Jurisdiction.Country);
            var institutionType = ResolveInstitutionType(profile);

            var bankInstitution = InstitutionRecord.Create(
                context.TenantId, bankName, country, institutionType);

            bankInstitution.RegisterInSystem(
                governance: true,
                treasury: true,
                vault: false,
                router: true,
                ledger: true,
                compliance: true,
                pulse: true);

            bankInstitution.SetMetadata(JsonSerializer.Serialize(new
            {
                bankCode = profile.BankCode,
                swiftBic = profile.SwiftCode,
                type = institutionType.ToString(),
                country,
                countryCode = profile.Jurisdiction.Country,
                region = profile.Jurisdiction.Region,
                regulator = profile.Jurisdiction.Regulator,
                baseCurrency = profile.LedgerModel.BaseCurrency,
                ledgerModelType = profile.LedgerModel.Type,
                vaultType = profile.Integration.VaultType,
                complianceLevel = profile.Integration.ComplianceLevel,
                registeredSystems = new[]
                {
                    "KoreGovernance", "KoreTreasury",
                    "KoreRouter", "KoreLedger", "KoreCompliance", "KorePulse"
                },
                registeredAt = DateTime.UtcNow
            }));

            await _institutionRepo.AddAsync(bankInstitution, ct);
            await _institutionRepo.SaveChangesAsync(ct);

            await _auditRepo.AddAsync(GenesisAuditEntry.Create(
                context.TenantId, context.RunId, Section,
                "BicInstitutionCreated", "InstitutionRecord", bankInstitution.Id,
                bankName, true,
                JsonSerializer.Serialize(new
                {
                    institutionId = bankInstitution.Id,
                    bankCode = profile.BankCode,
                    swiftBic = profile.SwiftCode,
                    name = bankName,
                    country,
                    type = institutionType.ToString()
                }),
                context.CorrelationId), ct);
            await _auditRepo.SaveChangesAsync(ct);

            entitiesCreated++;
            _logger.LogInformation("BIC institution {Name} ({Code}/{Swift}) registered as {Id}",
                bankName, profile.BankCode, profile.SwiftCode, bankInstitution.Id);
        }

        _logger.LogInformation(
            "Section 1 complete: STANLIB + {BicCount} BIC directory institutions ({Created} new entities)",
            allProfiles.Count, entitiesCreated);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = entitiesCreated,
            DetailJson = JsonSerializer.Serialize(new
            {
                stanlibId,
                bicDirectoryCount = allProfiles.Count,
                newEntities = entitiesCreated
            })
        };
    }

    /// <summary>
    /// Maps a BankProfile to the appropriate InstitutionType based on its ledger model and vault type.
    /// </summary>
    private static InstitutionType ResolveInstitutionType(BankProfile profile)
    {
        var ledgerType = profile.LedgerModel.Type?.ToUpperInvariant() ?? "";
        var vaultType = profile.Integration.VaultType?.ToUpperInvariant() ?? "";

        return (ledgerType, vaultType) switch
        {
            (_, "CUSTODIAN") => InstitutionType.CustodianBank,
            ("CORRESPONDENT", _) => InstitutionType.Correspondent,
            (_, "CORRESPONDENT") => InstitutionType.Correspondent,
            _ => InstitutionType.Bank
        };
    }

    /// <summary>
    /// Maps ISO 3166-1 alpha-2 country codes to full country names.
    /// </summary>
    private static string ResolveCountryName(string countryCode)
    {
        return countryCode?.ToUpperInvariant() switch
        {
            "ZA" => "South Africa",
            "US" => "United States",
            "GB" => "United Kingdom",
            "DE" => "Germany",
            "FR" => "France",
            "CH" => "Switzerland",
            "JP" => "Japan",
            "CN" => "China",
            "HK" => "Hong Kong",
            "SG" => "Singapore",
            "AU" => "Australia",
            "CA" => "Canada",
            "NL" => "Netherlands",
            "IT" => "Italy",
            "ES" => "Spain",
            "AE" => "United Arab Emirates",
            "SA" => "Saudi Arabia",
            "QA" => "Qatar",
            "KW" => "Kuwait",
            "NZ" => "New Zealand",
            "IN" => "India",
            "BR" => "Brazil",
            "MX" => "Mexico",
            "KR" => "South Korea",
            "TW" => "Taiwan",
            "TH" => "Thailand",
            "MY" => "Malaysia",
            "PH" => "Philippines",
            "ID" => "Indonesia",
            "SE" => "Sweden",
            "NO" => "Norway",
            "DK" => "Denmark",
            "FI" => "Finland",
            "IE" => "Ireland",
            "BE" => "Belgium",
            "AT" => "Austria",
            "PT" => "Portugal",
            "PL" => "Poland",
            "CZ" => "Czech Republic",
            "LU" => "Luxembourg",
            _ => countryCode ?? "Unknown"
        };
    }
}
