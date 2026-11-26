using KoreNet.Common.Krpt;
using System.Collections.ObjectModel;
using System.Security.Claims;
using KoreNet.Persistence.SqlServer.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using MSTeamsNotification.Module.Services;
using System.Data.Common;

namespace KoreNet.API.Messaging;

public sealed class KrptUetrOutboxHostBinding
{
    public DbDataSource DataSource { get; }
    public IReadOnlyDictionary<string, Guid> AuthenticatedTenants { get; }
    public string ExclusiveConsumerContractReference { get; }

    public KrptUetrOutboxHostBinding(DbDataSource dataSource,
        IReadOnlyDictionary<string, Guid> authenticatedTenants, string exclusiveConsumerContractReference)
    {
        ArgumentNullException.ThrowIfNull(dataSource);
        ArgumentNullException.ThrowIfNull(authenticatedTenants);
        var csb = new DbConnectionStringBuilder { ConnectionString = dataSource.ConnectionString };
        var database = (csb.TryGetValue("Database", out var db) ? db : csb.TryGetValue("Initial Catalog", out var ic) ? ic : null) as string;
        if (string.IsNullOrWhiteSpace(database))
            throw new ArgumentException("An explicitly selected existing database is required.", nameof(dataSource));
        if (string.IsNullOrWhiteSpace(exclusiveConsumerContractReference))
            throw new ArgumentException("A reviewed public.outbox_messages ownership contract excluding UETR audit rows from every other consumer is required.", nameof(exclusiveConsumerContractReference));
        if (authenticatedTenants.Count is < 1 or > 100 || authenticatedTenants.Any(pair =>
                string.IsNullOrWhiteSpace(pair.Key) || pair.Key != pair.Key.Trim() || pair.Value == Guid.Empty) ||
            authenticatedTenants.Values.Distinct().Count() != authenticatedTenants.Count)
            throw new ArgumentException("An unambiguous, bounded mapping of authenticated tenant claims to authorized database tenants is required.", nameof(authenticatedTenants));
        DataSource = dataSource;
        AuthenticatedTenants = new ReadOnlyDictionary<string, Guid>(
            new Dictionary<string, Guid>(authenticatedTenants, StringComparer.Ordinal));
        ExclusiveConsumerContractReference = exclusiveConsumerContractReference;
    }

    public Guid ResolveTenant(ClaimsPrincipal principal)
    {
        ArgumentNullException.ThrowIfNull(principal);
        var claims = principal.Identities.Where(identity => identity.IsAuthenticated)
            .SelectMany(identity => identity.FindAll("tenant")).Select(claim => claim.Value).ToArray();
        if (claims.Length != 1 || !AuthenticatedTenants.TryGetValue(claims[0], out var tenantId))
            throw new UnauthorizedAccessException("Exactly one authorized authenticated tenant claim is required for UETR audit acceptance.");
        return tenantId;
    }
}

public sealed record KrptUetrOutboxOptions
{
    public bool Enabled { get; init; }
    public int MaxAttempts { get; init; } = 3;
    public TimeSpan DeliveryTimeout { get; init; } = TimeSpan.FromSeconds(5);
    public TimeSpan AttemptTimeout { get; init; } = TimeSpan.FromSeconds(15);
    public TimeSpan PollInterval { get; init; } = TimeSpan.FromSeconds(10);

    public void Validate()
    {
        if (MaxAttempts is < 1 or > 10 || DeliveryTimeout < TimeSpan.FromSeconds(1) ||
            DeliveryTimeout > TimeSpan.FromSeconds(30) || AttemptTimeout <= DeliveryTimeout ||
            AttemptTimeout > TimeSpan.FromSeconds(120) || PollInterval < TimeSpan.FromSeconds(1) ||
            PollInterval > TimeSpan.FromMinutes(5))
            throw new InvalidOperationException("UETR replay requires 1-10 attempts, a 1-30s delivery deadline, a larger attempt deadline up to 120s, and a 1-300s poll/backoff interval.");
    }
}

