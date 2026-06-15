using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Builder;

namespace Common.Fabric.Security
{
    public static class MilitaryGradeSecurityExtensions
    {
        public static IServiceCollection AddMilitaryGradeSecurity(this IServiceCollection services)
        {
            services.AddSingleton<IMilitaryGradeSecurity, MilitaryGradeSecurity>();
            services.AddSingleton<IIntrusionDetectionSystem, IntrusionDetectionSystem>();
            
            return services;
        }

        public static IApplicationBuilder UseMilitaryGradeSecurity(this IApplicationBuilder app)
        {
            app.UseMiddleware<ZeroTrustMiddleware>();
            
            return app;
        }
    }
}
