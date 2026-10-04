using KoreNet.Payments.SA.Application.Services;
using KoreNet.Payments.SA.Core.Interfaces;
using KoreNet.Payments.SA.Infrastructure.Outbox;
using KoreNet.Payments.SA.Infrastructure.Persistence;
using KoreNet.Payments.SA.Infrastructure.Persistence.Repositories;
using KoreNet.Payments.SA.Infrastructure.Workers;
using KoreNet.Persistence.Postgres.Extensions;
using KoreNet.Persistence.Postgres.Interceptors;
using KoreNet.Persistence.Postgres.MultiTenancy;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Common.Persistence;

namespace KoreNet.Payments.SA.Infrastructure.Extensions;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddPaymentsSAInfrastructure(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        services.AddSingleton<ITenantContextAccessor, TenantContextAccessor>();
        services.AddScoped<AuditInterceptor>();
        services.AddScoped<DomainEventInterceptor>();

        var connectionString = configuration.GetConnectionString("PaymentsSA")
            ?? configuration.GetConnectionString("Postgres")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING");

        services.AddDbContext<PaymentsSADbContext>((sp, options) =>
        {
            options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", "payments_sa");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorCodesToAdd: null);
                npgsqlOptions.CommandTimeout(30);
            }, sqlserver: npgsqlOptions =>
            {
                npgsqlOptions.MigrationsHistoryTable("__ef_migrations_history", "payments_sa");
                npgsqlOptions.EnableRetryOnFailure(
                    maxRetryCount: 5,
                    maxRetryDelay: TimeSpan.FromSeconds(30),
                    errorNumbersToAdd: null);
                npgsqlOptions.CommandTimeout(30);
            });

            var auditInterceptor = sp.GetRequiredService<AuditInterceptor>();
            var domainEventInterceptor = sp.GetRequiredService<DomainEventInterceptor>();
            options.AddInterceptors(auditInterceptor, domainEventInterceptor);
        });

        services.AddScoped<IPaymentsUnitOfWork, PaymentsUnitOfWork>();
        services.AddScoped<ITransactionRepository, TransactionRepository>();
        services.AddScoped<IClearingConfirmationRepository, ClearingConfirmationRepository>();
        services.AddScoped<IComplianceEventRepository, ComplianceEventRepository>();
        services.AddScoped<IVisibilityStateLogRepository, VisibilityStateLogRepository>();

        services.AddScoped<TransactionService>();
        services.AddScoped<TransactionQueryService>();
        services.AddScoped<ISettlementReconciler, SettlementReconcilerService>();
        services.AddScoped<IPostingEscalationService, PostingEscalationService>();

        services.AddSingleton(new OutboxProcessorOptions
        {
            PollingIntervalSeconds = configuration.GetValue("Outbox:PollingIntervalSeconds", 5),
            BatchSize = configuration.GetValue("Outbox:BatchSize", 100),
            MaxRetries = configuration.GetValue("Outbox:MaxRetries", 5),
            ErrorBackoffSeconds = configuration.GetValue("Outbox:ErrorBackoffSeconds", 30)
        });
        services.AddHostedService<OutboxProcessorWorker>();
        services.AddHostedService<VisibilityPipelineWorker>();

        services.AddHealthChecks()
            .AddDbContextCheck<PaymentsSADbContext>(
                name: "payments-sa-db",
                tags: new[] { "ready", "db" });

        return services;
    }
}
