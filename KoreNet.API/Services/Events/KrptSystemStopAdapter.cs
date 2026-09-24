using System.Diagnostics;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Messaging;

public sealed record KrptSystemStopHostContext(string TenantId, string ServiceIdentity, string InstanceId);

public sealed class KrptSystemStopAdapter : IHostedLifecycleService
{
    private readonly IHostApplicationLifetime _lifetime;
    private readonly KrptTriggerRegistry _registry;
    private readonly KrptSystemStopHostContext _context;
    private readonly IKrptSystemStopAuditSink _audit;
    private readonly ILogger<KrptSystemStopHandler> _logger;
    private readonly TimeProvider _clock;
    private readonly TimeSpan _shutdownTimeout;
    private readonly object _sync = new();
    private CancellationTokenRegistration _registration;
    private KrptEnvelope? _observation;
    private Task? _dispatch;

    public KrptSystemStopAdapter(IHostApplicationLifetime lifetime, KrptTriggerRegistry registry,
        KrptSystemStopHostContext context, IKrptSystemStopAuditSink audit,
        ILogger<KrptSystemStopHandler> logger, IOptions<HostOptions> hostOptions, TimeProvider? clock = null)
    {
        ArgumentNullException.ThrowIfNull(lifetime);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(context);
        ArgumentNullException.ThrowIfNull(audit);
        ArgumentNullException.ThrowIfNull(logger);
        ArgumentNullException.ThrowIfNull(hostOptions);
        if (!KrptSystemStopHandler.ValidToken(context.TenantId) ||
            !KrptSystemStopHandler.ValidToken(context.ServiceIdentity) ||
            !KrptSystemStopHandler.ValidToken(context.InstanceId))
            throw new ArgumentException("Trusted tenant, service identity and process instance are required.", nameof(context));
        _shutdownTimeout = hostOptions.Value.ShutdownTimeout;
        if (_shutdownTimeout <= TimeSpan.Zero || _shutdownTimeout > TimeSpan.FromMinutes(5))
            throw new ArgumentOutOfRangeException(nameof(hostOptions));
        _lifetime = lifetime;
        _registry = registry;
        _context = context;
        _audit = audit;
        _logger = logger;
        _clock = clock ?? TimeProvider.System;
    }

    public KrptDispatchResult? LastResult { get; private set; }

    public Task StartAsync(CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        RequireContract();
        _registration = _lifetime.ApplicationStopping.Register(Capture);
        return Task.CompletedTask;
    }

    public Task StoppingAsync(CancellationToken cancellationToken)
    {
        lock (_sync)
        {
            if (_observation is null || !_lifetime.ApplicationStopping.IsCancellationRequested)
                throw new InvalidOperationException("ApplicationStopping has not been observed; STOP cannot be asserted.");
            return _dispatch ??= DispatchAsync(_observation, cancellationToken);
        }
    }

    public Task StopAsync(CancellationToken cancellationToken)
    {
        _registration.Dispose();
        return Task.CompletedTask;
    }

    public Task StartingAsync(CancellationToken cancellationToken) => Task.CompletedTask;
    public Task StartedAsync(CancellationToken cancellationToken) => Task.CompletedTask;
    public Task StoppedAsync(CancellationToken cancellationToken) => Task.CompletedTask;

    private void Capture()
    {
        lock (_sync)
        {
            if (_observation is not null) return;
            var spec = _registry.Get(KrptSystemStopHandler.Id);
            var sourceEventId = Guid.NewGuid().ToString("D");
            _observation = new KrptEnvelope
            {
                TriggerId = spec.Id, Domain = spec.Domain, Kind = spec.Kind, Version = _registry.SchemaVersion,
                Risk = spec.Risk, Authorization = spec.Authorization, ExecutionMode = spec.Mode, Boundary = spec.Boundary,
                AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
                KrptId = Guid.NewGuid().ToString("D"), CorrelationId = Activity.Current?.TraceId.ToString() ?? Guid.NewGuid().ToString("D"),
                CausationId = sourceEventId, SourceEventId = sourceEventId, IdempotencyKey = sourceEventId,
                OrganizationId = _context.TenantId, ActorId = _context.ServiceIdentity, EntityId = _context.InstanceId,
                EntityType = "HostProcess", SourceSystem = KrptSystemStopHandler.Source,
                CurrentState = "Stopping", EvidenceReferences = Array.AsReadOnly(new[] { $"host-lifetime:ApplicationStopping:{sourceEventId}" }),
                CreatedAt = _clock.GetUtcNow(), Timeout = _shutdownTimeout,
            };
        }
    }

    private async Task DispatchAsync(KrptEnvelope envelope, CancellationToken ct)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(_shutdownTimeout);
        var handler = new KrptSystemStopHandler(envelope,
            () => _lifetime.ApplicationStopping.IsCancellationRequested, _audit, _logger, _shutdownTimeout, _clock);
        try
        {
            RequireContract();
            var result = await new KrptDispatcher(_registry, [handler]).DispatchAsync(envelope, ct: deadline.Token);
            if (!result.Executed) await handler.RecordDispatchRefusalAsync(deadline.Token);
            LastResult = result;
        }
        catch (Exception)
        {
            if (!deadline.IsCancellationRequested)
                await handler.RecordDeliveryFailureAsync(deadline.Token);
            throw new InvalidOperationException("STOP observation delivery is unconfirmed; no replay was attempted.");
        }
    }

    private void RequireContract()
    {
        var spec = _registry.Get(KrptSystemStopHandler.Id);
        if (_registry.SchemaVersion != "1.0.0" || spec.Domain != "SYSTEM" || spec.Kind != KrptKind.Event ||
            spec.Mode != KrptExecutionMode.Observe || spec.Risk != KrptRisk.Low ||
            spec.Authorization != KrptAuthorization.Service || spec.Boundary != KrptBoundary.InternalTruth ||
            spec.AuditClassification != "OPERATIONAL" || spec.DataClassification != "INTERNAL" ||
            spec.IsGated || spec.RunbookId is not null || spec.ApprovalPolicyKey is not null || spec.RbacRoles.Count != 0)
            throw new InvalidOperationException("KRPT.SYSTEM.STOP catalog contract changed; review required.");
    }
}