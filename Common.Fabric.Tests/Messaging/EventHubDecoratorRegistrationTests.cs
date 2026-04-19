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
    }
}
