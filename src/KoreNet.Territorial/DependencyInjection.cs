using Microsoft.Extensions.DependencyInjection;
using KoreNet.Territorial.Engines;

namespace KoreNet.Territorial
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddKoreNetTerritorial(this IServiceCollection services)
        {
            services.AddSingleton<ITerritorialEngine, TerritorialEngine>();
            services.AddSingleton<IRecognitionEscalationEngine, RecognitionEscalationEngine>();
            services.AddSingleton<ITreatyTemplateEngine, TreatyTemplateEngine>();

            return services;
        }
    }
}
