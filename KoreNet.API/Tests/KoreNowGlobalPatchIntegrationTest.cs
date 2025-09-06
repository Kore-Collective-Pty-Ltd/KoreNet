using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Models;
using KoreNet.API.Services;
using System.Text.Json;
using Xunit;

namespace KoreNet.API.Tests
{
    public class KoreNowGlobalPatchIntegrationTest : IClassFixture<WebApplicationFactory<Program>>
    {
        private readonly WebApplicationFactory<Program> _factory;
        private readonly HttpClient _client;

        public KoreNowGlobalPatchIntegrationTest(WebApplicationFactory<Program> factory)
        {
            _factory = factory;
            _client = _factory.CreateClient();
        }

        [Fact]
        public async Task GetBankOfCommonwealthConfig_ShouldReturnValidConfiguration()
        {
            var response = await _client.GetAsync("/api/korenow/bank-of-commonwealth/config");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var config = JsonSerializer.Deserialize<BankOfCommonwealthConfig>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(config);
            Assert.Equal("Bank of Commonwealth", config.BankName);
            Assert.Equal("Montserrat, British West Indies", config.Domicile);
            Assert.Equal("L0004/2018", config.Registration);
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", config.KoreIdBinding.KoreId);
            Assert.Equal("KOREVAULT-MT-13", config.KoreIdBinding.VaultId);
        }

        [Fact]
        public async Task InitializeKoreNowPatch7777_ShouldReturnSuccess()
        {
            var response = await _client.PostAsync("/api/korenow/initialize-patch-7777", null);

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("success").GetBoolean());
            Assert.Equal("KORENOW-GLOBAL-PATCH-7777", result.GetProperty("patchId").GetString());
            Assert.Equal("Bank of Commonwealth", result.GetProperty("entity").GetString());
        }

        [Fact]
        public async Task GetCorrespondentAccounts_ShouldReturnAllAccounts()
        {
            var response = await _client.GetAsync("/api/korenow/correspondent-accounts");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var accounts = JsonSerializer.Deserialize<List<CorrespondentAccount>>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(accounts);
            Assert.True(accounts.Count >= 12); // Should have at least 12 correspondent accounts

            var usdAccount = accounts.FirstOrDefault(a => a.Currency == "USD" && a.Swift == "CHASUS33");
            Assert.NotNull(usdAccount);
            Assert.Equal("JPMorgan Chase Bank", usdAccount.Bank);
            Assert.Equal("KORELEDGER/USD/JPMC-BKCOM", usdAccount.LedgerMap);
        }

        [Fact]
        public async Task GetCorrespondentAccountsByCurrency_USD_ShouldReturnUSDAccounts()
        {
            var response = await _client.GetAsync("/api/korenow/correspondent-accounts/USD");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var accounts = JsonSerializer.Deserialize<List<CorrespondentAccount>>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(accounts);
            Assert.True(accounts.Count >= 2); // Should have at least 2 USD accounts
            Assert.All(accounts, account => Assert.Equal("USD", account.Currency));
        }