public static class KrptUetrOutboxRegistration
{
    public static IServiceCollection AddKrptUetrAuditDelivery(this IServiceCollection services,
        IConfiguration configuration, Func<IServiceProvider, IEventPublisher> publisherFactory,
        KrptUetrOutboxHostBinding? binding = null)
    {
        ArgumentNullException.ThrowIfNull(services);
        ArgumentNullException.ThrowIfNull(configuration);
        ArgumentNullException.ThrowIfNull(publisherFactory);
        var section = configuration.GetSection("Krpt:Uetr:Outbox");
        var allowedKeys = new[] { "Enabled", "MaxAttempts", "DeliveryTimeoutSeconds", "AttemptTimeoutSeconds", "PollIntervalSeconds" };
        if (section.GetChildren().Any(child => !allowedKeys.Contains(child.Key, StringComparer.OrdinalIgnoreCase) || child.GetChildren().Any()))
            throw new InvalidOperationException("Unknown UETR outbox configuration; tenant/database ownership and response semantics cannot be supplied by configuration.");
        var enabled = section["Enabled"];
        if (enabled is not null && !bool.TryParse(enabled, out _))
            throw new InvalidOperationException("Krpt:Uetr:Outbox:Enabled must be true or false.");
        var options = new KrptUetrOutboxOptions
        {
            Enabled = enabled is not null && bool.Parse(enabled),
            MaxAttempts = ReadInt(section, "MaxAttempts", 3),
            DeliveryTimeout = TimeSpan.FromSeconds(ReadInt(section, "DeliveryTimeoutSeconds", 5)),
            AttemptTimeout = TimeSpan.FromSeconds(ReadInt(section, "AttemptTimeoutSeconds", 15)),
            PollInterval = TimeSpan.FromSeconds(ReadInt(section, "PollIntervalSeconds", 10)),
        };
        options.Validate();
        if (options.Enabled && binding is null)
            throw new InvalidOperationException("UETR outbox cannot autoactivate: the parent must supply an explicit existing DbDataSource, authenticated tenant mapping, and reviewed outbox_messages exclusive-consumer contract. Synchronous audited HTTP semantics must remain unchanged.");
        if (options.Enabled && string.IsNullOrWhiteSpace(configuration["Krpt:Uetr:TeamsChannelId"]))
            throw new InvalidOperationException("Krpt:Uetr:TeamsChannelId is required for replay failure routing.");
        if (services.Any(descriptor => descriptor.ServiceType == typeof(IKrptUetrAuditSink)))
            throw new InvalidOperationException("UETR audit delivery is already registered; recursive or competing decoration is not permitted.");

        services.TryAddTransient<KrptUetrAuditSink>(provider => new KrptUetrAuditSink(
            publisherFactory(provider), provider.GetRequiredService<ITeamsNotificationService>(), configuration,
            provider.GetRequiredService<ILogger<KrptUetrAuditSink>>()));
        services.AddTransient<IKrptUetrAuditSink>(provider => provider.GetRequiredService<KrptUetrAuditSink>());
        if (!options.Enabled)
            return services;

        services.AddSingleton(binding!);
        services.AddSingleton(options);
        services.AddHttpContextAccessor();
        services.AddScoped<SqlServerKrptAuditOutbox>(provider => new SqlServerKrptAuditOutbox(
            binding!.DataSource, provider.GetRequiredService<ILogger<SqlServerKrptAuditOutbox>>()));
        services.AddScoped<KrptUetrAuditAcceptance>();
        services.AddSingleton<IHostedService>(provider => new KrptUetrOutboxReplayWorker(
            binding!, options, provider.GetRequiredService<IServiceScopeFactory>(), publisherFactory, configuration,
            provider.GetRequiredService<ILogger<KrptUetrOutboxReplayWorker>>()));
        return services;
    }

    private static int ReadInt(IConfiguration section, string key, int fallback)
    {
        var value = section[key];
        if (value is null)
            return fallback;
        return int.TryParse(value, System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out var parsed)
            ? parsed : throw new InvalidOperationException("UETR outbox numeric settings must be bounded positive integers.");
    }
}

public sealed record KrptUetrAuditAcceptanceReceipt(Guid MessageId, Guid TenantId, string CorrelationId)
{
    public string Status => "DURABLY_ACCEPTED";
    public bool DeliveryConfirmed => false;
}

public sealed class KrptUetrAuditAcceptance(KrptUetrOutboxHostBinding binding, IHttpContextAccessor contextAccessor,
    SqlServerKrptAuditOutbox outbox, KrptUetrAuditSink delivery)
{
    public async Task<KrptUetrAuditAcceptanceReceipt> EnqueueAsync(KrptUetrAudit audit, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(audit);
        var context = contextAccessor.HttpContext
            ?? throw new UnauthorizedAccessException("Authenticated HTTP tenant context is required for UETR audit acceptance.");
        var tenantId = binding.ResolveTenant(context.User);
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct, context.RequestAborted);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        var sink = new KrptUetrOutboxAuditSink(tenantId, outbox, delivery);
        try
        {
            var id = await sink.EnqueueAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
            return new KrptUetrAuditAcceptanceReceipt(id, tenantId, audit.CorrelationId);
        }
        catch (Exception) when (!ct.IsCancellationRequested && !context.RequestAborted.IsCancellationRequested)
        {
            using var failureDeadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            await delivery.PublishAsync(audit with
            {
                EventType = "krpt.uetr.audit.failed", Status = "OUTBOX_ACCEPTANCE_FAILED_OR_UNKNOWN",
                TimestampUtc = DateTimeOffset.UtcNow,
            }, failureDeadline.Token).WaitAsync(failureDeadline.Token);
            throw new InvalidOperationException("UETR durable audit acceptance failed or its acknowledgement is unknown.");
        }
    }
}
