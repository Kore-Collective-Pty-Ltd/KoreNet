using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using KoreNet.Verification.Clients;
using KoreNet.Verification.Interfaces;
using KoreNet.Verification.Models;
using KoreNet.Verification.Services;

namespace KoreNet.Verification;

public static class DependencyInjection
{
    /// <summary>
    /// Register all KoreNet Verification services including:
    /// - Company Registration Verification (CIPC, Companies House)
    /// - SWIFT/BIC Verification
    /// - Unified Entity Verification Layer
    /// </summary>
    public static IServiceCollection AddKoreNetVerification(
        this IServiceCollection services, IConfiguration configuration)
    {
        // Bind configuration
        services.Configure<VerificationOptions>(
            configuration.GetSection(VerificationOptions.SectionName));

        // Register HTTP clients
        services.AddHttpClient<CompaniesHouseClient>(client =>
        {
            client.Timeout = TimeSpan.FromSeconds(30);
            client.DefaultRequestHeaders.Add("Accept", "application/json");
        });

        services.AddHttpClient<CipcClient>(client =>
        {
            client.Timeout = TimeSpan.FromSeconds(30);
        });

        services.AddHttpClient<SwiftBicClient>(client =>
        {
            client.Timeout = TimeSpan.FromSeconds(15);
            client.DefaultRequestHeaders.Add("Accept", "application/json");
        });

        // Register services
        services.AddScoped<ICompanyRegistrationService, CompanyRegistrationService>();
        services.AddScoped<ISwiftBicVerificationService, SwiftBicVerificationService>();
        services.AddScoped<IEntityVerificationService, EntityVerificationService>();

        return services;
    }

    /// <summary>
    /// Register verification services with default options (no configuration binding).
    /// Useful for CLI tools or standalone usage.
    /// </summary>
    public static IServiceCollection AddKoreNetVerification(this IServiceCollection services)
    {
        services.Configure<VerificationOptions>(_ => { });

        services.AddHttpClient<CompaniesHouseClient>(client =>
        {
            client.Timeout = TimeSpan.FromSeconds(30);
            client.DefaultRequestHeaders.Add("Accept", "application/json");
        });

        services.AddHttpClient<CipcClient>(client =>
        {
            client.Timeout = TimeSpan.FromSeconds(30);
        });

        services.AddHttpClient<SwiftBicClient>(client =>
        {
            client.Timeout = TimeSpan.FromSeconds(15);
            client.DefaultRequestHeaders.Add("Accept", "application/json");
        });

        services.AddScoped<ICompanyRegistrationService, CompanyRegistrationService>();
        services.AddScoped<ISwiftBicVerificationService, SwiftBicVerificationService>();
        services.AddScoped<IEntityVerificationService, EntityVerificationService>();

        return services;
    }
}
