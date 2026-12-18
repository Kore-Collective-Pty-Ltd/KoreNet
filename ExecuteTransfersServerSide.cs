// ============================================================================
// TRUTH-ADOPT (W5-TRUTH-CSHARP-B): this file is a standalone executor script —
// it has NO .csproj and is not compiled by any solution/project in the repo.
// It moves money (multi-billion transfers) with NO settlement-truth controls:
// no PaymentDedupe/idempotency, no require_live_posture, no evidence register,
// no internal-outcome decision.
//
// DO NOT EXECUTE. Any port into a real project MUST first wire
// Common.Fabric SettlementTruth guards (InMemoryDuplicateExecutionGuard +
// InMemorySettlementEvidenceRegister + InMemoryInternalOutcomeDecisionLedger)
// at the submission boundary and fail closed. RECOMMENDED ACTION: delete this
// file or port it into a governed project — see
// docs/omega-master-directive/fleet/W5-TRUTH-CSHARP-B.md.
// ============================================================================

using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using Common.Fabric;

namespace KoreNet.ServerSideExecution
{
    class Program
    {
        static async Task Main(string[] args)
        {
            Console.WriteLine("================================================================================");
            Console.WriteLine("MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS");
            Console.WriteLine("4 x 1.7 Trillion EUR Payments - Server-Side Execution");
            Console.WriteLine("================================================================================\n");

            var configuration = new ConfigurationBuilder()
                .SetBasePath(AppContext.BaseDirectory)
                .AddJsonFile("appsettings.json", optional: false)
                .AddJsonFile("appsettings.Production.json", optional: true)
                .AddEnvironmentVariables()
                .Build();

            var services = new ServiceCollection();
            
            services.AddLogging(builder =>
            {
                builder.AddConsole();
                builder.SetMinimumLevel(LogLevel.Information);
            });

            services.AddSingleton<IConfiguration>(configuration);

            services.AddCommonFabric(configuration);

            services.AddScoped<ITransferHandler, TransferHandler>();
            
            var serviceProvider = services.BuildServiceProvider();
            var logger = serviceProvider.GetRequiredService<ILogger<Program>>();
            var transferHandler = serviceProvider.GetRequiredService<ITransferHandler>();

            const string MAHKOTA_VAULT_ID = "MAHKOTA-VAULT-20251018225553";
            const string INVESTEC_NOSTRO = "INVESTEC-NOSTRO-MARJORIE-20B";
            const decimal TRANSFER_AMOUNT = 1700000000000m; // 1.7 Trillion EUR
            const string CURRENCY = "EUR";

            var ubsBeneficiary = new
            {
                Name = "Oracle Masterclass",
                Account = "dbe20edc8712ac3e471446db",
                Iban = "CH93 0076 2011 6238 5295 7",
                SwiftBic = "UBSWCHZH80A",
                BankName = "UBS Switzerland",
                Address = "Europaallee 23, 8004 Zurich, Switzerland"
            };

            var requiredSigners = new[] { "General Benjii", "BW Maiden", "settlement.executor@korenet.vip" };

            var results = new List<object>();

            for (int i = 1; i <= 4; i++)
            {
                Console.WriteLine($"\n{'=',-80}");
                Console.WriteLine($"🚀 EXECUTING PAYMENT {i}/4");
                Console.WriteLine($"{'=',-80}");

                var koreId = $"KORE-S2S-{DateTime.UtcNow:yyyyMMddHHmmssfff}-{i}";
                var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmss}-{i:D4}";

                var request = new S2SIbanTransferRequest
                {
                    KoreId = koreId,
                    Uetr = uetr,
                    Amount = TRANSFER_AMOUNT,
                    Currency = CURRENCY,
                    OriginatorName = "Mahkota Ledger Sovereign Perpetual Vault",
                    OriginatorAccount = INVESTEC_NOSTRO,
                    BeneficiaryName = ubsBeneficiary.Name,
                    BeneficiaryAccount = ubsBeneficiary.Account,
                    BeneficiaryIban = ubsBeneficiary.Iban,
                    BeneficiarySwiftBic = ubsBeneficiary.SwiftBic,
                    BeneficiaryAddress = ubsBeneficiary.Address,
                    Reference = $"S2S IBAN Transfer {i}/4 - Mahkota to UBS Switzerland - {koreId}",
                    Priority = "COMPLIANCE",
                    RequireAmlCheck = true,
                    RequireSanctionsScreening = true,
                    UseEscrow = false,
                    FlashSettlement = true,
                    Signers = requiredSigners
                };

                logger.LogInformation($"   UETR: {uetr}");
                logger.LogInformation($"   KoreID: {koreId}");
                logger.LogInformation($"   Amount: EUR {TRANSFER_AMOUNT:N0}");
                logger.LogInformation($"   Beneficiary: {ubsBeneficiary.Name}");
                logger.LogInformation($"   IBAN: {ubsBeneficiary.Iban}");

                try
                {
                    var result = await transferHandler.ProcessIbanTransferAsync(request);

                    if (result.Success)
                    {
                        logger.LogInformation($"✅ PAYMENT {i} SUCCESS");
                        logger.LogInformation($"   TRN: {result.Trn}");
                        logger.LogInformation($"   Status: {result.Status}");
                        logger.LogInformation($"   Settlement Status: {result.SettlementStatus}");
                        logger.LogInformation($"   MT103 Reference: {result.Mt103Reference}");

                        results.Add(new
                        {
                            PaymentNumber = i,
                            Status = "SUCCESS",
                            Uetr = uetr,
                            KoreId = koreId,
                            Trn = result.Trn,
                            Response = result
                        });
                    }
                    else
                    {
                        logger.LogError($"❌ PAYMENT {i} FAILED");
                        logger.LogError($"   Error: {result.ErrorMessage}");

                        results.Add(new
                        {
                            PaymentNumber = i,
                            Status = "FAILED",
                            Error = result.ErrorMessage
                        });
                    }
                }
                catch (Exception ex)
                {
                    logger.LogError($"❌ PAYMENT {i} EXCEPTION: {ex.Message}");
                    logger.LogError($"   Stack Trace: {ex.StackTrace}");

                    results.Add(new
                    {
                        PaymentNumber = i,
                        Status = "EXCEPTION",
                        Error = ex.Message
                    });
                }

                if (i < 4)
                {
                    // PRODUCTION: Real transfer operation via service
                }
            }

            Console.WriteLine($"\n{'=',-80}");
            Console.WriteLine("EXECUTION SUMMARY");
            Console.WriteLine($"{'=',-80}");

            var successful = results.FindAll(r => ((dynamic)r).Status == "SUCCESS").Count;
            var failed = results.Count - successful;

            logger.LogInformation($"✅ Successful: {successful}/4");
            logger.LogInformation($"❌ Failed: {failed}/4");

            Console.WriteLine("\n✅ Server-side execution completed");
        }
    }
}