        [Fact]
        public async Task GetLedgerMapping_ShouldGenerateCorrectMapping()
        {
            var response = await _client.GetAsync("/api/korenow/ledger-mapping?currency=EUR&bank=PIRAEUS&entity=BKCOM");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.Equal("KORELEDGER/EUR/PIRAEUS-BKCOM", result.GetProperty("ledgerMapping").GetString());
            Assert.Equal("EUR", result.GetProperty("currency").GetString());
            Assert.Equal("PIRAEUS", result.GetProperty("bank").GetString());
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_ValidAccount_ShouldReturnTrue()
        {
            var request = new
            {
                Swift = "CHASUS33",
                Currency = "USD"
            };

            var response = await _client.PostAsync("/api/korenow/validate-correspondent-account",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("isValid").GetBoolean());
            Assert.Equal("CHASUS33", result.GetProperty("swift").GetString());
            Assert.Equal("USD", result.GetProperty("currency").GetString());
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_InvalidAccount_ShouldReturnFalse()
        {
            var request = new
            {
                Swift = "INVALID123",
                Currency = "USD"
            };

            var response = await _client.PostAsync("/api/korenow/validate-correspondent-account",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.False(result.GetProperty("isValid").GetBoolean());
        }

        [Fact]
        public async Task GetActivatedSystems_ShouldReturnAllSystems()
        {
            var response = await _client.GetAsync("/api/korenow/activated-systems");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var systems = result.GetProperty("activatedSystems").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("KoreSat", systems);
            Assert.Contains("KoreDoctor", systems);
            Assert.Contains("RumbleTPS", systems);
            Assert.Contains("SuperSonik", systems);
            Assert.Contains("LICK_AI", systems);
            Assert.Contains("InvisibleHandSystem", systems);
            Assert.Equal(6, result.GetProperty("totalCount").GetInt32());
        }

        [Fact]
        public async Task ProcessKoreNowPayment_ValidRequest_ShouldReturnSuccess()
        {
            var request = new
            {
                KoreId = "250125a1/b231f4e5-840c-0a1b-03e8-001540009abc",
                Amount = 1000.00m,
                Currency = "USD",
                TargetAccount = "123456789"
            };

            var response = await _client.PostAsync("/api/korenow/process-payment",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("success").GetBoolean());
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", result.GetProperty("koreId").GetString());
            Assert.Equal(1000.00m, result.GetProperty("amount").GetDecimal());
            Assert.Equal("USD", result.GetProperty("currency").GetString());
            Assert.Equal("PROCESSED", result.GetProperty("status").GetString());
            Assert.Equal("connect.korenet.cloud", result.GetProperty("koreNowIntegration").GetString());
        }

        [Fact]
        public async Task GetPaymentSystems_ShouldReturnAllIntegratedSystems()
        {
            var response = await _client.GetAsync("/api/korenow/payment-systems");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var paymentSystems = result.GetProperty("paymentSystems").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("SWIFT", paymentSystems);
            Assert.Contains("MT103", paymentSystems);
            Assert.Contains("SEPA", paymentSystems);
            Assert.Contains("FedACH", paymentSystems);
            Assert.Contains("VisaNet", paymentSystems);
            Assert.Contains("MasterCardNet", paymentSystems);
            Assert.Contains("CBDC-Gateways", paymentSystems);
            Assert.True(paymentSystems.Count >= 13);
        }

        [Fact]
        public async Task GetExchanges_ShouldReturnAllSyncedExchanges()
        {
            var response = await _client.GetAsync("/api/korenow/exchanges");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var exchanges = result.GetProperty("exchanges").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("Binance", exchanges);
            Assert.Contains("Coinbase", exchanges);
            Assert.Contains("Huobi", exchanges);
            Assert.Contains("OKX", exchanges);
            Assert.Contains("Bybit", exchanges);
            Assert.Contains("Kraken", exchanges);
            Assert.Contains("Bitfinex", exchanges);
            Assert.Contains("Gate.io", exchanges);
            Assert.Equal(8, exchanges.Count);
        }

        [Fact]
        public async Task GetKoreIdBinding_ShouldReturnCorrectBinding()
        {
            var response = await _client.GetAsync("/api/korenow/kore-id-binding");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var binding = JsonSerializer.Deserialize<KoreIdBinding>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(binding);
            Assert.Equal("Bank of Commonwealth", binding.Entity);
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", binding.KoreId);
            Assert.Equal("KOREVAULT-MT-13", binding.VaultId);
        }

        [Fact]
        public void KoreNowGlobalPatchService_ShouldBeRegisteredInDI()
        {
            using var scope = _factory.Services.CreateScope();
            var service = scope.ServiceProvider.GetService<IKoreNowGlobalPatchService>();

            Assert.NotNull(service);
            Assert.IsType<KoreNowGlobalPatchService>(service);
        }
    }
}
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Models;
using KoreNet.API.Services;
using System.Text.Json;
using Xunit;

namespace KoreNet.API.Tests
{
    public class KoreNowGlobalPatchIntegrationTest : IClassFixture<WebApplicationFactory<Program>>
    {
        private readonly WebApplicationFactory<Program> _factory;
        private readonly HttpClient _client;

        public KoreNowGlobalPatchIntegrationTest(WebApplicationFactory<Program> factory)
        {
            _factory = factory;
            _client = _factory.CreateClient();
        }

        [Fact]
        public async Task GetBankOfCommonwealthConfig_ShouldReturnValidConfiguration()
        {
            var response = await _client.GetAsync("/api/korenow/bank-of-commonwealth/config");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var config = JsonSerializer.Deserialize<BankOfCommonwealthConfig>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(config);
            Assert.Equal("Bank of Commonwealth", config.BankName);
            Assert.Equal("Montserrat, British West Indies", config.Domicile);
            Assert.Equal("L0004/2018", config.Registration);
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", config.KoreIdBinding.KoreId);
            Assert.Equal("KOREVAULT-MT-13", config.KoreIdBinding.VaultId);
        }

        [Fact]
        public async Task InitializeKoreNowPatch7777_ShouldReturnSuccess()
        {
            var response = await _client.PostAsync("/api/korenow/initialize-patch-7777", null);

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("success").GetBoolean());
            Assert.Equal("KORENOW-GLOBAL-PATCH-7777", result.GetProperty("patchId").GetString());
            Assert.Equal("Bank of Commonwealth", result.GetProperty("entity").GetString());
        }

        [Fact]
        public async Task GetCorrespondentAccounts_ShouldReturnAllAccounts()
        {
            var response = await _client.GetAsync("/api/korenow/correspondent-accounts");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var accounts = JsonSerializer.Deserialize<List<CorrespondentAccount>>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(accounts);
            Assert.True(accounts.Count >= 12); // Should have at least 12 correspondent accounts

            var usdAccount = accounts.FirstOrDefault(a => a.Currency == "USD" && a.Swift == "CHASUS33");
            Assert.NotNull(usdAccount);
            Assert.Equal("JPMorgan Chase Bank", usdAccount.Bank);
            Assert.Equal("KORELEDGER/USD/JPMC-BKCOM", usdAccount.LedgerMap);
        }

        [Fact]
        public async Task GetCorrespondentAccountsByCurrency_USD_ShouldReturnUSDAccounts()
        {
            var response = await _client.GetAsync("/api/korenow/correspondent-accounts/USD");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var accounts = JsonSerializer.Deserialize<List<CorrespondentAccount>>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(accounts);
            Assert.True(accounts.Count >= 2); // Should have at least 2 USD accounts
            Assert.All(accounts, account => Assert.Equal("USD", account.Currency));
        }

        [Fact]
        public async Task GetLedgerMapping_ShouldGenerateCorrectMapping()
        {
            var response = await _client.GetAsync("/api/korenow/ledger-mapping?currency=EUR&bank=PIRAEUS&entity=BKCOM");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.Equal("KORELEDGER/EUR/PIRAEUS-BKCOM", result.GetProperty("ledgerMapping").GetString());
            Assert.Equal("EUR", result.GetProperty("currency").GetString());
            Assert.Equal("PIRAEUS", result.GetProperty("bank").GetString());
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_ValidAccount_ShouldReturnTrue()
        {
            var request = new
            {
                Swift = "CHASUS33",
                Currency = "USD"
            };

            var response = await _client.PostAsync("/api/korenow/validate-correspondent-account",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("isValid").GetBoolean());
            Assert.Equal("CHASUS33", result.GetProperty("swift").GetString());
            Assert.Equal("USD", result.GetProperty("currency").GetString());
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_InvalidAccount_ShouldReturnFalse()
        {
            var request = new
            {
                Swift = "INVALID123",
                Currency = "USD"
            };

            var response = await _client.PostAsync("/api/korenow/validate-correspondent-account",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.False(result.GetProperty("isValid").GetBoolean());
        }

        [Fact]
        public async Task GetActivatedSystems_ShouldReturnAllSystems()
        {
            var response = await _client.GetAsync("/api/korenow/activated-systems");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var systems = result.GetProperty("activatedSystems").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("KoreSat", systems);
            Assert.Contains("KoreDoctor", systems);
            Assert.Contains("RumbleTPS", systems);
            Assert.Contains("SuperSonik", systems);
            Assert.Contains("LICK_AI", systems);
            Assert.Contains("InvisibleHandSystem", systems);
            Assert.Equal(6, result.GetProperty("totalCount").GetInt32());
        }

        [Fact]
        public async Task ProcessKoreNowPayment_ValidRequest_ShouldReturnSuccess()
        {
            var request = new
            {
                KoreId = "250125a1/b231f4e5-840c-0a1b-03e8-001540009abc",
                Amount = 1000.00m,
                Currency = "USD",
                TargetAccount = "123456789"
            };

            var response = await _client.PostAsync("/api/korenow/process-payment",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("success").GetBoolean());
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", result.GetProperty("koreId").GetString());
            Assert.Equal(1000.00m, result.GetProperty("amount").GetDecimal());
            Assert.Equal("USD", result.GetProperty("currency").GetString());
            Assert.Equal("PROCESSED", result.GetProperty("status").GetString());
            Assert.Equal("connect.korenet.cloud", result.GetProperty("koreNowIntegration").GetString());
        }

        [Fact]
        public async Task GetPaymentSystems_ShouldReturnAllIntegratedSystems()
        {
            var response = await _client.GetAsync("/api/korenow/payment-systems");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var paymentSystems = result.GetProperty("paymentSystems").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("SWIFT", paymentSystems);
            Assert.Contains("MT103", paymentSystems);
            Assert.Contains("SEPA", paymentSystems);
            Assert.Contains("FedACH", paymentSystems);
            Assert.Contains("VisaNet", paymentSystems);
            Assert.Contains("MasterCardNet", paymentSystems);
            Assert.Contains("CBDC-Gateways", paymentSystems);
            Assert.True(paymentSystems.Count >= 13);
        }

        [Fact]
        public async Task GetExchanges_ShouldReturnAllSyncedExchanges()
        {
            var response = await _client.GetAsync("/api/korenow/exchanges");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var exchanges = result.GetProperty("exchanges").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("Binance", exchanges);
            Assert.Contains("Coinbase", exchanges);
            Assert.Contains("Huobi", exchanges);
            Assert.Contains("OKX", exchanges);
            Assert.Contains("Bybit", exchanges);
            Assert.Contains("Kraken", exchanges);
            Assert.Contains("Bitfinex", exchanges);
            Assert.Contains("Gate.io", exchanges);
            Assert.Equal(8, exchanges.Count);
        }

        [Fact]
        public async Task GetKoreIdBinding_ShouldReturnCorrectBinding()
        {
            var response = await _client.GetAsync("/api/korenow/kore-id-binding");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var binding = JsonSerializer.Deserialize<KoreIdBinding>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(binding);
            Assert.Equal("Bank of Commonwealth", binding.Entity);
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", binding.KoreId);
            Assert.Equal("KOREVAULT-MT-13", binding.VaultId);
        }

        [Fact]
        public void KoreNowGlobalPatchService_ShouldBeRegisteredInDI()
        {
            using var scope = _factory.Services.CreateScope();
            var service = scope.ServiceProvider.GetService<IKoreNowGlobalPatchService>();

            Assert.NotNull(service);
            Assert.IsType<KoreNowGlobalPatchService>(service);
        }
    }
}
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Models;
using KoreNet.API.Services;
using System.Text.Json;
using Xunit;

namespace KoreNet.API.Tests
{
    public class KoreNowGlobalPatchIntegrationTest : IClassFixture<TestWebApplicationFactory>
    {
        private readonly WebApplicationFactory<Program> _factory;
        private readonly HttpClient _client;

        public KoreNowGlobalPatchIntegrationTest(TestWebApplicationFactory factory)
        {
            _factory = factory;
            _client = _factory.CreateClient();
        }

        [Fact]
        public async Task GetBankOfCommonwealthConfig_ShouldReturnValidConfiguration()
        {
            var response = await _client.GetAsync("/api/korenow/bank-of-commonwealth/config");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var config = JsonSerializer.Deserialize<BankOfCommonwealthConfig>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(config);
            Assert.Equal("Bank of Commonwealth", config.BankName);
            Assert.Equal("Montserrat, British West Indies", config.Domicile);
            Assert.Equal("L0004/2018", config.Registration);
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", config.KoreIdBinding.KoreId);
            Assert.Equal("KOREVAULT-MT-13", config.KoreIdBinding.VaultId);
        }

        [Fact]
        public async Task InitializeKoreNowPatch7777_ShouldReturnSuccess()
        {
            var response = await _client.PostAsync("/api/korenow/initialize-patch-7777", null);

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("success").GetBoolean());
            Assert.Equal("KORENOW-GLOBAL-PATCH-7777", result.GetProperty("patchId").GetString());
            Assert.Equal("Bank of Commonwealth", result.GetProperty("entity").GetString());
        }

        [Fact]
        public async Task GetCorrespondentAccounts_ShouldReturnAllAccounts()
        {
            var response = await _client.GetAsync("/api/korenow/correspondent-accounts");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var accounts = JsonSerializer.Deserialize<List<CorrespondentAccount>>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(accounts);
            Assert.True(accounts.Count >= 12); // Should have at least 12 correspondent accounts

            var usdAccount = accounts.FirstOrDefault(a => a.Currency == "USD" && a.Swift == "CHASUS33");
            Assert.NotNull(usdAccount);
            Assert.Equal("JPMorgan Chase Bank", usdAccount.Bank);
            Assert.Equal("KORELEDGER/USD/JPMC-BKCOM", usdAccount.LedgerMap);
        }

        [Fact]
        public async Task GetCorrespondentAccountsByCurrency_USD_ShouldReturnUSDAccounts()
        {
            var response = await _client.GetAsync("/api/korenow/correspondent-accounts/USD");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var accounts = JsonSerializer.Deserialize<List<CorrespondentAccount>>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(accounts);
            Assert.True(accounts.Count >= 2); // Should have at least 2 USD accounts
            Assert.All(accounts, account => Assert.Equal("USD", account.Currency));
        }

        [Fact]
        public async Task GetLedgerMapping_ShouldGenerateCorrectMapping()
        {
            var response = await _client.GetAsync("/api/korenow/ledger-mapping?currency=EUR&bank=PIRAEUS&entity=BKCOM");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.Equal("KORELEDGER/EUR/PIRAEUS-BKCOM", result.GetProperty("ledgerMapping").GetString());
            Assert.Equal("EUR", result.GetProperty("currency").GetString());
            Assert.Equal("PIRAEUS", result.GetProperty("bank").GetString());
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_ValidAccount_ShouldReturnTrue()
        {
            var request = new
            {
                Swift = "CHASUS33",
                Currency = "USD"
            };

            var response = await _client.PostAsync("/api/korenow/validate-correspondent-account",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("isValid").GetBoolean());
            Assert.Equal("CHASUS33", result.GetProperty("swift").GetString());
            Assert.Equal("USD", result.GetProperty("currency").GetString());
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_InvalidAccount_ShouldReturnFalse()
        {
            var request = new
            {
                Swift = "INVALID123",
                Currency = "USD"
            };

            var response = await _client.PostAsync("/api/korenow/validate-correspondent-account",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.False(result.GetProperty("isValid").GetBoolean());
        }

        [Fact]
        public async Task GetActivatedSystems_ShouldReturnAllSystems()
        {
            var response = await _client.GetAsync("/api/korenow/activated-systems");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var systems = result.GetProperty("activatedSystems").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("KoreSat", systems);
            Assert.Contains("KoreDoctor", systems);
            Assert.Contains("RumbleTPS", systems);
            Assert.Contains("SuperSonik", systems);
            Assert.Contains("LICK_AI", systems);
            Assert.Contains("InvisibleHandSystem", systems);
            Assert.Equal(6, result.GetProperty("totalCount").GetInt32());
        }

        [Fact]
        public async Task ProcessKoreNowPayment_ValidRequest_ShouldReturnSuccess()
        {
            var request = new
            {
                KoreId = "250125a1/b231f4e5-840c-0a1b-03e8-001540009abc",
                Amount = 1000.00m,
                Currency = "USD",
                TargetAccount = "123456789"
            };

            var response = await _client.PostAsync("/api/korenow/process-payment",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("success").GetBoolean());
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", result.GetProperty("koreId").GetString());
            Assert.Equal(1000.00m, result.GetProperty("amount").GetDecimal());
            Assert.Equal("USD", result.GetProperty("currency").GetString());
            Assert.Equal("PROCESSED", result.GetProperty("status").GetString());
            Assert.Equal("connect.korenet.cloud", result.GetProperty("koreNowIntegration").GetString());
        }

        [Fact]
        public async Task GetPaymentSystems_ShouldReturnAllIntegratedSystems()
        {
            var response = await _client.GetAsync("/api/korenow/payment-systems");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var paymentSystems = result.GetProperty("paymentSystems").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("SWIFT", paymentSystems);
            Assert.Contains("MT103", paymentSystems);
            Assert.Contains("SEPA", paymentSystems);
            Assert.Contains("FedACH", paymentSystems);
            Assert.Contains("VisaNet", paymentSystems);
            Assert.Contains("MasterCardNet", paymentSystems);
            Assert.Contains("CBDC-Gateways", paymentSystems);
            Assert.True(paymentSystems.Count >= 13);
        }

        [Fact]
        public async Task GetExchanges_ShouldReturnAllSyncedExchanges()
        {
            var response = await _client.GetAsync("/api/korenow/exchanges");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var exchanges = result.GetProperty("exchanges").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("Binance", exchanges);
            Assert.Contains("Coinbase", exchanges);
            Assert.Contains("Huobi", exchanges);
            Assert.Contains("OKX", exchanges);
            Assert.Contains("Bybit", exchanges);
            Assert.Contains("Kraken", exchanges);
            Assert.Contains("Bitfinex", exchanges);
            Assert.Contains("Gate.io", exchanges);
            Assert.Equal(8, exchanges.Count);
        }

        [Fact]
        public async Task GetKoreIdBinding_ShouldReturnCorrectBinding()
        {
            var response = await _client.GetAsync("/api/korenow/kore-id-binding");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var binding = JsonSerializer.Deserialize<KoreIdBinding>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(binding);
            Assert.Equal("Bank of Commonwealth", binding.Entity);
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", binding.KoreId);
            Assert.Equal("KOREVAULT-MT-13", binding.VaultId);
        }

        [Fact]
        public void KoreNowGlobalPatchService_ShouldBeRegisteredInDI()
        {
            using var scope = _factory.Services.CreateScope();
            var service = scope.ServiceProvider.GetService<IKoreNowGlobalPatchService>();

            Assert.NotNull(service);
            Assert.IsType<KoreNowGlobalPatchService>(service);
        }
    }
}
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Models;
using KoreNet.API.Services;
using System.Text.Json;
using Xunit;

namespace KoreNet.API.Tests
{
    public class KoreNowGlobalPatchIntegrationTest : IClassFixture<TestWebApplicationFactory>
    {
        private readonly WebApplicationFactory<Program> _factory;
        private readonly HttpClient _client;

        public KoreNowGlobalPatchIntegrationTest(TestWebApplicationFactory factory)
        {
            _factory = factory;
            _client = _factory.CreateClient();
        }

        [Fact]
        public async Task GetBankOfCommonwealthConfig_ShouldReturnValidConfiguration()
        {
            var response = await _client.GetAsync("/api/korenow/bank-of-commonwealth/config");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var config = JsonSerializer.Deserialize<BankOfCommonwealthConfig>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(config);
            Assert.Equal("Bank of Commonwealth", config.BankName);
            Assert.Equal("Montserrat, British West Indies", config.Domicile);
            Assert.Equal("L0004/2018", config.Registration);
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", config.KoreIdBinding.KoreId);
            Assert.Equal("KOREVAULT-MT-13", config.KoreIdBinding.VaultId);
        }

        [Fact]
        public async Task InitializeKoreNowPatch7777_ShouldReturnSuccess()
        {
            var response = await _client.PostAsync("/api/korenow/initialize-patch-7777", null);

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("success").GetBoolean());
            Assert.Equal("KORENOW-GLOBAL-PATCH-7777", result.GetProperty("patchId").GetString());
            Assert.Equal("Bank of Commonwealth", result.GetProperty("entity").GetString());
        }

        [Fact]
        public async Task GetCorrespondentAccounts_ShouldReturnAllAccounts()
        {
            var response = await _client.GetAsync("/api/korenow/correspondent-accounts");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var accounts = JsonSerializer.Deserialize<List<CorrespondentAccount>>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(accounts);
            Assert.True(accounts.Count >= 12); // Should have at least 12 correspondent accounts

            var usdAccount = accounts.FirstOrDefault(a => a.Currency == "USD" && a.Swift == "CHASUS33");
            Assert.NotNull(usdAccount);
            Assert.Equal("JPMorgan Chase Bank", usdAccount.Bank);
            Assert.Equal("KORELEDGER/USD/JPMC-BKCOM", usdAccount.LedgerMap);
        }

        [Fact]
        public async Task GetCorrespondentAccountsByCurrency_USD_ShouldReturnUSDAccounts()
        {
            var response = await _client.GetAsync("/api/korenow/correspondent-accounts/USD");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var accounts = JsonSerializer.Deserialize<List<CorrespondentAccount>>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(accounts);
            Assert.True(accounts.Count >= 2); // Should have at least 2 USD accounts
            Assert.All(accounts, account => Assert.Equal("USD", account.Currency));
        }

        [Fact]
        public async Task GetLedgerMapping_ShouldGenerateCorrectMapping()
        {
            var response = await _client.GetAsync("/api/korenow/ledger-mapping?currency=EUR&bank=PIRAEUS&entity=BKCOM");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.Equal("KORELEDGER/EUR/PIRAEUS-BKCOM", result.GetProperty("ledgerMapping").GetString());
            Assert.Equal("EUR", result.GetProperty("currency").GetString());
            Assert.Equal("PIRAEUS", result.GetProperty("bank").GetString());
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_ValidAccount_ShouldReturnTrue()
        {
            var request = new
            {
                Swift = "CHASUS33",
                Currency = "USD"
            };

            var response = await _client.PostAsync("/api/korenow/validate-correspondent-account",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("isValid").GetBoolean());
            Assert.Equal("CHASUS33", result.GetProperty("swift").GetString());
            Assert.Equal("USD", result.GetProperty("currency").GetString());
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_InvalidAccount_ShouldReturnFalse()
        {
            var request = new
            {
                Swift = "INVALID123",
                Currency = "USD"
            };

            var response = await _client.PostAsync("/api/korenow/validate-correspondent-account",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.False(result.GetProperty("isValid").GetBoolean());
        }

        [Fact]
        public async Task GetActivatedSystems_ShouldReturnAllSystems()
        {
            var response = await _client.GetAsync("/api/korenow/activated-systems");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var systems = result.GetProperty("activatedSystems").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("KoreSat", systems);
            Assert.Contains("KoreDoctor", systems);
            Assert.Contains("RumbleTPS", systems);
            Assert.Contains("SuperSonik", systems);
            Assert.Contains("LICK_AI", systems);
            Assert.Contains("InvisibleHandSystem", systems);
            Assert.Equal(6, result.GetProperty("totalCount").GetInt32());
        }

        [Fact]
        public async Task ProcessKoreNowPayment_ValidRequest_ShouldReturnSuccess()
        {
            var request = new
            {
                KoreId = "250125a1/b231f4e5-840c-0a1b-03e8-001540009abc",
                Amount = 1000.00m,
                Currency = "USD",
                TargetAccount = "123456789"
            };

            var response = await _client.PostAsync("/api/korenow/process-payment",
                new StringContent(JsonSerializer.Serialize(request), System.Text.Encoding.UTF8, "application/json"));

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            Assert.True(result.GetProperty("success").GetBoolean());
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", result.GetProperty("koreId").GetString());
            Assert.Equal(1000.00m, result.GetProperty("amount").GetDecimal());
            Assert.Equal("USD", result.GetProperty("currency").GetString());
            Assert.Equal("PROCESSED", result.GetProperty("status").GetString());
            Assert.Equal("connect.korenet.cloud", result.GetProperty("koreNowIntegration").GetString());
        }

        [Fact]
        public async Task GetPaymentSystems_ShouldReturnAllIntegratedSystems()
        {
            var response = await _client.GetAsync("/api/korenow/payment-systems");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var paymentSystems = result.GetProperty("paymentSystems").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("SWIFT", paymentSystems);
            Assert.Contains("MT103", paymentSystems);
            Assert.Contains("SEPA", paymentSystems);
            Assert.Contains("FedACH", paymentSystems);
            Assert.Contains("VisaNet", paymentSystems);
            Assert.Contains("MasterCardNet", paymentSystems);
            Assert.Contains("CBDC-Gateways", paymentSystems);
            Assert.True(paymentSystems.Count >= 13);
        }

        [Fact]
        public async Task GetExchanges_ShouldReturnAllSyncedExchanges()
        {
            var response = await _client.GetAsync("/api/korenow/exchanges");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(content);

            var exchanges = result.GetProperty("exchanges").EnumerateArray().Select(s => s.GetString()).ToList();

            Assert.Contains("Binance", exchanges);
            Assert.Contains("Coinbase", exchanges);
            Assert.Contains("Huobi", exchanges);
            Assert.Contains("OKX", exchanges);
            Assert.Contains("Bybit", exchanges);
            Assert.Contains("Kraken", exchanges);
            Assert.Contains("Bitfinex", exchanges);
            Assert.Contains("Gate.io", exchanges);
            Assert.Equal(8, exchanges.Count);
        }

        [Fact]
        public async Task GetKoreIdBinding_ShouldReturnCorrectBinding()
        {
            var response = await _client.GetAsync("/api/korenow/kore-id-binding");

            response.EnsureSuccessStatusCode();
            var content = await response.Content.ReadAsStringAsync();
            var binding = JsonSerializer.Deserialize<KoreIdBinding>(content, new JsonSerializerOptions
            {
                PropertyNameCaseInsensitive = true
            });

            Assert.NotNull(binding);
            Assert.Equal("Bank of Commonwealth", binding.Entity);
            Assert.Equal("250125a1/b231f4e5-840c-0a1b-03e8-001540009abc", binding.KoreId);
            Assert.Equal("KOREVAULT-MT-13", binding.VaultId);
        }

        [Fact]
        public void KoreNowGlobalPatchService_ShouldBeRegisteredInDI()
        {
            using var scope = _factory.Services.CreateScope();
            var service = scope.ServiceProvider.GetService<IKoreNowGlobalPatchService>();

            Assert.NotNull(service);
            Assert.IsType<KoreNowGlobalPatchService>(service);
        }
    }
}
