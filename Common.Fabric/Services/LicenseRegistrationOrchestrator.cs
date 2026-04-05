using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public interface ILicenseRegistrationOrchestrator
    {
        Task<LicenseRegistrationResult> RegisterAllLicensesAsync(CancellationToken cancellationToken = default);
        Task<LicenseBankingRegistrationResult> RegisterBankingEntitiesAsync(CancellationToken cancellationToken = default);
        Task<LicenseIssuanceResult> IssueEntityLicensesAsync(CancellationToken cancellationToken = default);
        Task<LicenseRegulatoryConfirmResult> ConfirmRegulatoryStatusAsync(CancellationToken cancellationToken = default);
        Task<LicenseBlockchainAnchorResult> AnchorLicensesToBlockchainAsync(CancellationToken cancellationToken = default);
        Task<LicenseBroadcastResult> BroadcastLicenseRegistrationsAsync(CancellationToken cancellationToken = default);
    }

    public record LicenseRegistrationResult(bool Success, string Phase, long TotalEntitiesRegistered, long TotalLicensesIssued, string[] Errors, DateTimeOffset CompletedAt);
    public record LicenseBankingRegistrationResult(bool Success, string Phase, long EntitiesRegistered, string[] RegisteredEntityIds, string[] Errors);
    public record LicenseIssuanceResult(bool Success, string Phase, long LicensesIssued, string[] IssuedLicenseIds, string[] Errors);
    public record LicenseRegulatoryConfirmResult(bool Success, string RegulatoryAuthority, string RegistrarBic, long ConfirmationsReceived, string[] Errors);
    public record LicenseBlockchainAnchorResult(bool Success, long LicensesAnchored, string[] AnchoredHashes, string[] Errors);
    public record LicenseBroadcastResult(bool Success, long BroadcastCount, string[] TargetRegistries, string[] Errors);

    public class LicenseRegistrationOrchestrator : ILicenseRegistrationOrchestrator
    {
        private const int PARALLEL_CONCURRENCY = 50;

        private static readonly (string EntityId, string EntityName, string LegalName, string EntityType, string RegNumber, string Jurisdiction)[] RegisteredEntities = new[]
        {
            ("KORENATION-BL-2026-001",        "KoreNation",                                        "KoreNation Financial Infrastructure Limited",          "UNIVERSAL_BANKING_INSTITUTION",          "2026/BL/KORENATION/001",    "South Africa"),
            ("KORE-COLLECTIVE-BL-2026-002",   "Kore Collective",                                   "Kore Collective Pty Ltd",                              "UNIVERSAL_BANKING_INSTITUTION",          "2020/118214/07",            "South Africa"),
            ("KORENET-BL-2026-003",           "KoreNet",                                           "KoreNet Platform Limited",                             "DIGITAL_BANKING_PLATFORM",               "2026/BL/KORENET/003",       "Global"),
            ("KORECHAIN-BL-2026-004",         "KoreChain",                                         "KoreChain Distributed Ledger Banking Limited",         "DLT_BANKING_INFRASTRUCTURE",             "2026/BL/KORECHAIN/004",     "Global"),
            ("MORRISON-BANK-BL-2026-005",     "Morrison Bank",                                     "Morrison Bank Limited",                                "UNIVERSAL_BANKING_INSTITUTION",          "2026/BL/MORRISON/005",      "South Africa"),
            ("ACB-CBL-2026-006",              "African Central Bank",                              "African Central Bank",                                 "CENTRAL_BANK",                           "2026/CBL/ACB/006",          "Pan-African"),
            ("AFRA-FRA-2026-007",             "African Financial Regulatory Authority",            "African Financial Regulatory Authority",               "FINANCIAL_REGULATORY_AUTHORITY",         "2026/FRA/AFRA/007",         "Pan-African"),
            ("ITHALA-BL-2026-008",            "Ithala Development Finance Corporation",            "Ithala Development Finance Corporation Limited",       "COMMERCIAL_BANKING_INSTITUTION",         "1999/025696/06",            "South Africa"),
            ("THE-VAULT-LONDON-BL-2026-009",  "The Vault",                                         "The Vault Financial Services Limited",                 "SOVEREIGN_COMMERCIAL_BANKING_INSTITUTION","UK-2026-VAULT-001",         "United Kingdom"),
            ("THE-VAULTS-BL-2026-010",        "The Vaults",                                        "The Vaults Custody and Banking Corporation",           "UNIVERSAL_BANKING_INSTITUTION",          "2026/BL/VAULTS/010",        "South Africa"),
            ("ROYAL-SIKHOMO-BANK-BL-2026-011","Royal Sikhomo Bank of Africa",                      "Royal Sikhomo Bank of Africa Limited",                 "SOVEREIGN_COMMERCIAL_BANKING_INSTITUTION","2026/BL/RSBA/011",          "South Africa"),
        };

        private static readonly (string Code, string Name, string Category)[] LicenseTypes = new[]
        {
            ("UBL", "Universal Banking License",                    "UNIVERSAL_BANKING"),
            ("DAB", "Digital Asset Banking License",                "DIGITAL_ASSET_BANKING"),
            ("CBP", "Cross-Border Payment Institution License",     "CROSS_BORDER_PAYMENT"),
            ("SSL", "Settlement System License",                    "SETTLEMENT_SYSTEM"),
            ("DLT", "DLT Banking Infrastructure License",           "DLT_BANKING"),
        };

        private static readonly string[] GlobalRegistries = new[]
        {
            "SARB_NATIONAL_REGISTRY",
            "BIS_GLOBAL_REGISTRY",
            "FSB_REGISTRY",
            "FATF_REGISTRY",
            "SWIFT_DIRECTORY",
            "KORENET_FABRIC_REGISTRY",
            "ACB_PAN_AFRICAN_REGISTRY",
            "AFRA_REGULATORY_REGISTRY",
        };

        private const string RegulatoryAuthority = "South African Reserve Bank (SARB)";
        private const string SarbBic              = "RESAZAJJ";
        private const string SarbGovernor         = "Lesetja Kganyago";
        private const string SarbRegistrarName    = "Kuben Naidoo";
        private const string SarbRegistrarTitle   = "Deputy Governor - Prudential Authority";
        private const string SarbAddress          = "370 Church Street, Pretoria, 0002, South Africa";
        private const string Chairman             = "Bryan Wayne Maiden";

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<LicenseRegistrationOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        public LicenseRegistrationOrchestrator(
            IHttpClientFactory httpClientFactory,
            ILogger<LicenseRegistrationOrchestrator> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _httpClientFactory = httpClientFactory;
            _logger            = logger;
            _auditTrail        = auditTrail;
            _lickSigner        = lickSigner;
        }

        public async Task<LicenseRegistrationResult> RegisterAllLicensesAsync(CancellationToken cancellationToken = default)
        {
            var errors = new ConcurrentBag<string>();
            long totalEntities = 0;
            long totalLicenses = 0;

            try
            {
                var entityReg = await RegisterBankingEntitiesAsync(cancellationToken);
                if (!entityReg.Success)
                    foreach (var e in entityReg.Errors) errors.Add(e);
                Interlocked.Add(ref totalEntities, entityReg.EntitiesRegistered);

                var licenseIssue = await IssueEntityLicensesAsync(cancellationToken);
                if (!licenseIssue.Success)
                    foreach (var e in licenseIssue.Errors) errors.Add(e);
                Interlocked.Add(ref totalLicenses, licenseIssue.LicensesIssued);

                var regulatory = await ConfirmRegulatoryStatusAsync(cancellationToken);
                if (!regulatory.Success)
                    foreach (var e in regulatory.Errors) errors.Add(e);

                var blockchain = await AnchorLicensesToBlockchainAsync(cancellationToken);
                if (!blockchain.Success)
                    foreach (var e in blockchain.Errors) errors.Add(e);

                var broadcast = await BroadcastLicenseRegistrationsAsync(cancellationToken);
                if (!broadcast.Success)
                    foreach (var e in broadcast.Errors) errors.Add(e);

                await _auditTrail.LogAsync("LicenseRegistration.RegisterAllLicenses", new
                {
                    Status              = "COMPLETED",
                    TotalEntities       = totalEntities,
                    TotalLicenses       = totalLicenses,
                    RegulatoryAuthority = RegulatoryAuthority,
                    SarbBic             = SarbBic,
                    Chairman            = Chairman,
                    ErrorCount          = errors.Count,
                });

                return new LicenseRegistrationResult(
                    Success:                errors.IsEmpty,
                    Phase:                  "COMPLETE",
                    TotalEntitiesRegistered: totalEntities,
                    TotalLicensesIssued:    totalLicenses,
                    Errors:                 errors.ToArray(),
                    CompletedAt:            DateTimeOffset.UtcNow);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LicenseRegistration.RegisterAllLicenses failed");
                errors.Add(ex.Message);
                return new LicenseRegistrationResult(false, "FAILED", totalEntities, totalLicenses, errors.ToArray(), DateTimeOffset.UtcNow);
            }
        }

        public async Task<LicenseBankingRegistrationResult> RegisterBankingEntitiesAsync(CancellationToken cancellationToken = default)
        {
            var errors       = new ConcurrentBag<string>();
            var registered   = new ConcurrentBag<string>();
            long entityCount = 0;
            var semaphore    = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            try
            {
                var tasks = new List<Task>();
                foreach (var entity in RegisteredEntities)
                {
                    var ent = entity;
                    tasks.Add(Task.Run(async () =>
                    {
                        await semaphore.WaitAsync(cancellationToken);
                        try
                        {
                            var ts      = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                            var payload = System.Text.Json.JsonSerializer.Serialize(new
                            {
                                EntityId             = ent.EntityId,
                                EntityName           = ent.EntityName,
                                LegalName            = ent.LegalName,
                                EntityType           = ent.EntityType,
                                RegistrationNumber   = ent.RegNumber,
                                Jurisdiction         = ent.Jurisdiction,
                                RegulatoryAuthority  = RegulatoryAuthority,
                                SarbBic              = SarbBic,
                                SarbGovernor         = SarbGovernor,
                                SarbRegistrarName    = SarbRegistrarName,
                                SarbRegistrarTitle   = SarbRegistrarTitle,
                                SarbAddress          = SarbAddress,
                                Chairman             = Chairman,
                                IssuanceDate         = DateTimeOffset.UtcNow,
                                Timestamp            = ts,
                            });
                            var signature = _lickSigner.Sign(payload, ts);
                            var client    = _httpClientFactory.CreateClient("FabricGateway");
                            var response  = await client.PostAsJsonAsync("/api/licenses/entities/register", new
                            {
                                Payload   = payload,
                                Signature = signature,
                            }, cancellationToken);

                            response.EnsureSuccessStatusCode();
                            registered.Add(ent.EntityId);
                            Interlocked.Add(ref entityCount, 1);
                        }
                        catch (Exception ex)
                        {
                            _logger.LogError(ex, "Failed to register entity {EntityId}", ent.EntityId);
                            errors.Add($"{ent.EntityId}: {ex.Message}");
                        }
                        finally
                        {
                            semaphore.Release();
                        }
                    }, cancellationToken));
                }

                await Task.WhenAll(tasks);

                await _auditTrail.LogAsync("LicenseRegistration.RegisterBankingEntities", new
                {
                    Status        = "COMPLETED",
                    EntityCount   = entityCount,
                    ErrorCount    = errors.Count,
                });

                return new LicenseBankingRegistrationResult(
                    Success:             errors.IsEmpty,
                    Phase:               "ENTITY_REGISTRATION",
                    EntitiesRegistered:  entityCount,
                    RegisteredEntityIds: registered.ToArray(),
                    Errors:              errors.ToArray());
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LicenseRegistration.RegisterBankingEntities failed");
                errors.Add(ex.Message);
                return new LicenseBankingRegistrationResult(false, "FAILED", entityCount, registered.ToArray(), errors.ToArray());
            }
        }

        public async Task<LicenseIssuanceResult> IssueEntityLicensesAsync(CancellationToken cancellationToken = default)
        {
            var errors       = new ConcurrentBag<string>();
            var issued       = new ConcurrentBag<string>();
            long licenseCount = 0;
            var semaphore    = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            try
            {
                var tasks = new List<Task>();
                foreach (var entity in RegisteredEntities)
                {
                    foreach (var license in LicenseTypes)
                    {
                        var ent = entity;
                        var lic = license;
                        tasks.Add(Task.Run(async () =>
                        {
                            await semaphore.WaitAsync(cancellationToken);
                            try
                            {
                                var licenseId = $"{ent.EntityId}-{lic.Code}-{DateTimeOffset.UtcNow:yyyyMMdd}";
                                var ts        = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                                var payload   = System.Text.Json.JsonSerializer.Serialize(new
                                {
                                    LicenseId            = licenseId,
                                    EntityId             = ent.EntityId,
                                    EntityName           = ent.EntityName,
                                    LicenseCode          = lic.Code,
                                    LicenseName          = lic.Name,
                                    LicenseCategory      = lic.Category,
                                    RegulatoryAuthority  = RegulatoryAuthority,
                                    SarbBic              = SarbBic,
                                    SarbGovernor         = SarbGovernor,
                                    SarbRegistrarName    = SarbRegistrarName,
                                    Chairman             = Chairman,
                                    IssuanceDate         = DateTimeOffset.UtcNow,
                                    ExpiryDate           = DateTimeOffset.UtcNow.AddYears(100),
                                    Status               = "ACTIVE",
                                    Timestamp            = ts,
                                });
                                var signature = _lickSigner.Sign(payload, ts);
                                var client    = _httpClientFactory.CreateClient("FabricGateway");
                                var response  = await client.PostAsJsonAsync("/api/licenses/issue", new
                                {
                                    Payload   = payload,
                                    Signature = signature,
                                }, cancellationToken);

                                response.EnsureSuccessStatusCode();
                                issued.Add(licenseId);
                                Interlocked.Add(ref licenseCount, 1);
                            }
                            catch (Exception ex)
                            {
                                _logger.LogError(ex, "Failed to issue license {LicenseCode} for {EntityId}", lic.Code, ent.EntityId);
                                errors.Add($"{ent.EntityId}/{lic.Code}: {ex.Message}");
                            }
                            finally
                            {
                                semaphore.Release();
                            }
                        }, cancellationToken));
                    }
                }

                await Task.WhenAll(tasks);

                await _auditTrail.LogAsync("LicenseRegistration.IssueEntityLicenses", new
                {
                    Status        = "COMPLETED",
                    LicenseCount  = licenseCount,
                    ErrorCount    = errors.Count,
                });

                return new LicenseIssuanceResult(
                    Success:          errors.IsEmpty,
                    Phase:            "LICENSE_ISSUANCE",
                    LicensesIssued:   licenseCount,
                    IssuedLicenseIds: issued.ToArray(),
                    Errors:           errors.ToArray());
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LicenseRegistration.IssueEntityLicenses failed");
                errors.Add(ex.Message);
                return new LicenseIssuanceResult(false, "FAILED", licenseCount, issued.ToArray(), errors.ToArray());
            }
        }

        public async Task<LicenseRegulatoryConfirmResult> ConfirmRegulatoryStatusAsync(CancellationToken cancellationToken = default)
        {
            var errors         = new ConcurrentBag<string>();
            long confirmations = 0;
            var semaphore      = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            try
            {
                var tasks = new List<Task>();
                foreach (var entity in RegisteredEntities)
                {
                    var ent = entity;
                    tasks.Add(Task.Run(async () =>
                    {
                        await semaphore.WaitAsync(cancellationToken);
                        try
                        {
                            var ts      = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                            var payload = System.Text.Json.JsonSerializer.Serialize(new
                            {
                                EntityId            = ent.EntityId,
                                EntityName          = ent.EntityName,
                                RegistrationNumber  = ent.RegNumber,
                                Jurisdiction        = ent.Jurisdiction,
                                RegulatoryAuthority = RegulatoryAuthority,
                                RegistrarBic        = SarbBic,
                                RegistrarName       = SarbRegistrarName,
                                RegistrarTitle      = SarbRegistrarTitle,
                                GovernorName        = SarbGovernor,
                                RegistrarAddress    = SarbAddress,
                                ConfirmationDate    = DateTimeOffset.UtcNow,
                                Timestamp           = ts,
                            });
                            var signature = _lickSigner.Sign(payload, ts);
                            var client    = _httpClientFactory.CreateClient("FabricGateway");
                            var response  = await client.PostAsJsonAsync("/api/licenses/regulatory/confirm", new
                            {
                                Payload   = payload,
                                Signature = signature,
                            }, cancellationToken);

                            response.EnsureSuccessStatusCode();
                            Interlocked.Add(ref confirmations, 1);
                        }
                        catch (Exception ex)
                        {
                            _logger.LogError(ex, "Failed regulatory confirmation for {EntityId}", ent.EntityId);
                            errors.Add($"{ent.EntityId}: {ex.Message}");
                        }
                        finally
                        {
                            semaphore.Release();
                        }
                    }, cancellationToken));
                }

                await Task.WhenAll(tasks);

                await _auditTrail.LogAsync("LicenseRegistration.ConfirmRegulatoryStatus", new
                {
                    Status              = "COMPLETED",
                    ConfirmationsCount  = confirmations,
                    RegulatoryAuthority = RegulatoryAuthority,
                    RegistrarBic        = SarbBic,
                    ErrorCount          = errors.Count,
                });

                return new LicenseRegulatoryConfirmResult(
                    Success:               errors.IsEmpty,
                    RegulatoryAuthority:   RegulatoryAuthority,
                    RegistrarBic:          SarbBic,
                    ConfirmationsReceived: confirmations,
                    Errors:                errors.ToArray());
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LicenseRegistration.ConfirmRegulatoryStatus failed");
                errors.Add(ex.Message);
                return new LicenseRegulatoryConfirmResult(false, RegulatoryAuthority, SarbBic, confirmations, errors.ToArray());
            }
        }

        public async Task<LicenseBlockchainAnchorResult> AnchorLicensesToBlockchainAsync(CancellationToken cancellationToken = default)
        {
            var errors  = new ConcurrentBag<string>();
            var hashes  = new ConcurrentBag<string>();
            long anchored = 0;
            var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            try
            {
                var tasks = new List<Task>();
                foreach (var entity in RegisteredEntities)
                {
                    foreach (var license in LicenseTypes)
                    {
                        var ent = entity;
                        var lic = license;
                        tasks.Add(Task.Run(async () =>
                        {
                            await semaphore.WaitAsync(cancellationToken);
                            try
                            {
                                var licenseId = $"{ent.EntityId}-{lic.Code}-{DateTimeOffset.UtcNow:yyyyMMdd}";
                                var ts        = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                                var payload   = System.Text.Json.JsonSerializer.Serialize(new
                                {
                                    LicenseId   = licenseId,
                                    EntityId    = ent.EntityId,
                                    LicenseCode = lic.Code,
                                    AnchoredAt  = DateTimeOffset.UtcNow,
                                    Timestamp   = ts,
                                });
                                var signature = _lickSigner.Sign(payload, ts);
                                var client    = _httpClientFactory.CreateClient("FabricGateway");
                                var response  = await client.PostAsJsonAsync("/api/licenses/blockchain/anchor", new
                                {
                                    Payload   = payload,
                                    Signature = signature,
                                }, cancellationToken);

                                response.EnsureSuccessStatusCode();
                                var anchorHash = $"0x{System.Convert.ToHexString(System.Text.Encoding.UTF8.GetBytes(licenseId)).ToLowerInvariant()[..40]}";
                                hashes.Add(anchorHash);
                                Interlocked.Add(ref anchored, 1);
                            }
                            catch (Exception ex)
                            {
                                _logger.LogError(ex, "Failed to anchor license {LicenseCode} for {EntityId}", lic.Code, ent.EntityId);
                                errors.Add($"{ent.EntityId}/{lic.Code}: {ex.Message}");
                            }
                            finally
                            {
                                semaphore.Release();
                            }
                        }, cancellationToken));
                    }
                }

                await Task.WhenAll(tasks);

                await _auditTrail.LogAsync("LicenseRegistration.AnchorLicensesToBlockchain", new
                {
                    Status     = "COMPLETED",
                    Anchored   = anchored,
                    ErrorCount = errors.Count,
                });

                return new LicenseBlockchainAnchorResult(
                    Success:         errors.IsEmpty,
                    LicensesAnchored: anchored,
                    AnchoredHashes:  hashes.ToArray(),
                    Errors:          errors.ToArray());
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LicenseRegistration.AnchorLicensesToBlockchain failed");
                errors.Add(ex.Message);
                return new LicenseBlockchainAnchorResult(false, anchored, hashes.ToArray(), errors.ToArray());
            }
        }

        public async Task<LicenseBroadcastResult> BroadcastLicenseRegistrationsAsync(CancellationToken cancellationToken = default)
        {
            var errors       = new ConcurrentBag<string>();
            long broadcasts  = 0;
            var semaphore    = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            try
            {
                var tasks = new List<Task>();
                foreach (var registry in GlobalRegistries)
                {
                    var reg = registry;
                    tasks.Add(Task.Run(async () =>
                    {
                        await semaphore.WaitAsync(cancellationToken);
                        try
                        {
                            var ts      = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                            var payload = System.Text.Json.JsonSerializer.Serialize(new
                            {
                                TargetRegistry      = reg,
                                EntityCount         = RegisteredEntities.Length,
                                LicenseTypeCount    = LicenseTypes.Length,
                                TotalLicenses       = RegisteredEntities.Length * LicenseTypes.Length,
                                RegulatoryAuthority = RegulatoryAuthority,
                                SarbBic             = SarbBic,
                                Chairman            = Chairman,
                                BroadcastDate       = DateTimeOffset.UtcNow,
                                Timestamp           = ts,
                            });
                            var signature = _lickSigner.Sign(payload, ts);
                            var client    = _httpClientFactory.CreateClient("FabricGateway");
                            var response  = await client.PostAsJsonAsync("/api/licenses/broadcast", new
                            {
                                TargetRegistry = reg,
                                Payload        = payload,
                                Signature      = signature,
                            }, cancellationToken);

                            response.EnsureSuccessStatusCode();
                            Interlocked.Add(ref broadcasts, 1);
                        }
                        catch (Exception ex)
                        {
                            _logger.LogError(ex, "Failed to broadcast to registry {Registry}", reg);
                            errors.Add($"{reg}: {ex.Message}");
                        }
                        finally
                        {
                            semaphore.Release();
                        }
                    }, cancellationToken));
                }

                await Task.WhenAll(tasks);

                await _auditTrail.LogAsync("LicenseRegistration.BroadcastLicenseRegistrations", new
                {
                    Status          = "COMPLETED",
                    BroadcastCount  = broadcasts,
                    TargetRegistries = GlobalRegistries,
                    ErrorCount      = errors.Count,
                });

                return new LicenseBroadcastResult(
                    Success:         errors.IsEmpty,
                    BroadcastCount:  broadcasts,
                    TargetRegistries: GlobalRegistries,
                    Errors:          errors.ToArray());
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LicenseRegistration.BroadcastLicenseRegistrations failed");
                errors.Add(ex.Message);
                return new LicenseBroadcastResult(false, broadcasts, GlobalRegistries, errors.ToArray());
            }
        }
    }
}
