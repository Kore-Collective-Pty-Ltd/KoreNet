using System;
using System.Linq;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// DI wiring for <see cref="CorrelationEnforcingMessageBus"/>.
    ///
    /// Decorates the single canonical <see cref="IMessageBus"/> registration
    /// (the plain <c>MessageBus</c> or the <c>EventHubMirroringMessageBus</c>
    /// factory installed by <c>AddCommonFabric</c>) so correlationId is enforced
    /// at the one messaging seam rather than at 100+ call-sites.
    /// </summary>
    /// <remarks>
    /// It <em>replaces</em> the existing descriptor (remove + re-add as a factory)
    /// rather than adding a second one, so <c>ValidateCommonFabricMessaging</c>
    /// still sees exactly one IMessageBus registered via an ImplementationFactory
    /// (both invariants it checks). Call this AFTER <c>AddCommonFabric</c>.
    /// </remarks>
    public static class CorrelationEnforcementRegistration
    {
        /// <summary>
        /// Wrap the registered <see cref="IMessageBus"/> so every
        /// <see cref="IMessageBus.PublishAsync{T}(string,T)"/> is correlation-checked.
        /// Defaults to <see cref="CorrelationEnforcementMode.Enforce"/> (fail-closed).
        /// </summary>
        public static IServiceCollection AddCorrelationEnforcement(
            this IServiceCollection services,
            CorrelationEnforcementMode mode = CorrelationEnforcementMode.Enforce)
        {
            if (services is null) throw new ArgumentNullException(nameof(services));

            var inner = services.LastOrDefault(d => d.ServiceType == typeof(IMessageBus));
            if (inner is null)
            {
                throw new InvalidOperationException(
                    "AddCorrelationEnforcement must be called AFTER AddCommonFabric — " +
                    "no IMessageBus registration was found to decorate.");
            }

            services.Remove(inner);
            services.Add(new ServiceDescriptor(
                typeof(IMessageBus),
                sp =>
                {
                    var innerBus = (IMessageBus)Materialize(sp, inner);
                    var logger = sp.GetRequiredService<ILogger<CorrelationEnforcingMessageBus>>();
                    return new CorrelationEnforcingMessageBus(innerBus, logger, mode);
                },
                inner.Lifetime));

            return services;
        }

        private static object Materialize(IServiceProvider sp, ServiceDescriptor descriptor)
        {
            if (descriptor.ImplementationInstance is not null)
                return descriptor.ImplementationInstance;
            if (descriptor.ImplementationFactory is not null)
                return descriptor.ImplementationFactory(sp);
            if (descriptor.ImplementationType is not null)
                return ActivatorUtilities.CreateInstance(sp, descriptor.ImplementationType);
            throw new InvalidOperationException(
                "Cannot decorate the IMessageBus descriptor: it has no instance, factory, or implementation type.");
        }
    }
}
