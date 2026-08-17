using Microsoft.Extensions.DependencyInjection;
using KoreChain.Validators.Types;
using KoreChain.Validators.Services;
using Microsoft.Extensions.Logging;
using System;
using System.Linq;
using System.Reflection;
using KoreIdSvc = Common.Fabric.Services.IKoreIdService;

namespace KoreChain.Validators.Services
{
    public static class ValidatorFactory
    {
        public static IServiceCollection AddKoreValidators(this IServiceCollection services)
        {
            services.AddSingleton<ValidatorConfiguration>(provider => 
                new ValidatorConfiguration
                {
                    FailFast = true,
                    MaxParallelValidations = 4,
                    EnableDetailedLogging = true,
                    EnableQuantumValidation = true,
                    ConsensusAlgorithm = "KORE_HYBRID_CONSENSUS",
                    MinimumConfidenceThreshold = 0.95
                });

            services.AddSingleton<IConsensusMechanism, KoreConsensusMechanism>();

            services.AddSingleton<IValidationLayer>(provider =>
                new SyntaxValidationLayer(
                    provider.GetRequiredService<ILogger<SyntaxValidationLayer>>(),
                    provider.GetRequiredService<KoreIdSvc>()));
            services.AddSingleton<IValidationLayer>(provider =>
                new SemanticValidationLayer(provider.GetRequiredService<ILogger<SemanticValidationLayer>>()));
            services.AddSingleton<IValidationLayer>(provider =>
                new CryptographicValidationLayer(provider.GetRequiredService<ILogger<CryptographicValidationLayer>>()));
            services.AddSingleton<IValidationLayer>(provider =>
                new EconomicValidationLayer(provider.GetRequiredService<ILogger<EconomicValidationLayer>>()));
            services.AddSingleton<IValidationLayer>(provider =>
                new ConsensusValidationLayer(
                    provider.GetRequiredService<IConsensusMechanism>(),
                    provider.GetRequiredService<ILogger<ConsensusValidationLayer>>()));

            services.AddSingleton<IBlockValidator, AdvancedValidator>();
            services.AddSingleton<ITransactionValidator, AdvancedValidator>();

            services.AddSingleton<ParallelValidator>();
            services.AddSingleton<ValidatorCompositor>();

            services.AddChainValidatorServices();

            return services;
        }

        /// <summary>
        /// Registers every per-chain validator service against its own interface.
        /// Registered by convention because there are over a hundred of them and a
        /// hand-maintained list silently omits whichever chain was added last.
        /// </summary>
        public static IServiceCollection AddChainValidatorServices(this IServiceCollection services)
        {
            foreach (var (contract, implementation) in DiscoverChainValidatorServices())
            {
                services.AddScoped(contract, implementation);
            }

            return services;
        }

        /// <summary>Concrete chain validator services paired with the interface they expose.</summary>
        public static (Type Contract, Type Implementation)[] DiscoverChainValidatorServices()
        {
            var types = typeof(ValidatorFactory).Assembly.GetTypes();

            return types
                .Where(t => t.IsClass
                            && !t.IsAbstract
                            && t.Name.EndsWith("ValidatorService", StringComparison.Ordinal))
                .Select(t => (
                    Contract: t.GetInterfaces().FirstOrDefault(i => i.Name == "I" + t.Name),
                    Implementation: t))
                .Where(pair => pair.Contract is not null)
                .Select(pair => (pair.Contract!, pair.Implementation))
                .ToArray();
        }
    }
}
