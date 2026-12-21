using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Fabric.Data.Services;
using Fabric.Data.Data.Models;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Security.Claims;

namespace KoreNet.API.Tests
{
    public class TestWebApplicationFactory : WebApplicationFactory<Program>
    {
        protected override void ConfigureWebHost(IWebHostBuilder builder)
        {
            var contentRoot = AppContext.BaseDirectory;
            var wwwroot = Path.Combine(contentRoot, "wwwroot");
            Directory.CreateDirectory(wwwroot);

            builder.UseSetting("contentRoot", contentRoot);

            builder.ConfigureServices(services =>
            {
                services.AddSingleton<IKoreGuidRegistryService, FakeKoreGuidRegistryService>();
                services.AddSingleton<IKoreIdService, KoreIdService>();
                services.AddSingleton<IKoreIdDisplayService, KoreIdDisplayService>();
                services.AddSingleton<IKoreNowGlobalPatchService, FakeKoreNowGlobalPatchService>();
                
                var authDescriptors = services.Where(d => 
                    d.ServiceType == typeof(IAuthenticationService) ||
                    d.ServiceType.Name.Contains("Authentication")).ToList();
                foreach (var descriptor in authDescriptors)
                {
                    services.Remove(descriptor);
                }
                
                services.AddAuthentication(options =>
                {
                    options.DefaultAuthenticateScheme = "Test";
                    options.DefaultChallengeScheme = "Test";
                    options.DefaultScheme = "Test";
                })
                .AddScheme<AuthenticationSchemeOptions, TestAuthHandler>("Test", options => { });
                
                services.AddAuthorization(options =>
                {
                    options.DefaultPolicy = new AuthorizationPolicyBuilder("Test")
                        .RequireAuthenticatedUser()
                        .Build();
                    options.FallbackPolicy = null;
                    
                    options.AddPolicy("TransfersRead", policy => policy.RequireAuthenticatedUser());
                    options.AddPolicy("TransfersWrite", policy => policy.RequireAuthenticatedUser());
                    options.AddPolicy("PdfView", policy => policy.RequireAuthenticatedUser());
                    options.AddPolicy("KoreVaultRead", policy => policy.RequireAuthenticatedUser());
                    options.AddPolicy("KoreVaultWrite", policy => policy.RequireAuthenticatedUser());
                    options.AddPolicy("SentinelAdmin", policy => policy.RequireAuthenticatedUser());
                });
            });
        }
    }
    
    public class TestAuthHandler : AuthenticationHandler<AuthenticationSchemeOptions>
    {
        public TestAuthHandler(
            Microsoft.Extensions.Options.IOptionsMonitor<AuthenticationSchemeOptions> options,
            Microsoft.Extensions.Logging.ILoggerFactory logger,
            System.Text.Encodings.Web.UrlEncoder encoder)
            : base(options, logger, encoder)
        {
        }

        protected override Task<AuthenticateResult> HandleAuthenticateAsync()
        {
            var claims = new[] {
                new Claim(ClaimTypes.Name, "Test user"),
                new Claim("roles", "transfers.read,transfers.write,pdf.view,korevault.read,korevault.write")
            };
            var identity = new ClaimsIdentity(claims, "Test");
            var principal = new ClaimsPrincipal(identity);
            var ticket = new AuthenticationTicket(principal, "Test");

            return Task.FromResult(AuthenticateResult.Success(ticket));
        }
    }

    internal class FakeKoreGuidRegistryService : IKoreGuidRegistryService
    {
        public Task<KoreGuidRegistry> CreateMappingAsync(string displayId, Guid fullGuid)
        {
            return Task.FromResult(new KoreGuidRegistry { DisplayId = displayId, FullGuid = fullGuid, CreatedAt = DateTime.UtcNow });
        }

        public Task<KoreGuidRegistry> GetByDisplayIdAsync(string displayId)
        {
            return Task.FromResult(new KoreGuidRegistry { DisplayId = displayId, FullGuid = Guid.NewGuid(), CreatedAt = DateTime.UtcNow });
        }

        public Task<KoreGuidRegistry> GetByGuidAsync(Guid guid)
        {
            return Task.FromResult(new KoreGuidRegistry { DisplayId = "KORE-" + guid.ToString("N")[..12], FullGuid = guid, CreatedAt = DateTime.UtcNow });
        }

        public Task<bool> ExistsAsync(string displayId)
        {
            return Task.FromResult(true);
        }
    }

    internal class FakeKoreNowGlobalPatchService : IKoreNowGlobalPatchService
    {
        public Task<BankOfCommonwealthConfig> GetBankOfCommonwealthConfigAsync()
        {
            return Task.FromResult(new BankOfCommonwealthConfig
            {
                BankName = "Bank of Commonwealth",
                Domicile = "Montserrat, British West Indies",
                Registration = "L0004/2018",
                KoreIdBinding = new KoreIdBinding
                {
                    KoreId = "250125a1/b231f4e5-840c-0a1b-03e8-001540009abc",
                    VaultId = "KOREVAULT-MT-13",
                    Entity = "Bank of Commonwealth"
                }
            });
        }

