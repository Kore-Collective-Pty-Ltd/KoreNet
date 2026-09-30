using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Clients;
using KoreNet.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Messaging.Extensions;

/// <summary>
/// PRODUCTION ENFORCEMENT: KoreNet on Azure uses Azure Service Bus as the sole event bus transport.
/// No RabbitMQ (not deployed in-cluster). No Redis pub/sub for eventing (Azure-managed Redis is cache-only).
/// No in-cluster Postgres for eventing. All event-driven communication goes through Azure Service Bus.
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Registers KoreNet messaging with Azure Service Bus as the sole event bus.
    /// Legacy config keys (EnableRabbitMQ, EnableRedis, UseFailover) are ignored —
    /// Azure Service Bus is always the only transport on KoreNet Azure infrastructure.
    /// </summary>
    public static IServiceCollection AddKoreNetMessaging(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddSingleton<IMessageSerializer, JsonMessageSerializer>();
        services.AddSingleton<IMessageEncryptor, DefaultMessageEncryptor>();

        // PRODUCTION ENFORCEMENT: Azure Service Bus is the only event bus on KoreNet.
        // RabbitMQ is not deployed in-cluster. Redis is Azure-managed cache only, not an event transport.
        services.AddSingleton<ServiceBusEventBus>();
        services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<ServiceBusEventBus>());
        services.AddSingleton<IEventPublisher>(sp => sp.GetRequiredService<IEventBus>());
        services.AddSingleton<IEventSubscriber>(sp => sp.GetRequiredService<IEventBus>());

        services.AddKoreOrchestratorUetrSearchClient(configuration);

        return services;
    }

    /// <summary>
    /// Explicit Azure Service Bus-only registration. Identical to AddKoreNetMessaging on KoreNet Azure.
    /// </summary>
    public static IServiceCollection AddKoreNetServiceBusOnly(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddSingleton<IMessageSerializer, JsonMessageSerializer>();
        services.AddSingleton<IMessageEncryptor, DefaultMessageEncryptor>();
        services.AddSingleton<ServiceBusEventBus>();
        services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<ServiceBusEventBus>());
        services.AddSingleton<IEventPublisher>(sp => sp.GetRequiredService<IEventBus>());
        services.AddSingleton<IEventSubscriber>(sp => sp.GetRequiredService<IEventBus>());

        services.AddKoreOrchestratorUetrSearchClient(configuration);

        return services;
    }

    /// <summary>
    /// Registers the remote KoreOrchestrator UETR search client so the optional
    /// IKoreOrchestratorUetrSearchService cross-search dependency resolves in
    /// per-module (standalone) deployments. In-process composed hosts can override
    /// this with the local implementation by registering it afterwards.
    /// Base URL resolution order: KOREORCHESTRATOR_ENDPOINT, KoreOrchestrator:ApiBaseUrl,
    /// then the fleet-default cluster DNS name.
    /// </summary>
    public static IServiceCollection AddKoreOrchestratorUetrSearchClient(this IServiceCollection services, IConfiguration configuration)
    {
        var endpoint = configuration["KOREORCHESTRATOR_ENDPOINT"]
            ?? configuration["KoreOrchestrator:ApiBaseUrl"]
            ?? "http://koreorchestrator.korenet.svc:80";

        services.AddTransient<ServiceJwtTokenHandler>();
        services.AddHttpClient<IKoreOrchestratorUetrSearchService, KoreOrchestratorUetrSearchClient>(client =>
        {
            client.BaseAddress = new Uri(endpoint.TrimEnd('/') + "/");
            client.Timeout = TimeSpan.FromSeconds(30);
        })
        // KoreOrchestrator's UETR endpoints are [Authorize] — attach a self-issued
        // service JWT signed with the shared fleet HMAC secret so in-cluster calls pass.
        .AddHttpMessageHandler<ServiceJwtTokenHandler>();

        return services;
    }
}
