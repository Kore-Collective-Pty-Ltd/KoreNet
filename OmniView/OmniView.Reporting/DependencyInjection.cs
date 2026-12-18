using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using OmniView.Core.Configuration;
using OmniView.Reporting.Services;

namespace OmniView.Reporting
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddOmniViewReporting(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.Configure<OmniViewConfiguration>(configuration.GetSection("OmniView"));

            services.AddScoped<ReportGenerator>();

            return services;
        }
    }
}