        public Task<bool> InitializeKoreNowPatch7777Async() => Task.FromResult(true);

        public Task<List<CorrespondentAccount>> GetCorrespondentAccountsAsync()
        {
            var list = new List<CorrespondentAccount>
            {
                new CorrespondentAccount { Currency = "USD", Swift = "CHASUS33", Bank = "JPMorgan Chase Bank", LedgerMap = "KORELEDGER/USD/JPMC-BKCOM" },
                new CorrespondentAccount { Currency = "USD", Swift = "BKCHCNBJ", Bank = "Bank of China", LedgerMap = "KORELEDGER/USD/BOC-BKCOM" },
                new CorrespondentAccount { Currency = "EUR", Swift = "PIRBGRAA", Bank = "Piraeus Bank", LedgerMap = "KORELEDGER/EUR/PIRAEUS-BKCOM" },
                new CorrespondentAccount { Currency = "GBP", Swift = "BARCGB22", Bank = "Barclays", LedgerMap = "KORELEDGER/GBP/BARC-BKCOM" },
                new CorrespondentAccount { Currency = "ZAR", Swift = "ABSAZAJJ", Bank = "ABSA", LedgerMap = "KORELEDGER/ZAR/ABSA-BKCOM" },
                new CorrespondentAccount { Currency = "ZAR", Swift = "CABLZAJJ", Bank = "Capitec", LedgerMap = "KORELEDGER/ZAR/CAPITEC-BKCOM" },
                new CorrespondentAccount { Currency = "AED", Swift = "NBADAEAAXXX", Bank = "FAB", LedgerMap = "KORELEDGER/AED/FAB-BKCOM" },
                new CorrespondentAccount { Currency = "JPY", Swift = "BOTKJPJT", Bank = "MUFG", LedgerMap = "KORELEDGER/JPY/MUFG-BKCOM" },
                new CorrespondentAccount { Currency = "CHF", Swift = "UBSWCHZH80A", Bank = "UBS", LedgerMap = "KORELEDGER/CHF/UBS-BKCOM" },
                new CorrespondentAccount { Currency = "CAD", Swift = "BOFACATT", Bank = "Bank of America Canada", LedgerMap = "KORELEDGER/CAD/BOFA-BKCOM" },
                new CorrespondentAccount { Currency = "AUD", Swift = "CTBAAU2S", Bank = "Commonwealth Bank", LedgerMap = "KORELEDGER/AUD/CBA-BKCOM" },
                new CorrespondentAccount { Currency = "NZD", Swift = "ANZBNZ22", Bank = "ANZ", LedgerMap = "KORELEDGER/NZD/ANZ-BKCOM" }
            };
            return Task.FromResult(list);
        }

        public Task<List<CorrespondentAccount>> GetCorrespondentAccountsByCurrencyAsync(string currency)
        {
            return GetCorrespondentAccountsAsync().ContinueWith(t => t.Result.FindAll(a => a.Currency == currency));
        }

        public Task<string> GetLedgerMappingAsync(string currency, string bank, string entity)
        {
            return Task.FromResult($"KORELEDGER/{currency}/{bank}-BKCOM");
        }

        public Task<bool> ValidateCorrespondentAccountAsync(string swift, string currency)
        {
            var valid = (swift == "CHASUS33" && currency == "USD");
            return Task.FromResult(valid);
        }

        public Task<List<string>> GetActivatedSystemsAsync()
        {
            var systems = new List<string> { "KoreSat", "KoreDoctor", "RumbleTPS", "SuperSonik", "LICK_AI", "InvisibleHandSystem" };
            return Task.FromResult(systems);
        }

        public Task<bool> ProcessKoreNowPaymentAsync(string koreId, decimal amount, string currency, string targetAccount)
        {
            return Task.FromResult(true);
        }

        public Task<KoreIdBinding> GetKoreIdBindingAsync()
        {
            return Task.FromResult(new KoreIdBinding
            {
                Entity = "Bank of Commonwealth",
                KoreId = "250125a1/b231f4e5-840c-0a1b-03e8-001540009abc",
                VaultId = "KOREVAULT-MT-13"
            });
        }

        public Task<List<string>> GetPaymentSystemsAsync()
        {
            return Task.FromResult(new List<string> { "SWIFT", "MT103", "SEPA", "FedACH", "VisaNet", "MasterCardNet", "CBDC-Gateways", "PayNow", "FPS", "Fedwire", "BIS Bridge", "IMF SDR", "RippleNet" });
        }

        public Task<List<string>> GetExchangesAsync()
        {
            return Task.FromResult(new List<string> { "Binance", "Coinbase", "Huobi", "OKX", "Bybit", "Kraken", "Bitfinex", "Gate.io" });
        }
    }
}
