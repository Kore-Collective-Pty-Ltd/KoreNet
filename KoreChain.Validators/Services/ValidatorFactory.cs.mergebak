using Microsoft.Extensions.DependencyInjection;
using KoreChain.Validators.Types;
using KoreChain.Validators.Services;
using Microsoft.Extensions.Logging;

namespace KoreChain.Validators.Services
{
    public static class ValidatorFactory
    {
        public static IServiceCollection AddKoreValidators(this IServiceCollection services)
        {
            services.AddSingleton<ValidatorConfiguration>(provider =>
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
                new SyntaxValidationLayer(provider.GetRequiredService<ILogger<SyntaxValidationLayer>>()));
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

            
            services.AddSingleton<IConsensusMechanism, KoreConsensusMechanism>();
            
            services.AddSingleton<IValidationLayer>(provider => 
                new SyntaxValidationLayer(provider.GetRequiredService<ILogger<SyntaxValidationLayer>>()));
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
            
            return services;
        }
    }
}
