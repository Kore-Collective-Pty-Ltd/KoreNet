using Microsoft.OpenApi;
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
            options.SwaggerDoc("v1", new Microsoft.OpenApi.OpenApiInfo
            {
                Title = "KoreNet Orchestrator API",
                Version = "v77.7.7",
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
                                Contact = new Microsoft.OpenApi.OpenApiContact
                                {
                                    Name = "KoreNet Support",
                    Email = "support@korenet.cloud",
                    Url = new Uri("https://korenet.cloud/support")
                },
                License = new Microsoft.OpenApi.OpenApiLicense
                {
                    Name = "KoreNet Enterprise License",
                    Url = new Uri("https://korenet.cloud/license")
                }
            });

            options.SwaggerDoc("openbanking", new Microsoft.OpenApi.OpenApiInfo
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
                                Contact = new Microsoft.OpenApi.OpenApiContact
                                {
                                    Name = "OpenBanking Support",
                    Email = "openbanking@korenet.cloud"
                }
            });

            options.SwaggerDoc("swift", new Microsoft.OpenApi.OpenApiInfo
            {
                Title = "SWIFT Integration API",
                Version = "v77.7.7",
                Description = "SWIFT messaging, MT103/MT199, UETR tracking, and GPI integration"
            });

            options.SwaggerDoc("dashboards", new Microsoft.OpenApi.OpenApiInfo
            {
                Title = "Dashboards & Monitoring API",
                Version = "v77.7.7",
                Description = "Real-time dashboards, system health, performance metrics, and alerts"
            });

            options.SwaggerDoc("reporting", new Microsoft.OpenApi.OpenApiInfo
            {
                Title = "Reporting & Analytics API",
                Version = "v77.7.7",
                Description = "Comprehensive reporting, analytics, PDF/CSV export, and data visualization"
            });

                        // Security definitions: JWT Bearer + LICK HMAC-SHA256
                        options.AddSecurityDefinition("Bearer", new Microsoft.OpenApi.OpenApiSecurityScheme
                        {
                            Name = "Authorization",
                            Type = Microsoft.OpenApi.SecuritySchemeType.Http,
                            Scheme = "bearer",
                            BearerFormat = "JWT",
                            In = Microsoft.OpenApi.ParameterLocation.Header,
                            Description = "Enter 'Bearer {token}' — JWT issued by KoreNet Auth service"
                        });

                        options.AddSecurityDefinition("LICK", new Microsoft.OpenApi.OpenApiSecurityScheme
                        {
                            Name = "X-LICK-Signature",
                            Type = Microsoft.OpenApi.SecuritySchemeType.ApiKey,
                            In = Microsoft.OpenApi.ParameterLocation.Header,
                            Description = "LICK HMAC-SHA256 signature for high-value operations. Format: LICK {timestamp}.{nonce}.{hmac}"
                        });

                        options.AddSecurityRequirement(new Microsoft.OpenApi.OpenApiSecurityRequirement
                        {
                            {
                                new Microsoft.OpenApi.OpenApiSecurityScheme
                                {
                                    Reference = new Microsoft.OpenApi.OpenApiReference
                                    {
                                        Type = Microsoft.OpenApi.ReferenceType.SecurityScheme,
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

            options.OperationFilter<SwaggerDefaultValues>();
            options.DocumentFilter<SwaggerTagDescriptionsFilter>();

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

/// <summary>
/// Injects parameter descriptions from ApiDescription metadata into OpenAPI operations.
/// Migrated to Swashbuckle.AspNetCore / Microsoft.OpenApi v2 API.
/// </summary>
public class SwaggerDefaultValues : IOperationFilter
{
    public void Apply(OpenApiOperation operation, OperationFilterContext context)
    {
        if (operation.Parameters == null) return;
        foreach (var parameter in operation.Parameters)
        {
            var description = context.ApiDescription.ParameterDescriptions
                .FirstOrDefault(p => p.Name == parameter.Name);
            if (description == null) continue;
            parameter.Description ??= description.ModelMetadata?.Description;
            parameter.Required |= description.IsRequired;
        }
    }
}

/// <summary>
/// Attaches rich tag descriptions to the generated OpenAPI document.
/// </summary>
public class SwaggerTagDescriptionsFilter : IDocumentFilter
{
    public void Apply(OpenApiDocument swaggerDoc, DocumentFilterContext context)
    {
        swaggerDoc.Tags = new List<OpenApiTag>
        {
            new() { Name = "Dashboard",      Description = "Real-time monitoring dashboards and system health metrics" },
            new() { Name = "Reporting",      Description = "Comprehensive reporting and analytics with PDF/CSV export" },
            new() { Name = "OpenBanking",    Description = "OpenBanking API v3.1 (AISP, PISP, CBPII)" },
            new() { Name = "Swift",          Description = "SWIFT messaging and payment processing" },
            new() { Name = "SwiftCom",       Description = "swift.com portal and API integration" },
            new() { Name = "Orchestration",  Description = "Core orchestration and workflow management" },
            new() { Name = "Modules",        Description = "Module integration and management" },
            new() { Name = "Health",         Description = "Health checks and diagnostics" },
            new() { Name = "GAPA",           Description = "Governance, Attribution, Posting, Acknowledgement operations" },
            new() { Name = "Certificates",   Description = "System Clearance Certificates and Invalidation Records" }
        };
    }
}
