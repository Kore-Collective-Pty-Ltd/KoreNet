using System.Net;
using KoreReconcile.Services;
using KoreReconcile.Services.Connectors;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Options;

namespace KoreReconcile.Tests
{
    public class BankConnectorRegistrationTests
    {
        [Fact]
        public void EmptyConfiguration_HasEmptyRegistryWithoutDefaultProvidersOrWorkers()
        {
            var services = new ServiceCollection();
            Assert.Same(services, services.AddKoreReconcileConnectors(Configuration()));
            using var provider = Build(services);
            using var scope = provider.CreateScope();
            var registry = scope.ServiceProvider.GetRequiredService<BankConnectorRegistry>();

            Assert.Empty(registry.BankCodes);
            Assert.Throws<KeyNotFoundException>(() => registry.Resolve("UNKNOWN"));
            AssertNoDefaults(scope.ServiceProvider);
            Assert.Empty(scope.ServiceProvider.GetServices<IHostedService>());
        }

        [Fact]
        public void DisabledBank_IsNotRegisteredAndDoesNotRequireConfiguration()
        {
            var configuration = Configuration(Bank("BANKA"), new() { ["Enabled"] = "false" });
            var services = new ServiceCollection().AddKoreReconcileConnectors(configuration);
            using var provider = Build(services);
            using var scope = provider.CreateScope();

            var registry = scope.ServiceProvider.GetRequiredService<BankConnectorRegistry>();
            Assert.Equal(new[] { "BANKA" }, registry.BankCodes);
            Assert.Null(scope.ServiceProvider.GetKeyedService<GenericHttpBankConnector>(""));
        }

        [Theory]
        [InlineData("BANKA")]
        [InlineData("banka")]
        public void DuplicateEnabledCodes_FailDuringRegistrationWithoutPartialRegistration(string duplicate)
        {
            var services = new ServiceCollection();
            Assert.Throws<OptionsValidationException>(() => services.AddKoreReconcileConnectors(
                Configuration(Bank("BANKA"), Bank(duplicate))));
            Assert.Empty(services);
        }

        [Fact]
        public void RepeatedRegistration_RejectsDuplicateCodes()
        {
            var services = new ServiceCollection().AddKoreReconcileConnectors(Configuration(Bank("BANKA")));
            Assert.Throws<OptionsValidationException>(() => services.AddKoreReconcileConnectors(Configuration(Bank("BANKA"))));
        }

        [Theory]
        [InlineData("ConnectorName", "")]
        [InlineData("ConnectorName", " ")]
        [InlineData("BankCode", "")]
        [InlineData("BankCode", " BANKA")]
        [InlineData("BaseUrl", "")]
        [InlineData("BaseUrl", "/relative")]
        [InlineData("BaseUrl", "http://banka.invalid/api/")]
        [InlineData("BaseUrl", "https://user:password@banka.invalid/api/")]
        [InlineData("BaseUrl", "https://banka.invalid/api/?query=value")]
        [InlineData("BaseUrl", "https://banka.invalid/api/#fragment")]
        public void InvalidRequiredConfiguration_FailsDuringRegistration(string field, string value)
        {
            var bank = Bank("BANKA");
            bank[field] = value;
            Assert.Throws<OptionsValidationException>(() => new ServiceCollection().AddKoreReconcileConnectors(Configuration(bank)));
        }

        [Fact]
        public void MultipleBanks_ResolveExactScopedInstancesAndAllFourProviderContracts()
        {
            var services = new ServiceCollection().AddKoreReconcileConnectors(Configuration(Bank("BANKA"), Bank("BANKB")));
            using var provider = Build(services);
            using var firstScope = provider.CreateScope();
            using var secondScope = provider.CreateScope();
            var registry = firstScope.ServiceProvider.GetRequiredService<BankConnectorRegistry>();

            Assert.Same(registry, firstScope.ServiceProvider.GetRequiredService<BankConnectorRegistry>());
            Assert.Equal(new[] { "BANKA", "BANKB" }, registry.BankCodes.OrderBy(code => code, StringComparer.Ordinal));
            foreach (var code in registry.BankCodes)
            {
                var connector = registry.Resolve(code);
                Assert.Equal(code, connector.BankCode);
                Assert.Equal(code + " read connector", connector.ConnectorName);
                Assert.True(connector.IsEnabled);
                Assert.Same(connector, registry.Resolve(code));
                Assert.Same(connector, firstScope.ServiceProvider.GetRequiredKeyedService<GenericHttpBankConnector>(code));
                Assert.Same(connector, registry.GetProvider<IMessageAckProvider>(code));
                Assert.Same(connector, registry.GetProvider<INostroProvider>(code));
                Assert.Same(connector, registry.GetProvider<IGpiProvider>(code));
                Assert.Same(connector, registry.GetProvider<IInboundVisibilityProvider>(code));
                Assert.NotSame(connector, secondScope.ServiceProvider.GetRequiredService<BankConnectorRegistry>().Resolve(code));
            }
            Assert.NotSame(registry.Resolve("BANKA"), registry.Resolve("BANKB"));
            AssertNoDefaults(firstScope.ServiceProvider);
        }

