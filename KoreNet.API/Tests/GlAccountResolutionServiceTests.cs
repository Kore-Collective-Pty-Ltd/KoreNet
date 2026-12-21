using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests
{
    /// <summary>
    /// Tiered GL account resolution tests. These exercise the fallback ordering and
    /// provenance contract directly against FabricDbContext on InMemory EF.
    /// </summary>
    public class GlAccountResolutionServiceTests : IDisposable
    {
        private readonly FabricDbContext _context;
        private readonly GlAccountResolutionService _sut;

        public GlAccountResolutionServiceTests()
        {
            var options = new DbContextOptionsBuilder<FabricDbContext>()
                .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
                .Options;
            _context = new FabricDbContext(options);
            _sut = new GlAccountResolutionService(
                _context,
                new ConfigurationBuilder().Build(),
                NullLogger<GlAccountResolutionService>.Instance);
        }

        public void Dispose() => _context.Dispose();

        private static GlAccountResolutionRequest Request(string payment = "SET-1", string bankCode = "STANDARD_BANK") => new()
        {
            PaymentReference = payment,
            BankCode = bankCode,
            Currency = "ZAR"
        };

        [Fact]
        public async Task Tier1_ExactBankCurrencyMapping_Wins()
        {
            _context.GlAccountMappings.Add(new GlAccountMappingEntity
            {
                Id = "MAP-SB-ZAR",
                BankCode = "STANDARD_BANK",
                Currency = "ZAR",
                AccountCode = "GL-SB-ZAR-SETTLEMENT",
                AccountName = "Standard Bank ZAR settlement",
                MappingType = GlAccountMappingEntity.MappingTypeBankCurrency,
                IsActive = true,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync();

            var result = await _sut.ResolveAsync(Request());

            Assert.Equal(1, result.TierNumber);
            Assert.Equal("TIER_1_EXACT", result.ResolutionTier);
            Assert.Equal("GL-SB-ZAR-SETTLEMENT", result.ResolvedAccountCode);
            Assert.Equal("gl_account_mappings:MAP-SB-ZAR", result.ResolutionSource);
            Assert.Equal("SET-1|STANDARD_BANK|ZAR", result.OriginalAccountReference);
        }

        [Fact]
        public async Task Tier1_BankCurrencyMapping_MatchesBankAlias()
        {
            _context.GlAccountMappings.Add(new GlAccountMappingEntity
            {
                Id = "MAP-SB-ZAR",
                BankCode = "STANDARD_BANK",
                Currency = "ZAR",
                AccountCode = "GL-SB-ZAR-SETTLEMENT",
                AccountName = "Standard Bank ZAR settlement",
                MappingType = GlAccountMappingEntity.MappingTypeBankCurrency,
                IsActive = true,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync();

            var result = await _sut.ResolveAsync(Request() with
            {
                BankCode = "SBZAZAJJ",
                BankAliases = new[] { "Standard Bank", "STANDARD_BANK" }
            });

            Assert.Equal(1, result.TierNumber);
            Assert.Equal("GL-SB-ZAR-SETTLEMENT", result.ResolvedAccountCode);
        }

        [Fact]
        public async Task Tier1_PaymentSuppliedOverride_WinsBeforeStoredMappings()
        {
            _context.GlAccountMappings.Add(new GlAccountMappingEntity
            {
                Id = "MAP-SB-ZAR",
                BankCode = "STANDARD_BANK",
                Currency = "ZAR",
                AccountCode = "GL-SB-ZAR-SETTLEMENT",
                AccountName = "Standard Bank ZAR settlement",
                MappingType = GlAccountMappingEntity.MappingTypeBankCurrency,
                IsActive = true,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync();

            var request = Request() with { RequestedAccountReference = "GL-PAYMENT-SPECIFIC" };
            var result = await _sut.ResolveAsync(request);

            Assert.Equal(1, result.TierNumber);
            Assert.Equal("GL-PAYMENT-SPECIFIC", result.ResolvedAccountCode);
            Assert.Equal("payment-request-gl-account", result.ResolutionSource);
            Assert.Equal("GL-PAYMENT-SPECIFIC", result.OriginalAccountReference);
        }

        [Fact]
        public async Task Tier1_CanonicalSettlementCandidate_UsedWhenNoExactMapping()
        {
            var request = Request() with
            {
                CanonicalAccountCandidates = new[]
                {
                    new GlAccountCandidate("NOSTRO-SB-ZAR-001", "infinity-allocation-nostro")
                }
            };

            var result = await _sut.ResolveAsync(request);

            Assert.Equal(1, result.TierNumber);
            Assert.Equal("NOSTRO-SB-ZAR-001", result.ResolvedAccountCode);
            Assert.Equal("infinity-allocation-nostro", result.ResolutionSource);
        }

        [Fact]
        public async Task Tier2_BankRegisteredNostro_AutoResolves()
        {
            _context.NostroAccounts.Add(new NostroAccountEntity
            {
                NostroAccountId = "NOSTRO-SB-ZAR-PRIMARY",
                VaultId = "V-SB-ZAR",
                BankName = "Standard Bank",
                SwiftCode = "SBZAZAJJ",
                AccountNumber = "1234567890",
                Currency = "ZAR",
                IsActive = true,
                EnableRealTimeSettlement = true,
                AccountRole = "Primary Settlement Nostro",
                CreatedAt = DateTime.UtcNow.AddDays(-2),
                UpdatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync();

            var result = await _sut.ResolveAsync(Request());

            Assert.Equal(2, result.TierNumber);
            Assert.Equal("TIER_2_BANK_AUTO_RESOLUTION", result.ResolutionTier);
            Assert.Equal("NOSTRO-SB-ZAR-PRIMARY", result.ResolvedAccountCode);
            Assert.Equal("nostro_accounts:NOSTRO-SB-ZAR-PRIMARY", result.ResolutionSource);
            Assert.Contains(result.Provenance, p => p.Contains("tier1: no payment-specific"));
            Assert.Contains(result.Provenance, p => p.Contains("tier2: active nostro_accounts"));
        }

        [Fact]
        public async Task Tier2_AmbiguousUnmarkedNostros_DoNotGuess_AndFallToCurrencyDefault()
        {
            foreach (var id in new[] { "NOSTRO-SB-ZAR-A", "NOSTRO-SB-ZAR-B" })
            {
                _context.NostroAccounts.Add(new NostroAccountEntity
                {
                    NostroAccountId = id,
                    VaultId = $"V-{id}",
                    BankName = "Standard Bank",
                    SwiftCode = "SBZAZAJJ",
                    AccountNumber = id,
                    Currency = "ZAR",
                    IsActive = true,
                    EnableRealTimeSettlement = false,
                    AccountRole = "Operating",
                    CreatedAt = DateTime.UtcNow.AddDays(-2),
                    UpdatedAt = DateTime.UtcNow
                });
            }
            _context.GlAccountMappings.Add(new GlAccountMappingEntity
            {
                Id = "MAP-ZAR-DEFAULT",
                Currency = "ZAR",
                AccountCode = "GL-ZAR-CLEARING",
                AccountName = "ZAR default clearing",
                MappingType = GlAccountMappingEntity.MappingTypeCurrencyDefault,
                IsActive = true,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync();

            var result = await _sut.ResolveAsync(Request());

            Assert.Equal(3, result.TierNumber);
            Assert.Equal("GL-ZAR-CLEARING", result.ResolvedAccountCode);
            Assert.Contains(result.Provenance, p => p.Contains("no active unambiguous"));
        }

        [Fact]
        public async Task Tier2_ConfiguredCoreLedgerRegistration_AutoResolves()
        {
            var configuration = new ConfigurationBuilder()
                .AddInMemoryCollection(new Dictionary<string, string?>
                {
                    ["CoreLedger:Accounts:0:AccountId"] = "treasury-sb-zar",
                    ["CoreLedger:Accounts:0:AccountNumber"] = "SB-ZAR-TREASURY-001",
                    ["CoreLedger:Accounts:0:AccountHolder"] = "Kore Treasury",
                    ["CoreLedger:Accounts:0:AccountType"] = "CORPORATE_TREASURY",
                    ["CoreLedger:Accounts:0:Bank"] = "Standard Bank",
                    ["CoreLedger:Accounts:0:SwiftCode"] = "SBZAZAJJ",
                    ["CoreLedger:Accounts:0:Currency"] = "ZAR",
                    ["CoreLedger:Accounts:0:Status"] = "ACTIVE"
                })
                .Build();
            var sut = new GlAccountResolutionService(
                _context,
                configuration,
                NullLogger<GlAccountResolutionService>.Instance);

            var result = await sut.ResolveAsync(Request());

            Assert.Equal(2, result.TierNumber);
            Assert.Equal("SB-ZAR-TREASURY-001", result.ResolvedAccountCode);
            Assert.Equal("configuration:CoreLedger:Accounts:treasury-sb-zar", result.ResolutionSource);
            Assert.Contains(result.Provenance, p => p.Contains("CoreLedger:Accounts"));
        }

        [Fact]
        public async Task Tier2_GenericSingleTokenBankOverlap_DoesNotMisResolveAnotherBank()
        {
            _context.LinkedBankAccounts.Add(new LinkedBankAccountEntity
            {
                Id = "LINKED-SC-ZAR",
                VaultId = "V-SC-ZAR",
                KoreId = "K-SC",
                Role = "settlement",
                AccountName = "Standard Chartered ZAR settlement",
                BankName = "Standard Chartered",
                SwiftCode = "SCBLZAJJ",
                AccountNumber = "SC-ZAR-001",
                Currency = "ZAR",
                IsReconciled = true,
                LinkedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync();

            var result = await _sut.ResolveAsync(Request(bankCode: "Standard Bank"));

            Assert.NotEqual(2, result.TierNumber);
            Assert.NotEqual("SC-ZAR-001", result.ResolvedAccountCode);
        }

        [Fact]
        public async Task Tier3_CurrencyDefault_UsedWhenNoBankAccountMatches()
        {
            _context.GlAccountMappings.Add(new GlAccountMappingEntity
            {
                Id = "MAP-ZAR-DEFAULT",
                BankCode = null,
                Currency = "ZAR",
                AccountCode = "GL-ZAR-CLEARING",
                AccountName = "ZAR default clearing",
                MappingType = GlAccountMappingEntity.MappingTypeCurrencyDefault,
                IsActive = true,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync();

            var result = await _sut.ResolveAsync(Request());

            Assert.Equal(3, result.TierNumber);
            Assert.Equal("TIER_3_CURRENCY_DEFAULT", result.ResolutionTier);
            Assert.Equal("GL-ZAR-CLEARING", result.ResolvedAccountCode);
            Assert.Equal("gl_account_mappings:MAP-ZAR-DEFAULT", result.ResolutionSource);
        }

        [Fact]
        public async Task Tier4_Suspense_NeverBlocks_AndRegistersProvenance()
        {
            var result = await _sut.ResolveAsync(Request("SET-UNMAPPED"));

            Assert.Equal(4, result.TierNumber);
            Assert.Equal("TIER_4_SUSPENSE", result.ResolutionTier);
            Assert.Equal(GlAccountResolutionService.DefaultSuspenseAccountCode, result.ResolvedAccountCode);
            Assert.Equal("SET-UNMAPPED|STANDARD_BANK|ZAR", result.OriginalAccountReference);
            Assert.Contains(result.Provenance, p => p.Contains("tier4"));
            Assert.Contains(result.Provenance, p => p.Contains("original reference retained"));

            var registration = await _context.GlAccountMappings
                .SingleAsync(m => m.Id == "GLMAP-SUSPENSE-GLOBAL");
            Assert.Equal(GlAccountMappingEntity.MappingTypeSuspense, registration.MappingType);
            Assert.Equal("*", registration.Currency);
            Assert.True(registration.IsActive);
        }
    }
}
