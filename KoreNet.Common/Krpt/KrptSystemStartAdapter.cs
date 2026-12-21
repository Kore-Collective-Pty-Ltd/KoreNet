using System.Diagnostics;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

namespace KoreNet.Common.Krpt;

public sealed record KrptSystemStartHostContext(
    string TenantId, string ServiceId, string InstanceId,
    KrptExecutionMode EvaluationMode = KrptExecutionMode.Observe);

public sealed class KrptSystemStartAdapter : BackgroundService
{
    public const string ActivitySourceName = "KoreNet.Krpt.SystemStart";
    private static readonly ActivitySource Traces = new(ActivitySourceName);
    private readonly KrptSystemStartProducer _producer;
    private readonly KrptDispatcher _dispatcher;
    private readonly KrptSystemStartHandler _handler;
    private readonly KrptExecutionMode _mode;
    public KrptDispatchResult? LastResult { get; private set; }

    public KrptSystemStartAdapter(KrptSystemStartProducer producer, KrptSystemStartHandler handler,
        KrptTriggerRegistry registry, KrptSystemStartHostContext context)
    {
        if (context.EvaluationMode is not (KrptExecutionMode.Observe or KrptExecutionMode.Validate))
            throw new ArgumentException("START supports only Observe or explicit Validate evaluation.", nameof(context));
        _producer = producer;
        _dispatcher = new KrptDispatcher(registry, [handler]);
        _handler = handler;
        _mode = context.EvaluationMode;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var observation = await _producer.WaitForObservationAsync(stoppingToken);
        using var activity = Traces.StartActivity("krpt.system.start.dispatch", ActivityKind.Internal);
        activity?.SetTag("correlationId", observation.CorrelationId);
        activity?.SetTag("sourceEventId", observation.SourceEventId);
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(stoppingToken);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        var result = await _dispatcher.DispatchAsync(observation with { ExecutionMode = _mode }, ct: deadline.Token);
        if (result.Refusal == KrptRefusalReason.ObserveMode)
            await _handler.RecordObservationAsync(deadline.Token);
        else if (!result.Executed)
            throw new InvalidOperationException("START evaluation refused; no successful observation was asserted.");
        LastResult = result;
    }
}

public static class KrptSystemStartRegistration
{
    public static IServiceCollection AddKrptSystemStart(this IServiceCollection services,
        KrptSystemStartHostContext context)
    {
        ArgumentNullException.ThrowIfNull(context);
        if (!KrptSystemStartProducer.ValidToken(context.TenantId) ||
            !KrptSystemStartProducer.ValidToken(context.ServiceId) ||
            !KrptSystemStartProducer.ValidToken(context.InstanceId) ||
            context.EvaluationMode is not (KrptExecutionMode.Observe or KrptExecutionMode.Validate))
            throw new ArgumentException("Trusted START host context and Observe/Validate mode are required.", nameof(context));
        if (services.Any(descriptor => descriptor.ServiceType == typeof(KrptSystemStartHostContext)))
            throw new InvalidOperationException("START must be registered only once per host process.");
        services.AddSingleton(context);
        services.AddSingleton(provider => new KrptSystemStartProducer(
            provider.GetRequiredService<IHostApplicationLifetime>(), provider.GetRequiredService<KrptTriggerRegistry>(),
            context.TenantId, context.ServiceId, context.InstanceId));
        services.AddSingleton<KrptSystemStartHandler>();
        services.AddSingleton<KrptSystemStartAdapter>();
        services.AddSingleton<IHostedService>(provider => provider.GetRequiredService<KrptSystemStartAdapter>());
        return services;
    }
}