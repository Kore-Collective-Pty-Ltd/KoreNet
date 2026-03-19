using Microsoft.OpenApi.Models;
using Swashbuckle.AspNetCore.SwaggerGen;

namespace KoreOrchestrator.Module.Configuration;

/// <summary>
/// </summary>
public static class SwaggerConfiguration
{
    public static IServiceCollection AddComprehensiveSwagger(this IServiceCollection services)
    {
        services.AddSwaggerGen(options =>
        {
            options.SwaggerDoc("v1", new OpenApiInfo
            {
                Title = "KoreNet Orchestrator API",
                Version = "v7.7.7",
                Description = @"
# KoreNet Comprehensive Orchestration API

Complete orchestration platform integrating 28+ modules with advanced cross-module coordination, AI/ML capabilities, and blockchain integration.

## Features
- **28 Module Integrations**: GlobalPassport, Symbolic, Quest, SWIFT, swift.com, and 23 more
- **Three-Tier Failover**: Azure Service Bus → Redis → gRPC for maximum reliability
- **Real-time Dashboards**: Comprehensive monitoring and analytics
- **OpenBanking API**: Full v3.1 compliance (AISP, PISP, CBPII)
- **Advanced Reporting**: PDF, CSV, and interactive reports
- **Enterprise Security**: JWT + LICK HMAC-SHA256 dual authentication

## Authentication
All endpoints require JWT Bearer token authentication. Some endpoints also require LICK HMAC-SHA256 signatures for enhanced security.

## Module Categories
- **Financial**: Treasury, Escrow, Settlement, SWIFT
- **Compliance**: AML, KYC, Governance, Regulatory
- **Infrastructure**: Fabric, Azure Service Bus, Redis, gRPC
- **Monitoring**: KorePulse, KoreGuard, Watchdog, KoreDoctor
- **Integration**: GlobalMesh, ApiKoreMesh, Portal
",
                Contact = new OpenApiContact
                {
                    Name = "KoreNet Support",
                    Email = "support@korenet.cloud",
                    Url = new Uri("https://korenet.cloud/support")
                },
                License = new OpenApiLicense
                {
                    Name = "KoreNet Enterprise License",
                    Url = new Uri("https://korenet.cloud/license")
                }
            });

            options.SwaggerDoc("openbanking", new OpenApiInfo
            {
                Title = "KoreNet OpenBanking API v3.1",
                Version = "v3.1",
                Description = @"
# OpenBanking API v3.1 Implementation

Full compliance with OpenBanking UK standards for Account Information Service Providers (AISP), Payment Initiation Service Providers (PISP), and Card Based Payment Instrument Issuers (CBPII).

## Supported Services
- **AISP**: Account information, balances, transactions
- **PISP**: Payment initiation, payment status
- **CBPII**: Funds confirmation

## Standards Compliance
- OpenBanking UK v3.1
- PSD2 Regulatory Technical Standards
- Strong Customer Authentication (SCA)
- ISO 20022 messaging
",
                Contact = new OpenApiContact
                {
                    Name = "OpenBanking Support",
                    Email = "openbanking@korenet.cloud"
                }
            });

            options.SwaggerDoc("swift", new OpenApiInfo
            {
                Title = "SWIFT Integration API",
                Version = "v7.7.7",
                Description = "SWIFT messaging, MT103/MT199, UETR tracking, and GPI integration"
            });

            options.SwaggerDoc("dashboards", new OpenApiInfo
            {
                Title = "Dashboards & Monitoring API",
                Version = "v7.7.7",
                Description = "Real-time dashboards, system health, performance metrics, and alerts"
            });

            options.SwaggerDoc("reporting", new OpenApiInfo
            {
                Title = "Reporting & Analytics API",
                Version = "v7.7.7",
                Description = "Comprehensive reporting, analytics, PDF/CSV export, and data visualization"
            });

            options.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
            {
                Description = "JWT Authorization header using the Bearer scheme. Example: \"Authorization: Bearer {token}\"",
                Name = "Authorization",
                In = ParameterLocation.Header,
                Type = SecuritySchemeType.ApiKey,
                Scheme = "Bearer"
            });

            options.AddSecurityDefinition("LICK", new OpenApiSecurityScheme
            {
                Description = "LICK HMAC-SHA256 signature authentication. Requires x-lick-ts and x-lick-sig headers.",
                Name = "x-lick-sig",
                In = ParameterLocation.Header,
                Type = SecuritySchemeType.ApiKey
            });

            options.AddSecurityRequirement(new OpenApiSecurityRequirement
            {
                {
                    new OpenApiSecurityScheme
                    {
                        Reference = new OpenApiReference
                        {
                            Type = ReferenceType.SecurityScheme,
                            Id = "Bearer"
                        }
                    },
                    Array.Empty<string>()
                }
            });

            var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
            var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
            if (File.Exists(xmlPath))
            {
                options.IncludeXmlComments(xmlPath);
            }

            // TODO: Re-enable after migrating filter classes to OpenApi v2 API
            // options.OperationFilter<SwaggerDefaultValues>();
            // options.OperationFilter<SwaggerExamplesFilter>();
            // options.DocumentFilter<SwaggerTagDescriptionsFilter>();
            // options.SchemaFilter<SwaggerSchemaExamplesFilter>();

            options.EnableAnnotations();

            options.TagActionsBy(api => new[] { api.GroupName ?? api.ActionDescriptor.RouteValues["controller"] ?? "Default" });
            options.DocInclusionPredicate((docName, apiDesc) =>
            {
                if (docName == "v1") return true;
                
                var controllerName = apiDesc.ActionDescriptor.RouteValues["controller"];
                return docName.ToLower() switch
                {
                    "openbanking" => controllerName == "OpenBanking",
                    "swift" => controllerName == "Swift" || controllerName == "SwiftCom",
                    "dashboards" => controllerName == "Dashboard",
                    "reporting" => controllerName == "Reporting",
                    _ => false
                };
            });
        });