        [Theory]
        [InlineData("UNKNOWN")]
        [InlineData("banka")]
        [InlineData("BANK")]
        [InlineData("BANKA ")]
        [InlineData(" BANKA")]
        [InlineData("DISABLED")]
        public void NonExactOrDisabledBank_NeverFallsBack(string code)
        {
            var disabled = Bank("DISABLED");
            disabled["Enabled"] = "false";
            var services = new ServiceCollection().AddKoreReconcileConnectors(Configuration(Bank("BANKA"), disabled));
            using var provider = Build(services);
            using var scope = provider.CreateScope();
            var registry = scope.ServiceProvider.GetRequiredService<BankConnectorRegistry>();

            Assert.Throws<KeyNotFoundException>(() => registry.Resolve(code));
            Assert.Throws<KeyNotFoundException>(() => registry.GetProvider<IMessageAckProvider>(code));
            Assert.Null(scope.ServiceProvider.GetKeyedService<GenericHttpBankConnector>(code));
            Assert.Throws<ArgumentException>(() => registry.Resolve(""));
            Assert.Throws<ArgumentException>(() => registry.Resolve(" "));
            Assert.Throws<ArgumentNullException>(() => registry.Resolve(null!));
        }

        [Fact]
        public async Task SelectedProviders_SendOnlyToTheirConfiguredBankWithoutInventedAuthentication()
        {
            var services = new ServiceCollection().AddKoreReconcileConnectors(Configuration(Bank("BANKA"), Bank("BANKB")));
            using var bankAHandler = new RecordingHandler();
            using var bankBHandler = new RecordingHandler();
            services.AddHttpClient("BankConnector_BANKA").ConfigurePrimaryHttpMessageHandler(() => bankAHandler);
            services.AddHttpClient("BankConnector_BANKB").ConfigurePrimaryHttpMessageHandler(() => bankBHandler);
            using var provider = Build(services);
            using var scope = provider.CreateScope();
            var registry = scope.ServiceProvider.GetRequiredService<BankConnectorRegistry>();

            foreach (var code in registry.BankCodes)
            {
                Assert.True((await registry.GetProvider<IMessageAckProvider>(code).GetAckStatusAsync("reference")).Success);
                Assert.True((await registry.GetProvider<INostroProvider>(code).GetNostroStatusAsync("reference", 1m, "ZAR")).Success);
                Assert.True((await registry.GetProvider<IGpiProvider>(code).GetGpiStatusAsync("reference")).Success);
                Assert.True((await registry.GetProvider<IInboundVisibilityProvider>(code).GetInboundVisibilityAsync("reference", 1m, "ZAR")).Success);
            }

            Assert.Equal(4, bankAHandler.Requests.Count);
            Assert.Equal(4, bankBHandler.Requests.Count);
            Assert.All(bankAHandler.Requests, uri => Assert.Equal("banka.invalid", uri.Host));
            Assert.All(bankBHandler.Requests, uri => Assert.Equal("bankb.invalid", uri.Host));
        }

