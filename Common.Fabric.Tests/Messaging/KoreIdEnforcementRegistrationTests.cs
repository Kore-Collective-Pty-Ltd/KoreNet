using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Xunit;

namespace Common.Fabric.Tests.Messaging
{
    public class KoreIdEnforcementRegistrationTests
    {
        private static ServiceCollection BaseServices()
        {
            var services = new ServiceCollection();
            services.AddLogging();
            // Simulate the single canonical IMessageBus that AddCommonFabric installs.
            services.AddScoped<IMessageBus, RecordingMessageBus>();
            return services;
        }

        [Fact]
        public void Decorates_KeepsExactlyOneRegistration_ForValidatorSafety()
        {
            var services = BaseServices();
            services.AddKoreIdEnforcement(KoreIdEnforcementMode.Enforce);

            var count = services.Count(d => d.ServiceType == typeof(IMessageBus));
            Assert.Equal(1, count); // ValidateCommonFabricMessaging invariant #2

            var only = services.Last(d => d.ServiceType == typeof(IMessageBus));
            Assert.NotNull(only.ImplementationFactory); // invariant #3 (factory-based)
        }

        [Fact]
        public void ResolvedBus_IsKoreIdEnforcingDecorator()
        {
            var services = BaseServices();
            services.AddKoreIdEnforcement(KoreIdEnforcementMode.Enforce);
            using var sp = services.BuildServiceProvider();

            var bus = sp.GetRequiredService<IMessageBus>();
            Assert.IsType<KoreIdEnforcingMessageBus>(bus);
        }

        [Fact]
        public async Task Enforce_FailsClosedThroughResolvedBus_WhenNoKoreId()
        {
            var services = BaseServices();
            services.AddKoreIdEnforcement(KoreIdEnforcementMode.Enforce);
            using var sp = services.BuildServiceProvider();
            var bus = sp.GetRequiredService<IMessageBus>();

            await Assert.ThrowsAsync<InvalidOperationException>(
                () => bus.PublishAsync("settlement-events", new { Amount = 1 }));
        }

        [Fact]
        public void ThrowsIfCalledBeforeAnyMessageBusRegistered()
        {
            var services = new ServiceCollection();
            services.AddLogging();
            Assert.Throws<InvalidOperationException>(
                () => services.AddKoreIdEnforcement(KoreIdEnforcementMode.Enforce));
        }

        [Fact]
        public void ComposesWithCorrelationEnforcement_OuterIsKoreId()
        {
            var services = BaseServices();
            services.AddCorrelationEnforcement(CorrelationEnforcementMode.Enforce);
            services.AddKoreIdEnforcement(KoreIdEnforcementMode.Enforce);

            // Still exactly one registration (validator-safe) after both decorators.
            var count = services.Count(d => d.ServiceType == typeof(IMessageBus));
            Assert.Equal(1, count);

            using var sp = services.BuildServiceProvider();
            var bus = sp.GetRequiredService<IMessageBus>();
            Assert.IsType<KoreIdEnforcingMessageBus>(bus); // last-added decorator is outermost
        }

        private sealed class RecordingMessageBus : IMessageBus
        {
            public List<string> PublishedTopics { get; } = new();
            public Task PublishAsync<T>(string topic, T message) { PublishedTopics.Add(topic); return Task.CompletedTask; }
            public Task<T?> RequestAsync<T>(string topic, object request) where T : class => Task.FromResult<T?>(null);
            public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => Task.CompletedTask;
            public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => Task.CompletedTask;
            public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => Task.CompletedTask;
            public Task PublishSecurityEventAsync(string eventType, object data) => Task.CompletedTask;
        }
    }
}
