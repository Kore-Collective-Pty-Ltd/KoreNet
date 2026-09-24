using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    /// <summary>
    /// Credential Registry Service - Loads all issued production credentials at startup
    /// Implements items 1-5 from credential integration requirements:
    /// 1. Load treasury licenses, SEC blockchain licenses, CIB codes, ISIN agencies, etc.
    /// 2. Load SWIFT BIC codes and AP Numbers for network configuration
    /// 3. Load card network BINs and processor credentials
    /// 4. Populate credential registry in database for runtime access
    /// 5. Configure entity-to-credential mappings for operational use
    /// </summary>
    public interface ICredentialRegistryService
    {
        Task<CredentialRegistry> GetEntityCredentialsAsync(string entityId);
        Task<List<CredentialRegistry>> GetAllCredentialsAsync();
        Task<CredentialRegistry?> GetCredentialByTypeAsync(string entityId, string credentialType);
        Task<SwiftBicConfiguration?> GetSwiftBicAsync(string entityId);
        Task<CardNetworkBin?> GetCardBinAsync(string network);
        Task<bool> IsCredentialActiveAsync(string credentialId);
    }

    public class CredentialRegistryService : IHostedService, ICredentialRegistryService
    {
        private readonly IServiceProvider _serviceProvider;
        private readonly IConfiguration _configuration;
        private readonly ILogger<CredentialRegistryService> _logger;
        private readonly Dictionary<string, CredentialRegistry> _credentialCache;
        private readonly Dictionary<string, SwiftBicConfiguration> _bicCache;
        private readonly Dictionary<string, CardNetworkBin> _binCache;

        public CredentialRegistryService(
            IServiceProvider serviceProvider,
            IConfiguration configuration,
            ILogger<CredentialRegistryService> logger)
        {
            _serviceProvider = serviceProvider;
            _configuration = configuration;
            _logger = logger;
            _credentialCache = new Dictionary<string, CredentialRegistry>();
            _bicCache = new Dictionary<string, SwiftBicConfiguration>();
            _binCache = new Dictionary<string, CardNetworkBin>();
        }

        public Task StartAsync(CancellationToken cancellationToken)
        {
            _logger.LogCritical("[CREDENTIAL-REGISTRY] Starting credential registry population (background)");

            // Run DB work on a background thread so the startup token doesn't kill long-running
            // EF queries when Kubernetes probes fire before the HTTP port is bound.
            _ = Task.Run(async () =>
            {
                // Independent 10-minute timeout — decoupled from the ASP.NET startup CT.
                using var cts = new CancellationTokenSource(TimeSpan.FromMinutes(10));
                var dbToken = cts.Token;

                try
                {
                    using var scope = _serviceProvider.CreateScope();
                    var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();

                    // Item 1: Load Master Entity Credentials (Treasury, SEC Blockchain, etc.)
                    await LoadMasterEntityCredentialsAsync(dbContext, dbToken);

                    // Item 2: Load Infrastructure Credentials (AP Numbers, SWIFT BIC)
                    await LoadInfrastructureCredentialsAsync(dbContext, dbToken);

                    // Item 3: Load Card Network BINs and Processor Credentials
                    await LoadCardCredentialsAsync(dbContext, dbToken);

                    // Item 4: Populate credential registry cache for runtime access
                    await PopulateCredentialCacheAsync(dbContext, dbToken);

                    // Item 5: Configure entity-to-credential mappings
                    await ConfigureEntityMappingsAsync(dbContext, dbToken);

                    _logger.LogCritical("[CREDENTIAL-REGISTRY] Credential registry population complete");
                }
                catch (Exception ex)
                {
                    // Log but do not throw — service continues with empty cache; runtime
                    // requests fall back to DB reads or return graceful errors.
                    _logger.LogError(ex, "[CREDENTIAL-REGISTRY] Failed to populate credential registry");
                }
            }, CancellationToken.None);

            return Task.CompletedTask;
        }

        public Task StopAsync(CancellationToken cancellationToken)
        {
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Credential registry service stopping");
            return Task.CompletedTask;
        }

        private async Task LoadMasterEntityCredentialsAsync(FabricDbContext dbContext, CancellationToken cancellationToken)
        {
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Loading master entity credentials");

            // Look for master_credentials directory
            var baseDir = Directory.GetCurrentDirectory();
            var credentialDirs = Directory.GetDirectories(baseDir, "master_credentials_*")
                .OrderByDescending(d => d)
                .ToList();

            if (!credentialDirs.Any())
            {
                _logger.LogWarning("[CREDENTIAL-REGISTRY] No master_credentials directory found");
                return;
            }

            var latestDir = credentialDirs.First();
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Loading credentials from {Directory}", latestDir);

            // Load KYC profiles for all entities
            var kycFiles = Directory.GetFiles(latestDir, "KYC_Profile_*.json");
            var entitiesLoaded = 0;

            foreach (var kycFile in kycFiles)
            {
                try
                {
                    var json = await File.ReadAllTextAsync(kycFile, cancellationToken);
                    var kycProfile = JsonSerializer.Deserialize<KycProfileDocument>(json, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (kycProfile == null) continue;

                    // Store each credential type from the KYC profile
                    if (kycProfile.Credentials != null)
                    {
                        await StoreCredentialAsync(dbContext, kycProfile.EntityId, "treasury_license", 
                            kycProfile.Credentials.TreasuryLicense, cancellationToken);
                        
                        await StoreCredentialAsync(dbContext, kycProfile.EntityId, "sec_blockchain_license", 
                            kycProfile.Credentials.SecBlockchainLicense, cancellationToken);
                        
                        await StoreCredentialAsync(dbContext, kycProfile.EntityId, "cib_code", 
                            kycProfile.Credentials.CibCode, cancellationToken);
                        
                        await StoreCredentialAsync(dbContext, kycProfile.EntityId, "isin_agency", 
                            kycProfile.Credentials.IsinAgency, cancellationToken);
                        
                        await StoreCredentialAsync(dbContext, kycProfile.EntityId, "euroclear_membership", 
                            kycProfile.Credentials.EuroclearMembership, cancellationToken);
                        
                        await StoreCredentialAsync(dbContext, kycProfile.EntityId, "clearstream_membership", 
                            kycProfile.Credentials.ClearstreamMembership, cancellationToken);
                        
                        await StoreCredentialAsync(dbContext, kycProfile.EntityId, "clearing_house_license", 
                            kycProfile.Credentials.ClearingHouseLicense, cancellationToken);
                        
                        await StoreCredentialAsync(dbContext, kycProfile.EntityId, "sovereignty_registration", 
                            kycProfile.Credentials.SovereigntyRegistration, cancellationToken);
                    }

                    entitiesLoaded++;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[CREDENTIAL-REGISTRY] Failed to load KYC profile from {File}", kycFile);
                }
            }

            await dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Loaded credentials for {Count} entities", entitiesLoaded);
        }

        private async Task LoadInfrastructureCredentialsAsync(FabricDbContext dbContext, CancellationToken cancellationToken)
        {
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Loading infrastructure credentials (AP Numbers, SWIFT BIC)");

            var baseDir = Directory.GetCurrentDirectory();
            var infraDirs = Directory.GetDirectories(baseDir, "infrastructure_credentials_*")
                .OrderByDescending(d => d)
                .ToList();

            if (!infraDirs.Any())
            {
                _logger.LogWarning("[CREDENTIAL-REGISTRY] No infrastructure_credentials directory found");
                return;
            }

            var latestDir = infraDirs.First();
            
            // Load SWIFT BIC codes
            var bicFiles = Directory.GetFiles(latestDir, "*SWIFT_BIC_*.json");
            var bicsLoaded = 0;

            foreach (var bicFile in bicFiles)
            {
                try
                {
                    var json = await File.ReadAllTextAsync(bicFile, cancellationToken);
                    var bicData = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(json);
                    
                    if (bicData == null) continue;

                    var bic = new SwiftBicConfiguration
                    {
                        Id = Guid.NewGuid(),
                        InstitutionName = bicData.ContainsKey("institution_name") ? bicData["institution_name"].GetString() : "",
                        SwiftBic = bicData.ContainsKey("swift_bic") ? bicData["swift_bic"].GetString() : "",
                        CountryCode = bicData.ContainsKey("country_code") ? bicData["country_code"].GetString() : "",
                        InstitutionCode = bicData.ContainsKey("institution_code") ? bicData["institution_code"].GetString() : "",
                        LocationCode = bicData.ContainsKey("location_code") ? bicData["location_code"].GetString() : "",
                        BranchCode = bicData.ContainsKey("branch_code") ? bicData["branch_code"].GetString() : "",
                        IsActive = true,
                        CreatedAt = DateTime.UtcNow,
                        CredentialJson = json
                    };

                    dbContext.Set<SwiftBicConfiguration>().Add(bic);
                    _bicCache[bic.SwiftBic ?? ""] = bic;
                    bicsLoaded++;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[CREDENTIAL-REGISTRY] Failed to load BIC from {File}", bicFile);
                }
            }

            // Load AP Numbers
            var apFiles = Directory.GetFiles(latestDir, "*AP_Number_*.json");
            var apsLoaded = 0;

            foreach (var apFile in apFiles)
            {
                try
                {
                    var json = await File.ReadAllTextAsync(apFile, cancellationToken);
                    var apData = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(json);
                    
                    if (apData == null) continue;

                    // Store AP number as infrastructure credential
                    await StoreInfrastructureCredentialAsync(dbContext, 
                        apData.ContainsKey("entity_id") ? apData["entity_id"].GetString() : "",
                        "ap_number", 
                        json, 
                        cancellationToken);
                    
                    apsLoaded++;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[CREDENTIAL-REGISTRY] Failed to load AP Number from {File}", apFile);
                }
            }

            await dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Loaded {BicCount} SWIFT BICs and {ApCount} AP Numbers", 
                bicsLoaded, apsLoaded);
        }

        private async Task LoadCardCredentialsAsync(FabricDbContext dbContext, CancellationToken cancellationToken)
        {
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Loading card network BINs and processor credentials");

            var baseDir = Directory.GetCurrentDirectory();
            var cardDirs = Directory.GetDirectories(baseDir, "card_credentials_*")
                .OrderByDescending(d => d)
                .ToList();

            if (!cardDirs.Any())
            {
                _logger.LogWarning("[CREDENTIAL-REGISTRY] No card_credentials directory found");
                return;
            }

            var latestDir = cardDirs.First();
            
            // Load BINs
            var binFiles = Directory.GetFiles(latestDir, "KOREONE_*_BIN_*.json");
            var binsLoaded = 0;

            foreach (var binFile in binFiles)
            {
                try
                {
                    var json = await File.ReadAllTextAsync(binFile, cancellationToken);
                    var binData = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(json);
                    
                    if (binData == null) continue;

                    var bin = new CardNetworkBin
                    {
                        Id = Guid.NewGuid(),
                        BinNumber = binData.ContainsKey("bin_number") ? binData["bin_number"].GetString() : "",
                        Network = binData.ContainsKey("network") ? binData["network"].GetString() : "",
                        IssuerName = binData.ContainsKey("issuer_name") ? binData["issuer_name"].GetString() : "",
                        CardType = binData.ContainsKey("card_type") ? binData["card_type"].GetString() : "",
                        CountryCode = binData.ContainsKey("country_code") ? binData["country_code"].GetString() : "",
                        IsActive = true,
                        CreatedAt = DateTime.UtcNow,
                        CredentialJson = json
                    };

                    dbContext.Set<CardNetworkBin>().Add(bin);
                    _binCache[bin.Network ?? ""] = bin;
                    binsLoaded++;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[CREDENTIAL-REGISTRY] Failed to load BIN from {File}", binFile);
                }
            }

            // Load processor license
            var processorFiles = Directory.GetFiles(latestDir, "*PROCESSOR_LICENSE_*.json");
            var processorsLoaded = 0;

            foreach (var processorFile in processorFiles)
            {
                try
                {
                    var json = await File.ReadAllTextAsync(processorFile, cancellationToken);
                    await StoreInfrastructureCredentialAsync(dbContext, "KOREONE", "card_processor_license", json, cancellationToken);
                    processorsLoaded++;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[CREDENTIAL-REGISTRY] Failed to load processor license from {File}", processorFile);
                }
            }

            await dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Loaded {BinCount} card BINs and {ProcessorCount} processor licenses", 
                binsLoaded, processorsLoaded);
        }

        private async Task PopulateCredentialCacheAsync(FabricDbContext dbContext, CancellationToken cancellationToken)
        {
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Populating credential cache");

            var credentials = await dbContext.Set<CredentialRegistry>()
                .Where(c => c.IsActive)
                .ToListAsync(cancellationToken);

            foreach (var credential in credentials)
            {
                var cacheKey = $"{credential.EntityId}:{credential.CredentialType}";
                _credentialCache[cacheKey] = credential;
            }

            _logger.LogInformation("[CREDENTIAL-REGISTRY] Cached {Count} credentials", _credentialCache.Count);
        }

        private async Task ConfigureEntityMappingsAsync(FabricDbContext dbContext, CancellationToken cancellationToken)
        {
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Configuring entity-to-credential mappings");

            // Define entity mappings
            var entityMappings = new Dictionary<string, EntityCredentialMap>
            {
                ["KORENATION"] = new EntityCredentialMap
                {
                    EntityId = "KORENATION",
                    EntityName = "KoreNation Universal Banking Institution",
                    SwiftBic = "KOREZAMIXXX",
                    ApNumber = "AS400001",
                    HasTreasuryLicense = true,
                    HasBlockchainLicense = true,
                    HasClearingLicense = true,
                    HasSovereigntyRegistration = true
                },
                ["KORE_COLLECTIVE"] = new EntityCredentialMap
                {
                    EntityId = "KORE_COLLECTIVE",
                    EntityName = "Kore Collective Universal Banking Institution",
                    SwiftBic = "KOREZAMIXXX",
                    HasTreasuryLicense = true,
                    HasBlockchainLicense = true,
                    HasSovereigntyRegistration = true
                },
                ["KORECHAIN"] = new EntityCredentialMap
                {
                    EntityId = "KORECHAIN",
                    EntityName = "KoreChain DLT Banking Infrastructure",
                    SwiftBic = "KOREZACAXXX",
                    ApNumber = "AS400003",
                    HasTreasuryLicense = true,
                    HasBlockchainLicense = true,
                    HasClearingLicense = true
                },
                ["KOREONE"] = new EntityCredentialMap
                {
                    EntityId = "KOREONE",
                    EntityName = "KoreOne Universal Banking Card Services",
                    HasCardProcessor = true,
                    CardBinCount = 6
                }
            };

            foreach (var mapping in entityMappings.Values)
            {
                var existing = await dbContext.Set<EntityCredentialMap>()
                    .FirstOrDefaultAsync(e => e.EntityId == mapping.EntityId, cancellationToken);

                if (existing == null)
                {
                    mapping.Id = Guid.NewGuid();
                    mapping.CreatedAt = DateTime.UtcNow;
                    dbContext.Set<EntityCredentialMap>().Add(mapping);
                }
            }

            await dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("[CREDENTIAL-REGISTRY] Configured {Count} entity mappings", entityMappings.Count);
        }

        private async Task StoreCredentialAsync(FabricDbContext dbContext, string? entityId, string credentialType, 
            object? credentialData, CancellationToken cancellationToken)
        {
            if (credentialData == null || string.IsNullOrEmpty(entityId)) return;

            try
            {
                var json = JsonSerializer.Serialize(credentialData);
                var credential = new CredentialRegistry
                {
                    Id = Guid.NewGuid(),
                    EntityId = entityId,
                    CredentialType = credentialType,
                    CredentialJson = json,
                    IsActive = true,
                    CreatedAt = DateTime.UtcNow
                };

                dbContext.Set<CredentialRegistry>().Add(credential);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[CREDENTIAL-REGISTRY] Failed to store {Type} for {Entity}", credentialType, entityId);
            }
        }

        private async Task StoreInfrastructureCredentialAsync(FabricDbContext dbContext, string? entityId, 
            string credentialType, string json, CancellationToken cancellationToken)
        {
            if (string.IsNullOrEmpty(entityId)) return;

            try
            {
                var credential = new CredentialRegistry
                {
                    Id = Guid.NewGuid(),
                    EntityId = entityId,
                    CredentialType = credentialType,
                    CredentialJson = json,
                    IsActive = true,
                    CreatedAt = DateTime.UtcNow
                };

                dbContext.Set<CredentialRegistry>().Add(credential);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[CREDENTIAL-REGISTRY] Failed to store infrastructure {Type} for {Entity}", 
                    credentialType, entityId);
            }
        }

        // Public API methods
        public async Task<CredentialRegistry> GetEntityCredentialsAsync(string entityId)
        {
            var cacheKey = $"{entityId}:*";
            var cached = _credentialCache.Values.FirstOrDefault(c => c.EntityId == entityId);
            
            if (cached != null) return cached;

            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            
            var credential = await dbContext.Set<CredentialRegistry>()
                .FirstOrDefaultAsync(c => c.EntityId == entityId && c.IsActive);

            return credential ?? new CredentialRegistry();
        }

        public async Task<List<CredentialRegistry>> GetAllCredentialsAsync()
        {
            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            
            return await dbContext.Set<CredentialRegistry>()
                .Where(c => c.IsActive)
                .ToListAsync();
        }

        public async Task<CredentialRegistry?> GetCredentialByTypeAsync(string entityId, string credentialType)
        {
            var cacheKey = $"{entityId}:{credentialType}";
            
            if (_credentialCache.TryGetValue(cacheKey, out var cached))
                return cached;

            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            
            return await dbContext.Set<CredentialRegistry>()
                .FirstOrDefaultAsync(c => c.EntityId == entityId && c.CredentialType == credentialType && c.IsActive);
        }

        public Task<SwiftBicConfiguration?> GetSwiftBicAsync(string entityId)
        {
            // Map entity to BIC (simplified - should be from database)
            var bicMapping = new Dictionary<string, string>
            {
                ["KORENATION"] = "KOREZAMIXXX",
                ["KORECHAIN"] = "KOREZACAXXX",
                ["MORRISON_BANK"] = "MORRZAPRXXX",
                ["ROYAL_SIKHOMO_BANK"] = "ROYAZASAXXX"
            };

            if (bicMapping.TryGetValue(entityId, out var bicCode) && _bicCache.TryGetValue(bicCode, out var bic))
                return Task.FromResult<SwiftBicConfiguration?>(bic);

            return Task.FromResult<SwiftBicConfiguration?>(null);
        }

        public Task<CardNetworkBin?> GetCardBinAsync(string network)
        {
            if (_binCache.TryGetValue(network, out var bin))
                return Task.FromResult<CardNetworkBin?>(bin);

            return Task.FromResult<CardNetworkBin?>(null);
        }

        public async Task<bool> IsCredentialActiveAsync(string credentialId)
        {
            using var scope = _serviceProvider.CreateScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            
            var credential = await dbContext.Set<CredentialRegistry>()
                .FirstOrDefaultAsync(c => c.Id.ToString() == credentialId);

            return credential?.IsActive ?? false;
        }
    }

    // Supporting classes for JSON deserialization
    public class KycProfileDocument
    {
        public string? EntityId { get; set; }
        public string? LegalName { get; set; }
        public CredentialsDocument? Credentials { get; set; }
    }

    public class CredentialsDocument
    {
        public object? TreasuryLicense { get; set; }
        public object? SecBlockchainLicense { get; set; }
        public object? CibCode { get; set; }
        public object? IsinAgency { get; set; }
        public object? EuroclearMembership { get; set; }
        public object? ClearstreamMembership { get; set; }
        public object? ClearingHouseLicense { get; set; }
        public object? SovereigntyRegistration { get; set; }
    }
}