        return services;
    }
}

// TODO: These Swagger filter classes use types from Microsoft.OpenApi.Models which was
// removed in Microsoft.OpenApi 2.0.0 (used by Swashbuckle.AspNetCore 10.1.4).
// They need to be migrated to the OpenApi v2 API surface before re-enabling.
#if OPENAPI_V1_COMPAT
public class SwaggerDefaultValues : IOperationFilter
{
    public void Apply(OpenApiOperation operation, OperationFilterContext context)
    {
        if (operation.Parameters == null) return;

        foreach (var parameter in operation.Parameters)
        {
            var description = context.ApiDescription.ParameterDescriptions
                .First(p => p.Name == parameter.Name);

            parameter.Description ??= description.ModelMetadata?.Description;

            if (parameter.Schema.Default == null && description.DefaultValue != null)
            {
                parameter.Schema.Default = new Microsoft.OpenApi.Any.OpenApiString(description.DefaultValue.ToString());
            }

            parameter.Required |= description.IsRequired;
        }
    }
}

public class SwaggerExamplesFilter : IOperationFilter
{
    public void Apply(OpenApiOperation operation, OperationFilterContext context)
    {
        if (operation.RequestBody?.Content != null)
        {
            foreach (var content in operation.RequestBody.Content)
            {
                if (content.Key == "application/json")
                {
                    content.Value.Example = GetExampleForSchema(content.Value.Schema, context);
                }
            }
        }

        foreach (var response in operation.Responses)
        {
            if (response.Value.Content != null)
            {
                foreach (var content in response.Value.Content)
                {
                    if (content.Key == "application/json")
                    {
                        content.Value.Example = GetExampleForSchema(content.Value.Schema, context);
                    }
                }
            }
        }
    }

    private Microsoft.OpenApi.Any.IOpenApiAny? GetExampleForSchema(OpenApiSchema schema, OperationFilterContext context)
    {
        return null;
    }
}

public class SwaggerTagDescriptionsFilter : IDocumentFilter
{
    public void Apply(OpenApiDocument swaggerDoc, DocumentFilterContext context)
    {
        swaggerDoc.Tags = new List<OpenApiTag>
        {
            new() { Name = "Dashboard", Description = "Real-time monitoring dashboards and system health metrics" },
            new() { Name = "Reporting", Description = "Comprehensive reporting and analytics with PDF/CSV export" },
            new() { Name = "OpenBanking", Description = "OpenBanking API v3.1 (AISP, PISP, CBPII)" },
            new() { Name = "Swift", Description = "SWIFT messaging and payment processing" },
            new() { Name = "SwiftCom", Description = "swift.com portal and API integration" },
            new() { Name = "Orchestration", Description = "Core orchestration and workflow management" },
            new() { Name = "Modules", Description = "Module integration and management" },
            new() { Name = "Health", Description = "Health checks and diagnostics" }
        };
    }
}

public class SwaggerSchemaExamplesFilter : ISchemaFilter
{
    public void Apply(OpenApiSchema schema, SchemaFilterContext context)
    {
    }
}
#endif
