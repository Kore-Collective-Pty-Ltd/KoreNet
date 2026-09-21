using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Kore.ISO20022.Services;
using Kore.ISO20022.Validation;
using Kore.ISO20022.Repositories;

namespace Kore.ISO20022;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddIso20022Services(this IServiceCollection services, IConfiguration configuration)
    {
        services.Configure<Iso20022Options>(configuration.GetSection("Iso20022"));
        
        services.AddScoped<IUetrService, UetrService>();
        services.AddScoped<IIsoMessageProcessor, IsoMessageProcessor>();
        services.AddScoped<IPaymentStatusService, PaymentStatusService>();
        
        services.AddSingleton<IMessageValidator, IsoMessageValidator>();
        services.AddSingleton<ISchemaValidator, XmlSchemaValidator>();
        
        services.AddScoped<ITransactionRepository, TransactionRepository>();
        services.AddScoped<IMessageLogRepository, MessageLogRepository>();
        
        services.AddSingleton<IIsoMessageFactory, IsoMessageFactory>();
        
        return services;
    }
}

public class Iso20022Options
{
    public bool SchemaValidationEnabled { get; set; } = true;
    public string UetrNamespace { get; set; } = "urn:iso:std:iso:20022:tech:xsd";
    public string SchemaDirectory { get; set; } = "XmlSchemas";
    public Dictionary<string, string> SchemaVersions { get; set; } = new(StringComparer.Ordinal);
}
