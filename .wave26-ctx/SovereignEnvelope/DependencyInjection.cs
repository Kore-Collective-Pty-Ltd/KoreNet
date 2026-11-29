using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using SovereignEnvelope.Interceptors;
using SovereignEnvelope.Middleware;

namespace SovereignEnvelope;

public static class DependencyInjection
{
    /// <summary>
    /// Registers SovereignEnvelope middleware and gRPC interceptor.
    /// Call before <c>AddCommonFabric</c> in Program.cs.
    /// </summary>
    public static IServiceCollection AddSovereignEnvelope(
        this IServiceCollection services,
        Action<SovereignEnvelopeOptions>? configure = null)
    {
        var opts = new SovereignEnvelopeOptions();
        configure?.Invoke(opts);
        services.AddSingleton(opts);
        services.AddSingleton<GrpcSovereignEnvelopeInterceptor>();
        return services;
    }

    /// <summary>
    /// Inserts the <see cref="SovereignEnvelopeMiddleware"/> into the ASP.NET Core pipeline.
    /// Must be called BEFORE <c>UseAuthentication</c> / <c>UseAuthorization</c>.
    /// </summary>
    public static IApplicationBuilder UseSovereignEnvelope(this IApplicationBuilder app)
        => app.UseMiddleware<SovereignEnvelopeMiddleware>();
}
