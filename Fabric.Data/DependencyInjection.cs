using System;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Repositories;
using Fabric.Data.Repositories.Impl;
using Fabric.Data.Services;
using Fabric.Data.Services.SettlementAuthority;
using Common.Fabric;
using Common.Fabric.Services.UnifiedAccount;

namespace Fabric.Data
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddFabricData(this IServiceCollection services, IConfiguration cfg)
        {
            var fabricDbCs = cfg.GetConnectionString("FabricDb");
            if (string.IsNullOrWhiteSpace(fabricDbCs) || fabricDbCs.StartsWith("${") || fabricDbCs.StartsWith("#{"))
            {
                fabricDbCs = Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb");
            }

            services.AddDbContext<FabricDbContext>(o =>
                o.UseNpgsql(fabricDbCs ?? throw new InvalidOperationException(
                    "[DB-CONNECTION] FabricDb connection string not found. " +
                    "Set ConnectionStrings:FabricDb in appsettings, or FABRIC_DB_CONNECTION_STRING env var. " +
                    "Format: Host=<server>;Database=<db>;Username=<user>;Password=<pass>;SSL Mode=Require"))
                .ConfigureWarnings(w => w.Ignore(Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning)));
            services.AddScoped<IVaultRepository, VaultRepository>();
            services.AddScoped<IIdentityRepository, IdentityRepository>();
            services.AddScoped<IValueRepository, ValueRepository>();
            services.AddScoped<ISequenceRepository, SequenceRepository>();
            services.AddScoped<IBankAccountPairingRepository, BankAccountPairingRepository>();
            services.AddScoped<IULLRepository, ULLRepository>();
            services.AddScoped<IStagedTransactionRepository, StagedTransactionRepository>();
            services.AddScoped<INostroRepository, NostroRepository>();
            services.AddScoped<ILinkedBankAccountStore, LinkedBankAccountStore>();

            services.AddScoped<VaultGrpcService>();
            services.AddScoped<IdentityGrpcService>();
            services.AddScoped<ValuesGrpcService>();
            services.AddScoped<SequenceGrpcService>();
            services.AddScoped<NostroGrpcService>();
            services.AddScoped<IKoreGuidRegistryService, KoreGuidRegistryService>();
            services.AddHttpClient<IMinimalSamosSettlementClient, MinimalSamosSettlementClient>();
            services.AddScoped<RealTreasuryTransferService>();

            services.AddScoped<IKRPTCleanupService, KRPTCleanupService>();
            services.AddScoped<ISentinelOperatorPruneService, SentinelOperatorPruneService>();

            // ============================================================================
            // SETTLEMENT AUTHORITY SYSTEM - Version 77.7.7
            // Transforms KoreNet from payment participant to Settlement Authority
            // Implements deterministic settlement assertion, not cooperation
            // Scope: GLOBAL | ALL REGIONS | ALL BANKS | ALL ACTIVE LEDGERS
            // ============================================================================

            // Deterministic Posting Engine (DPE) - Module 1
            // Rule: ACK = settlement. No MT910/CAMT by SLA = breach.
            services.AddScoped<IDeterministicPostingEngineService, DeterministicPostingEngineService>();

            // Bank Ledger Exposure Mapper (BLEM) - Module 2
            // Infer trap states: suspense, AML, forensics, compliance, technical-received
            services.AddScoped<IBankLedgerExposureMapperService, BankLedgerExposureMapperService>();

            // Regulator Evidence Pack Generator (R-EPG) - Module 3
            // Auto-build PDF+JSON+ZIP packs for SARB/FSCA, ECB/BaFin, FCA, Federal Reserve
            services.AddScoped<IRegulatorEvidencePackGeneratorService, RegulatorEvidencePackGeneratorService>();

            // Sentinel Auto-Escalation v2 (LIVE-FIRE) - Module 4
            // 6-tier escalation system with auto-triggers and human gate requirements
            services.AddScoped<ISentinelAutoEscalationService, SentinelAutoEscalationService>();

            // Universal Settlement Assertion (USA) - Module 5
            // Generates settlement assertion certificates, withdrawal-ready confirmations
            services.AddScoped<IUniversalSettlementAssertionService, UniversalSettlementAssertionService>();

            // Force Release Notice Engine - Module 6
            // Auto-generate bank-specific notices for 13+ banks
            services.AddScoped<IForceReleaseNoticeEngineService, ForceReleaseNoticeEngineService>();

            // Regulator Auto-Submission Service - Module 7
            // Policy-driven auto-submission with 4 modes
            services.AddScoped<IRegulatorAutoSubmissionService, RegulatorAutoSubmissionService>();

            // Sentinel War-Room Dashboard Service - Module 8
            // Live war-room dashboard with comprehensive views and controls
            services.AddScoped<ISentinelWarRoomDashboardService, SentinelWarRoomDashboardService>();

            // Withdrawal Choreography Engine - Module 9
            // Plan + execute multi-bank withdrawals with multiple strategies
            services.AddScoped<IWithdrawalChoreographyEngineService, WithdrawalChoreographyEngineService>();

            return services;
        }
    }
}
