using KoreNet.Channel.SA.Application.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Channel.SA.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddChannelSaApplication(this IServiceCollection services)
    {
        services.AddScoped<IChannelRefreshService, ChannelRefreshService>();
        return services;
    }
}