        [Theory]
        [InlineData("BANKA")]
        [InlineData("BANKB")]
        public void ConfiguredFactoryPrimaryHandler_DisablesRedirectsOffline(string code)
        {
            var services = new ServiceCollection().AddKoreReconcileConnectors(Configuration(Bank("BANKA"), Bank("BANKB")));
            using var provider = Build(services);
            var handler = provider.GetRequiredService<IHttpMessageHandlerFactory>().CreateHandler("BankConnector_" + code);
            while (handler is DelegatingHandler delegating)
                handler = delegating.InnerHandler!;

            var primary = Assert.IsType<HttpClientHandler>(handler);
            Assert.False(primary.AllowAutoRedirect);
            Assert.False(primary.UseCookies);
            Assert.False(primary.UseDefaultCredentials);
            Assert.Null(primary.Credentials);
            using var client = provider.GetRequiredService<IHttpClientFactory>().CreateClient("BankConnector_" + code);
            Assert.Equal(new Uri("https://" + code.ToLowerInvariant() + ".invalid/api/"), client.BaseAddress);
            Assert.Equal(TimeSpan.FromSeconds(30), client.Timeout);
            Assert.Null(client.DefaultRequestHeaders.Authorization);
        }

        [Theory]
        [InlineData("AuthType", "Bearer")]
        [InlineData("AuthType", "OAuth2")]
        [InlineData("ApiKeyHeader", "X-Api-Key")]
        [InlineData("ApiKeySecretName", "fixture-reference")]
        [InlineData("BearerTokenSecretName", "fixture-reference")]
        [InlineData("ClientIdSecretName", "fixture-reference")]
        [InlineData("ClientSecretSecretName", "fixture-reference")]
        [InlineData("CertificateSecretName", "fixture-reference")]
        public void UnsupportedAuthentication_IsRejectedBeforeAnyRequest(string field, string value)
        {
            var bank = Bank("BANKA");
            bank[field] = value;
            Assert.Throws<Microsoft.Extensions.Options.OptionsValidationException>(() =>
                new ServiceCollection().AddKoreReconcileConnectors(Configuration(bank)));
        }

        [Fact]
        public void MissingExplicitAuthenticationChoice_IsRejected()
        {
            var bank = Bank("BANKA");
            bank.Remove("AuthType");
            Assert.Throws<Microsoft.Extensions.Options.OptionsValidationException>(() =>
                new ServiceCollection().AddKoreReconcileConnectors(Configuration(bank)));
        }

        private static void AssertNoDefaults(IServiceProvider provider)
        {
            Assert.Null(provider.GetService<GenericHttpBankConnector>());
            Assert.Null(provider.GetService<IBankConnector>());
            Assert.Null(provider.GetService<IMessageAckProvider>());
            Assert.Null(provider.GetService<INostroProvider>());
            Assert.Null(provider.GetService<IGpiProvider>());
            Assert.Null(provider.GetService<IInboundVisibilityProvider>());
        }

        private static ServiceProvider Build(IServiceCollection services) => services.BuildServiceProvider(
            new ServiceProviderOptions { ValidateScopes = true, ValidateOnBuild = true });

        private static Dictionary<string, string?> Bank(string code) => new()
        {
            ["ConnectorName"] = code + " read connector",
            ["AuthType"] = "None",
            ["BankCode"] = code,
            ["BaseUrl"] = "https://" + code.ToLowerInvariant() + ".invalid/api/",
            ["RetryCount"] = "0",
            ["MessageAckEndpoint:Path"] = "ack/{uetr}",
            ["NostroEndpoint:Path"] = "nostro/{uetr}",
            ["GpiEndpoint:Path"] = "gpi/{uetr}",
            ["InboundVisibilityEndpoint:Path"] = "inbound/{uetr}"
        };

        private static IConfiguration Configuration(params Dictionary<string, string?>[] banks)
        {
            var values = new Dictionary<string, string?>();
            for (var index = 0; index < banks.Length; index++)
                foreach (var entry in banks[index])
                    values[$"KoreReconcile:Connectors:Banks:{index}:{entry.Key}"] = entry.Value;
            return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
        }

        private sealed class RecordingHandler : HttpMessageHandler
        {
            public List<Uri> Requests { get; } = new();

            protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            {
                Assert.Equal(HttpMethod.Get, request.Method);
                Assert.Null(request.Headers.Authorization);
                Assert.Null(request.Content);
                Requests.Add(request.RequestUri!);
                return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
                {
                    RequestMessage = request,
                    Content = new StringContent("{\"ackReceived\":false,\"debitConfirmed\":false,\"status\":\"ACSP\",\"onHold\":false,\"visible\":false,\"credited\":false}")
                });
            }
        }
    }
}