using Microsoft.Extensions.DependencyInjection;
using IFICH.Module.Interfaces;
using IFICH.Module.Services;

namespace IFICH.Module.Extensions
{
    /// <summary>
    /// IFICH Service Extensions - Version 77777.7.7
    /// 
    /// Dependency injection extensions for registering IFICH services.
    /// </summary>
    public static class IFICHServiceExtensions
    {
        /// <summary>
        /// Add all IFICH services to the service collection
        /// </summary>
        public static IServiceCollection AddIFICHServices(this IServiceCollection services)
        {
            services.AddSingleton<IEvidenceRegistryService, EvidenceRegistryService>();

            services.AddSingleton<ISettlementFinalityService, SettlementFinalityService>();

            services.AddSingleton<IViolationDetectionService, ViolationDetectionService>();

            services.AddSingleton<IRecognitionAuthorityService, RecognitionAuthorityService>();

            services.AddSingleton<IMessageNotarisationService, MessageNotarisationService>();

            services.AddSingleton<INettingEngineService, NettingEngineService>();

            services.AddSingleton<ILegalReplayService, LegalReplayService>();

            services.AddSingleton<ICapitalImpactService, CapitalImpactService>();

            services.AddSingleton<IRiskAssessmentService, RiskAssessmentService>();

            services.AddSingleton<IGuaranteeService, GuaranteeService>();

            return services;
        }

        /// <summary>
        /// Add IFICH Recognition Authority services only
        /// </summary>
        public static IServiceCollection AddIFICHRecognitionAuthority(this IServiceCollection services)
        {
            services.AddSingleton<IEvidenceRegistryService, EvidenceRegistryService>();
            services.AddSingleton<ISettlementFinalityService, SettlementFinalityService>();
            services.AddSingleton<IViolationDetectionService, ViolationDetectionService>();
            services.AddSingleton<IRecognitionAuthorityService, RecognitionAuthorityService>();

            return services;
        }

        /// <summary>
        /// Add IFICH Information Clearing Layer services only
        /// </summary>
        public static IServiceCollection AddIFICHInformationClearing(this IServiceCollection services)
        {
            services.AddSingleton<IEvidenceRegistryService, EvidenceRegistryService>();
            services.AddSingleton<IMessageNotarisationService, MessageNotarisationService>();

            return services;
        }

        /// <summary>
        /// Add IFICH Netting and Reconciliation services only
        /// </summary>
        public static IServiceCollection AddIFICHNettingReconciliation(this IServiceCollection services)
        {
            services.AddSingleton<IEvidenceRegistryService, EvidenceRegistryService>();
            services.AddSingleton<INettingEngineService, NettingEngineService>();

            return services;
        }

        /// <summary>
        /// Add IFICH Evidence and Truth Registry services only
        /// </summary>
        public static IServiceCollection AddIFICHEvidenceRegistry(this IServiceCollection services)
        {
            services.AddSingleton<IEvidenceRegistryService, EvidenceRegistryService>();
            services.AddSingleton<ILegalReplayService, LegalReplayService>();

            return services;
        }

        /// <summary>
        /// Add IFICH Capital and Risk Interface services only
        /// </summary>
        public static IServiceCollection AddIFICHCapitalRisk(this IServiceCollection services)
        {
            services.AddSingleton<IEvidenceRegistryService, EvidenceRegistryService>();
            services.AddSingleton<ICapitalImpactService, CapitalImpactService>();
            services.AddSingleton<IRiskAssessmentService, RiskAssessmentService>();
            services.AddSingleton<IGuaranteeService, GuaranteeService>();

            return services;
        }
    }
}
