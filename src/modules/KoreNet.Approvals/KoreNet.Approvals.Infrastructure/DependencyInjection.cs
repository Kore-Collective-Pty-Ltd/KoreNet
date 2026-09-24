using KoreNet.Approvals.Core.Interfaces;
using KoreNet.Approvals.Infrastructure.Persistence;
using KoreNet.Approvals.Infrastructure.Repositories;
using KoreNet.Persistence.Postgres.Extensions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Approvals.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddApprovalsInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        services.AddKoreNetPostgres<ApprovalsDbContext>(configuration);
        services.AddScoped<IApprovalRepository, ApprovalRepository>();
        services.AddScoped<IApprovalStepRepository, ApprovalStepRepository>();
        services.AddScoped<IApprovalAuditRepository, ApprovalAuditRepository>();
        return services;
    }
}
