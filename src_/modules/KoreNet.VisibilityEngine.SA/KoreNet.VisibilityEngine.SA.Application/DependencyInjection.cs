using KoreNet.VisibilityEngine.SA.Application.Services;
using KoreNet.VisibilityEngine.SA.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.VisibilityEngine.SA.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddVisibilityEngineSaApplication(this IServiceCollection services)
    {
        services.AddScoped<IApoPipeline, ApoPipelineService>();
        return services;
    }
}
