using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// DI registration for the payment-truth guard stores. Registers each guard
    /// contract as a singleton resolved through <see cref="PaymentTruthStores"/>:
    /// durable JSONL backing when <c>PaymentTruth:StoreDirectory</c> /
    /// <c>SettlementTruth:DurableStoreDirectory</c> (or the corresponding
    /// environment variables) is configured; in-memory backing only outside
    /// Production; fail-closed in Production without a durable path.
    /// </summary>
    public static class PaymentTruthServiceCollectionExtensions
    {
        /// <summary>
        /// Register all payment-truth guard stores. Pass the host
        /// <see cref="IConfiguration"/> so <c>PaymentTruth:StoreDirectory</c> and
        /// <c>PaymentTruth:Environment</c> are honored; environment variables are
        /// always honored as a fallback.
        /// </summary>
        public static IServiceCollection AddPaymentTruthGuards(
            this IServiceCollection services, IConfiguration? configuration = null)
        {
            ArgumentNullException.ThrowIfNull(services);

            services.AddSingleton<ISettlementEvidenceRegister>(
                _ => PaymentTruthStores.ResolveEvidenceRegister(configuration));
            services.AddSingleton<IInternalOutcomeDecisionLedger>(
                _ => PaymentTruthStores.ResolveDecisionLedger(configuration: configuration));
            services.AddSingleton<IAtomicityGuard>(
                _ => PaymentTruthStores.ResolveAtomicityGuard(configuration: configuration));
            services.AddSingleton<IDuplicateExecutionGuard>(
                _ => PaymentTruthStores.ResolveDuplicateExecutionGuard(configuration: configuration));
            services.AddSingleton<ISettlementExecutionGuard>(
                _ => PaymentTruthStores.ResolveExecutionGuard(configuration));

            return services;
        }
    }
}
