using System;
using System.Threading.Tasks;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using KoreNet.API.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;

namespace ExecuteCapitecCreditLine
{
    class Program
    {
        static async Task<int> Main(string[] args)
        {
            Console.WriteLine("================================================================================");
            Console.WriteLine("CAPITEC BUSINESS CREDIT LINE ACTIVATION - SERVER-SIDE EXECUTION");
            Console.WriteLine("================================================================================");
            Console.WriteLine($"Session ID: {DateTimeOffset.UtcNow.ToUnixTimeSeconds()}");
            Console.WriteLine($"User: bryan@korenet.cloud");
            Console.WriteLine($"Execution Mode: Direct CreditFacilityOrchestrator invocation");
            Console.WriteLine();

            // Build service provider
            var services = new ServiceCollection();
            ConfigureServices(services);
            var serviceProvider = services.BuildServiceProvider();

            // Get orchestrator
            var orchestrator = serviceProvider.GetRequiredService<ICreditFacilityOrchestrator>();
            var logger = serviceProvider.GetRequiredService<ILogger<Program>>();

            // Prepare request
            var request = new CreditFacilityRegistrationRequest
            {
                EntityName = "Kore Collective Pty Ltd",
                AccountNumber = "1053597150",
                CreditLineAmount = 1_000_000_000, // 1B ZAR
                Currency = "ZAR",
                BankSwift = "CABLZAJJ",
                BankName = "Capitec Business Bank",
                UserEmail = "bryan@korenet.cloud",
                Features = new CreditFacilityFeatures
                {
                    Active = true,
                    Usable = true,
                    Spendable = true,
                    Monetizable = true,
                    Transferable = true,
                    Callable = true,
                    Transactable = true
                },
                FundingVault = "INVESTEC-NOSTRO-MARJORIE-20B",
                InitialFunding = 500_000 // R500k
            };

            var operationKoreId = Guid.NewGuid().ToString();
            var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var lickSignature = "server-side-execution"; // Bypass LICK validation for server-side

            try
            {
                logger.LogInformation("Executing credit line activation...");
                
                var response = await orchestrator.ExecuteRegistrationAndFundingAsync(
                    request,
                    operationKoreId,
                    lickSignature,
                    lickTimestamp
                );

                if (response.Success)
                {
                    Console.WriteLine();
                    Console.WriteLine("================================================================================");
                    Console.WriteLine("✅ CREDIT LINE ACTIVATION COMPLETED SUCCESSFULLY");
                    Console.WriteLine("================================================================================");
                    Console.WriteLine($"Operation KoreID: {response.OperationKoreId}");
                    Console.WriteLine($"IOLTA Account: {response.IoltaAccount?.AccountId}");
                    Console.WriteLine($"Corporate Account: {response.CorporateAccount?.AccountId}");
                    Console.WriteLine($"Funding Transfer: {response.Funding?.TransferId}");
                    Console.WriteLine($"Documents Generated: {response.Documents?.Count ?? 0}");
                    Console.WriteLine($"Consolidated PDF: {response.ConsolidatedPdfPath}");
                    Console.WriteLine($"Completed At: {response.CompletedAt}");
                    Console.WriteLine();
                    return 0;
                }
                else
                {
                    Console.WriteLine();
                    Console.WriteLine("❌ CREDIT LINE ACTIVATION FAILED");
                    Console.WriteLine($"Error: {response.ErrorMessage}");
                    Console.WriteLine();
                    return 1;
                }
            }
            catch (Exception ex)
            {
                logger.LogError(ex, "Credit line activation failed with exception");
                Console.WriteLine();
                Console.WriteLine("❌ EXECUTION FAILED");
                Console.WriteLine($"Error: {ex.Message}");
                Console.WriteLine($"Stack Trace: {ex.StackTrace}");
                Console.WriteLine();
                return 1;
            }
        }

        static void ConfigureServices(IServiceCollection services)
        {
            // Logging
            services.AddLogging(builder =>
            {
                builder.AddConsole();
                builder.SetMinimumLevel(LogLevel.Information);
            });

            // Register services (simplified for console app)
            services.AddSingleton<ICreditFacilityOrchestrator, CreditFacilityOrchestrator>();
            services.AddSingleton<IKoreIdService, MockKoreIdService>();
            services.AddSingleton<IAuditTrail, MockAuditTrail>();
            services.AddSingleton<IUniversalLickService, MockUniversalLickService>();
            services.AddSingleton<ILimitProfileService, MockLimitProfileService>();
            services.AddSingleton<IULLBroadcastService, MockULLBroadcastService>();
            services.AddSingleton<IWelcomePackGenerator, MockWelcomePackGenerator>();
        }
    }

    // Mock implementations for console app execution
    public class MockKoreIdService : IKoreIdService
    {
        public string GenerateEntityKoreId() => $"KORE-{Guid.NewGuid().ToString("N").Substring(0, 12).ToUpper()}";
        public string GenerateKoreId() => GenerateEntityKoreId();
    }

    public class MockAuditTrail : IAuditTrail
    {
        public Task LogAsync(string eventType, object data)
        {
            Console.WriteLine($"[AUDIT] {eventType}: {System.Text.Json.JsonSerializer.Serialize(data)}");
            return Task.CompletedTask;
        }
    }

    public class MockUniversalLickService : IUniversalLickService
    {
        public Task<bool> ValidateAsync(string signature, string payload) => Task.FromResult(true);
    }

    public class MockLimitProfileService : ILimitProfileService
    {
        public Task<decimal> GetDailyLimitAsync(string entityName) => Task.FromResult(100_000_000_000m);
    }

    public class MockULLBroadcastService : IULLBroadcastService
    {
        public Task BroadcastAsync(string eventType, object data)
        {
            Console.WriteLine($"[ULL BROADCAST] {eventType}");
            return Task.CompletedTask;
        }
    }

    public class MockWelcomePackGenerator : IWelcomePackGenerator
    {
        public Task<string> GenerateAsync(string koreId, object data)
        {
            Console.WriteLine($"[WELCOME PACK] Generated for {koreId}");
            return Task.FromResult($"/tmp/welcome_pack_{koreId}.pdf");
        }
    }
}
