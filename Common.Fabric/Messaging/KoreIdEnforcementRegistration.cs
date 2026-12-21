using System;
using System.Linq;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// DI wiring for <see cref="KoreIdEnforcingMessageBus"/>.
    ///
    /// Decorates the single canonical <see cref="IMessageBus"/> registration
    /// (the plain <c>MessageBus</c>, the <c>EventHubMirroringMessageBus</c>
    /// factory installed by <c>AddCommonFabric</c>, or an already-wrapped
    /// <see cref="CorrelationEnforcingMessageBus"/>) so a KoreID is enforced at
    /// the one messaging seam rather than at 100+ call-sites.
    /// </summary>
    /// <remarks>
    /// It <em>replaces</em> the existing descriptor (remove + re-add as a factory)
    /// rather than adding a second one, so <c>ValidateCommonFabricMessaging</c>
    /// still sees exactly one IMessageBus registered via an ImplementationFactory
    /// (both invariants it checks). Call this AFTER <c>AddCommonFabric</c> (and,
    /// if used, AFTER <c>AddCorrelationEnforcement</c> so the two decorators
    /// compose — each publish is then checked for correlationId AND koreId).
    /// </remarks>
    public static class KoreIdEnforcementRegistration
    {
        /// <summary>
        /// Wrap the registered <see cref="IMessageBus"/> so every
        /// <see cref="IMessageBus.PublishAsync{T}(string,T)"/> is KoreID-checked.
        /// Defaults to <see cref="KoreIdEnforcementMode.Enforce"/> (fail-closed).
        /// </summary>
        /// <param name="services">The service collection.</param>
        /// <param name="mode">Off / Warn / Enforce.</param>
        /// <param name="requirePredecessor">
        /// When true, each message must ALSO carry a sender/predecessor KoreID so
        /// the KoreID lineage chain (message KoreID → sender KoreID) is unbroken.
        /// </param>
        public static IServiceCollection AddKoreIdEnforcement(
            this IServiceCollection services,
            KoreIdEnforcementMode mode = KoreIdEnforcementMode.Enforce,
            bool requirePredecessor = false)
        {
            if (services is null) throw new ArgumentNullException(nameof(services));

            var inner = services.LastOrDefault(d => d.ServiceType == typeof(IMessageBus));
            if (inner is null)
            {
                throw new InvalidOperationException(
                    "AddKoreIdEnforcement must be called AFTER AddCommonFabric — " +
                    "no IMessageBus registration was found to decorate.");
            }

            services.Remove(inner);
            services.Add(new ServiceDescriptor(
                typeof(IMessageBus),
                sp =>
                {
                    var innerBus = (IMessageBus)Materialize(sp, inner);
                    var logger = sp.GetRequiredService<ILogger<KoreIdEnforcingMessageBus>>();
                    return new KoreIdEnforcingMessageBus(innerBus, logger, mode, requirePredecessor);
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
