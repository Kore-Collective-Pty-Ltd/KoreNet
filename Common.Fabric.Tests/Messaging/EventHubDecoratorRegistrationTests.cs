using System;
using System.Collections.Generic;
using System.Linq;
using Common.Fabric;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace Common.Fabric.Tests.Messaging
{
    /// <summary>
    /// Regression guard for the DI wiring that the
    /// <see cref="EventHubMirroringMessageBus"/> decorator depends on. The Devin
    /// Review on PR #4430 caught <c>KoreBridge.Module/Program.cs</c> re-registering
    /// <see cref="IMessageBus"/> as a singleton <b>after</b> calling
    /// <see cref="DependencyInjection.AddCommonFabric"/>, which silently bypassed
    /// the decorator (last registration wins) and excluded KoreBridge from the
    /// control-plane Event Hub fan-out.
    ///
    /// These tests do not stand up the full transitive graph (
    /// <see cref="DependencyInjection.AddCommonFabric"/> registers 100+ services
    /// that need real configuration); instead they inspect the last
    /// <see cref="ServiceDescriptor"/> for <see cref="IMessageBus"/> after
    /// <c>AddCommonFabric</c> runs. If a future edit re-introduces a late
    /// override of <see cref="IMessageBus"/>, these assertions start failing.
    /// </summary>
    public class EventHubDecoratorRegistrationTests
    {
        [Fact]
        public void AddCommonFabric_WhenEventHubDisabled_RegistersPlainScopedMessageBus()
        {
            var services = new ServiceCollection();
            var config = BuildConfig(eventHubEnabled: false);

            services.AddCommonFabric(config);

            var descriptor = LastMessageBusDescriptor(services);
            Assert.Equal(ServiceLifetime.Scoped, descriptor.Lifetime);
            Assert.Equal(typeof(MessageBus), descriptor.ImplementationType);
            Assert.Null(descriptor.ImplementationFactory);
        }

        [Fact]
        public void AddCommonFabric_WhenEventHubEnabled_RegistersScopedEventHubMirroringDecorator()
        {
            var services = new ServiceCollection();
            var config = BuildConfig(eventHubEnabled: true);

            services.AddCommonFabric(config);

            var descriptor = LastMessageBusDescriptor(services);
            Assert.Equal(ServiceLifetime.Scoped, descriptor.Lifetime);
            // Decorator is registered via factory, not ImplementationType.
            Assert.Null(descriptor.ImplementationType);
            Assert.NotNull(descriptor.ImplementationFactory);
        }

        [Fact]
        public void AddCommonFabric_EventHubEnabled_AlsoRegistersConcreteMessageBusForDecoratorResolution()
        {
            // The decorator factory resolves the concrete MessageBus via
            // sp.GetRequiredService<MessageBus>(); if that registration is ever
            // dropped, the factory will NRE at first publish.
            var services = new ServiceCollection();
            var config = BuildConfig(eventHubEnabled: true);

            services.AddCommonFabric(config);

            Assert.Contains(services, sd =>
                sd.ServiceType == typeof(MessageBus) &&
                sd.ImplementationType == typeof(MessageBus) &&
                sd.Lifetime == ServiceLifetime.Scoped);
        }

        [Fact]
        public void AddCommonFabric_EventHubEnabled_RegistersSingletonKoreEventHubPublisher()
        {
            // The producer pool (ConcurrentDictionary<string, Lazy<EventHubProducerClient>>)
            // must be singleton so the per-hub EventHubProducerClient / AMQP
            // connection is reused across scopes. Scoped would defeat the pool
            // and also re-open the captive-dependency risk we already fixed.
            var services = new ServiceCollection();
            var config = BuildConfig(eventHubEnabled: true);

            services.AddCommonFabric(config);

            var descriptor = services.Last(sd => sd.ServiceType == typeof(IKoreEventHubPublisher));
            Assert.Equal(ServiceLifetime.Singleton, descriptor.Lifetime);
            Assert.Equal(typeof(KoreEventHubPublisher), descriptor.ImplementationType);
        }

        [Fact]
        public void AddCommonFabric_EventHubDisabled_RegistersSingletonNoopKoreEventHubPublisher()
        {
            var services = new ServiceCollection();
            var config = BuildConfig(eventHubEnabled: false);

            services.AddCommonFabric(config);

            var descriptor = services.Last(sd => sd.ServiceType == typeof(IKoreEventHubPublisher));
            Assert.Equal(ServiceLifetime.Singleton, descriptor.Lifetime);
            Assert.Equal(typeof(NoopKoreEventHubPublisher), descriptor.ImplementationType);
        }

        private static IConfiguration BuildConfig(bool eventHubEnabled)
        {
            var values = new Dictionary<string, string?>
            {
                ["KoreNet:EventHub:Enabled"] = eventHubEnabled ? "true" : "false",
            };
            return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
        }

        private static ServiceDescriptor LastMessageBusDescriptor(IServiceCollection services)
        {
            // Last registration wins on resolution — this is exactly the rule
            // that let KoreBridge's singleton override shadow AddCommonFabric.
            var descriptor = services.LastOrDefault(sd => sd.ServiceType == typeof(IMessageBus));
            Assert.NotNull(descriptor);
            return descriptor!;
        }

        // --- TryAdd* + ValidateCommonFabricMessaging regression guard ---

        [Fact]
        public void AddCommonFabric_WithPriorIMessageBusRegistration_HonoursExistingRegistrationViaTryAdd()
        {
            // AddCommonFabric now uses TryAddScoped<IMessageBus>, so a module
            // that pre-registers a custom bus (e.g. an in-memory test bus)
            // keeps its registration and AddCommonFabric no-ops. This test
            // asserts the raw TryAdd behaviour only — it does NOT call the
            // validator because with eventHubEnabled=true a pre-registration
            // would legitimately be flagged by failure-mode (3) below.
            var services = new ServiceCollection();
            services.AddSingleton<IMessageBus, FakeMessageBus>();

            services.AddCommonFabric(BuildConfig(eventHubEnabled: true));

            var messageBusDescriptors = services.Where(sd => sd.ServiceType == typeof(IMessageBus)).ToList();
            Assert.Single(messageBusDescriptors);
            Assert.Equal(typeof(FakeMessageBus), messageBusDescriptors[0].ImplementationType);
            Assert.Equal(ServiceLifetime.Singleton, messageBusDescriptors[0].Lifetime);
        }

        [Fact]
        public void AddCommonFabric_WithPriorIKoreEventHubPublisherRegistration_HonoursExistingRegistrationViaTryAdd()
        {
            var services = new ServiceCollection();
            services.AddSingleton<IKoreEventHubPublisher, FakeKoreEventHubPublisher>();

            services.AddCommonFabric(BuildConfig(eventHubEnabled: true));

            var publisherDescriptors = services.Where(sd => sd.ServiceType == typeof(IKoreEventHubPublisher)).ToList();
            Assert.Single(publisherDescriptors);
            Assert.Equal(typeof(FakeKoreEventHubPublisher), publisherDescriptors[0].ImplementationType);
        }

        [Fact]
        public void ValidateCommonFabricMessaging_WithCleanRegistration_DoesNotThrow()
        {
            var services = new ServiceCollection();
            services.AddCommonFabric(BuildConfig(eventHubEnabled: true));

            var ex = Record.Exception(() => services.ValidateCommonFabricMessaging());
            Assert.Null(ex);
        }

        [Fact]
        public void ValidateCommonFabricMessaging_WithoutAddCommonFabric_Throws()
        {
            // Failure mode (1): validator called without AddCommonFabric.
            var services = new ServiceCollection();

            var ex = Assert.Throws<InvalidOperationException>(() => services.ValidateCommonFabricMessaging());
            Assert.Contains("Common.Fabric marker", ex.Message);
            Assert.Contains("AddCommonFabric", ex.Message);
        }

        [Fact]
        public void ValidateCommonFabricMessaging_WithLateIMessageBusOverride_Throws()
        {
            // Failure mode (2): reproduces the KoreBridge #4431 class of bug —
            // module registered IMessageBus as a singleton AFTER AddCommonFabric,
            // silently shadowing the decorator. Validate() catches it at startup.
            var services = new ServiceCollection();
            services.AddCommonFabric(BuildConfig(eventHubEnabled: true));
            services.AddSingleton<IMessageBus, FakeMessageBus>();

            var ex = Assert.Throws<InvalidOperationException>(() => services.ValidateCommonFabricMessaging());
            Assert.Contains("IMessageBus", ex.Message);
            Assert.Contains("FakeMessageBus", ex.Message);
            Assert.Contains("shadow", ex.Message, StringComparison.OrdinalIgnoreCase);
        }

        [Fact]
        public void ValidateCommonFabricMessaging_WithLateIKoreEventHubPublisherOverride_Throws()
        {
            var services = new ServiceCollection();
            services.AddCommonFabric(BuildConfig(eventHubEnabled: true));
            services.AddSingleton<IKoreEventHubPublisher, FakeKoreEventHubPublisher>();

            var ex = Assert.Throws<InvalidOperationException>(() => services.ValidateCommonFabricMessaging());
            Assert.Contains("IKoreEventHubPublisher", ex.Message);
            Assert.Contains("FakeKoreEventHubPublisher", ex.Message);
        }

        [Fact]
        public void ValidateCommonFabricMessaging_WithPreAddCommonFabricIMessageBusAndEventHubEnabled_Throws()
        {
            // Failure mode (3): KoreNet.API/Program.cs:232 class of bug (the regression
            // this PR introduced and then caught). Pre-AddCommonFabric registration of
            // IMessageBus caused TryAddScoped to silently no-op, so the EventHub
            // mirroring decorator was never installed even though KoreNet:EventHub:Enabled=true.
            var services = new ServiceCollection();
            services.AddScoped<IMessageBus, MessageBus>();

            services.AddCommonFabric(BuildConfig(eventHubEnabled: true));

            var ex = Assert.Throws<InvalidOperationException>(() => services.ValidateCommonFabricMessaging());
            Assert.Contains("decorator factory", ex.Message, StringComparison.OrdinalIgnoreCase);
            Assert.Contains("pre-AddCommonFabric", ex.Message, StringComparison.OrdinalIgnoreCase);
            Assert.Contains("MessageBus", ex.Message);
        }

        [Fact]
        public void ValidateCommonFabricMessaging_WithPreRegistrationOverrideAndEventHubDisabled_DoesNotThrow()
        {
            // Supported escape hatch: pre-register a custom bus for tests and
            // disable EventHub. TryAdd* no-ops, validate sees exactly one
            // descriptor, no decorator is expected, passes.
            var services = new ServiceCollection();
            services.AddSingleton<IMessageBus, FakeMessageBus>();
            services.AddSingleton<IKoreEventHubPublisher, FakeKoreEventHubPublisher>();
            services.AddCommonFabric(BuildConfig(eventHubEnabled: false));

            var ex = Record.Exception(() => services.ValidateCommonFabricMessaging());
            Assert.Null(ex);
        }

        private sealed class FakeMessageBus : IMessageBus
        {
            public Task PublishAsync<T>(string topic, T message) => Task.CompletedTask;
            public Task<T?> RequestAsync<T>(string topic, object request) where T : class => Task.FromResult<T?>(null);
            public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => Task.CompletedTask;
            public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => Task.CompletedTask;
            public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => Task.CompletedTask;
            public Task PublishSecurityEventAsync(string eventType, object data) => Task.CompletedTask;
        }

        private sealed class FakeKoreEventHubPublisher : IKoreEventHubPublisher
        {
            public bool IsEnabled => false;
            public Task SendAsync(string eventHubName, string partitionKey, string payload, System.Threading.CancellationToken cancellationToken = default)
                => Task.CompletedTask;
        }
    }
}
