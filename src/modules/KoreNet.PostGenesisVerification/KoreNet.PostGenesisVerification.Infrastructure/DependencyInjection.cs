using KoreNet.PostGenesisVerification.Application;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using KoreNet.PostGenesisVerification.Infrastructure.Persistence;
using KoreNet.PostGenesisVerification.Infrastructure.Repositories;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Common.Persistence;

namespace KoreNet.PostGenesisVerification.Infrastructure;

public static class DependencyInjection
{
    public static IServiceCollection AddPostGenesisVerificationInfrastructure(
        this IServiceCollection services, IConfiguration configuration)
    {
        var connectionString = configuration.GetConnectionString("GenesisDb")
            ?? configuration.GetConnectionString("DefaultConnection")
            ?? configuration.GetValue<string>("Data:PostgresConnectionString")
            ?? throw new InvalidOperationException(
                "No PostgreSQL connection string found. Configure 'ConnectionStrings:GenesisDb', 'ConnectionStrings:DefaultConnection', or 'Data:PostgresConnectionString'.");

        services.AddDbContext<VerificationDbContext>(options =>
            options.UseKoreDb(connectionString, configuration));

        // Application layer: verifiers, orchestrator
        services.AddPostGenesisVerificationApplication();

        // Repositories
        services.AddScoped<IVerificationRunRepository, VerificationRunRepository>();
        services.AddScoped<IVerificationSectionResultRepository, VerificationSectionResultRepository>();
        services.AddScoped<IVerificationCheckEntryRepository, VerificationCheckEntryRepository>();
        services.AddScoped<IVerificationAuditRepository, VerificationAuditRepository>();
        services.AddScoped<IVerificationReportRepository, VerificationReportRepository>();

        return services;
    }
}
