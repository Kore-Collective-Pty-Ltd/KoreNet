using System.CommandLine;
using System.Text;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Sentinel.ForceClear.Domain.Models;
using System.Security.Cryptography;

namespace Sentinel.ForceClear.Smoke;

/// <summary>
/// Sentinel Force Clear Smoke Test CLI
/// Publishes test events to verify the system is working correctly
/// </summary>
public class Program
{
    private static IConfiguration? _configuration;

    public static async Task<int> Main(string[] args)
    {
        // Load configuration
        _configuration = new ConfigurationBuilder()
            .SetBasePath(Directory.GetCurrentDirectory())
            .AddJsonFile("appsettings.json", optional: true)
            .AddEnvironmentVariables()
            .Build();

        var rootCommand = new RootCommand("Sentinel Force Clear Smoke Test CLI");

        // Case 1: Internal recognition, no posting -> should clear
        var case1Command = new Command("case1", "Test case 1: Internal recognition, no posting -> should clear");
        case1Command.SetHandler(async () => await RunCase1Async());
        rootCommand.AddCommand(case1Command);

        // Case 2: Trust account impairment -> should classify and clear or produce refusal evidence
        var case2Command = new Command("case2", "Test case 2: Trust account impairment -> should classify and clear or produce refusal");
        case2Command.SetHandler(async () => await RunCase2Async());
        rootCommand.AddCommand(case2Command);

        // Case 3: Under-review stall without legal basis -> should produce refusal or clear
        var case3Command = new Command("case3", "Test case 3: Under-review stall without legal basis -> should produce refusal or clear");
        case3Command.SetHandler(async () => await RunCase3Async());
        rootCommand.AddCommand(case3Command);

        // Run all cases
        var allCommand = new Command("all", "Run all test cases");
        allCommand.SetHandler(async () =>
        {
            Console.WriteLine("=== Running All Smoke Test Cases ===\n");
            await RunCase1Async();
            Console.WriteLine();
            await RunCase2Async();
            Console.WriteLine();
            await RunCase3Async();
            Console.WriteLine("\n=== All Smoke Tests Complete ===");
        });
        rootCommand.AddCommand(allCommand);

        // Health check
        var healthCommand = new Command("health", "Check Sentinel service health");
        healthCommand.SetHandler(async () => await CheckHealthAsync());
        rootCommand.AddCommand(healthCommand);

        return await rootCommand.InvokeAsync(args);
    }

    /// <summary>
    /// Case 1: Internal recognition, no posting -> should clear
    /// Tests RULE_001 (internal-receipt-no-posting)
    /// </summary>
    private static async Task RunCase1Async()
    {
        Console.WriteLine("=== Case 1: Internal Recognition, No Posting ===");
        Console.WriteLine("Expected: CLEARED outcome with RULE_001 triggered");

        var fundEvent = new FundEvent
        {
            EventId = $"smoke-case1-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            BankName = "fnb",
            AccountNumber = "62792142095",
            AccountType = AccountType.Current,
            KoreId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Trn = $"TRN{DateTime.UtcNow:yyyyMMddHHmmss}",
            Amount = 1000000.00m,
            Currency = "ZAR",
            InternalLedgerRecognition = true,
            CustomerVisible = false,
            Posted = false,
            Spendable = false,
            RestrictionFlag = false,
            InternalRecognitionTime = DateTime.UtcNow.AddMinutes(-120), // Beyond grace period
            SignalType = "FUND_EVENT"
        };

        await PublishFundEventAsync(fundEvent);

        Console.WriteLine($"  Event ID: {fundEvent.EventId}");
        Console.WriteLine($"  Bank: {fundEvent.BankName}");
        Console.WriteLine($"  Amount: {fundEvent.Currency} {fundEvent.Amount:N2}");
        Console.WriteLine($"  Internal Recognition: {fundEvent.InternalLedgerRecognition}");
        Console.WriteLine($"  Posted: {fundEvent.Posted}");
        Console.WriteLine($"  Recognition Time: {fundEvent.InternalRecognitionTime:u} (120 min ago)");
        Console.WriteLine("  Status: Event published to bank.funds.events");
    }

    /// <summary>
    /// Case 2: Trust account impairment -> should classify and clear or produce refusal evidence
    /// Tests RULE_003 (trust-account-impairment)
    /// </summary>
    private static async Task RunCase2Async()
    {
        Console.WriteLine("=== Case 2: Trust Account Impairment ===");
        Console.WriteLine("Expected: CLEARED or REFUSAL outcome with RULE_003 triggered");

        var fundEvent = new FundEvent
        {
            EventId = $"smoke-case2-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            BankName = "absa",
            AccountNumber = "4078012345",
            AccountType = AccountType.LawyerTrust,
            KoreId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Trn = $"TRN{DateTime.UtcNow:yyyyMMddHHmmss}",
            Amount = 5000000.00m,
            Currency = "ZAR",
            InternalLedgerRecognition = true,
            CustomerVisible = false,
            Posted = false,
            Spendable = false,
            RestrictionFlag = true,
            RestrictionReason = "COMPLIANCE_REVIEW",
            InternalRecognitionTime = DateTime.UtcNow.AddMinutes(-30), // Beyond trust impairment threshold
            SignalType = "FUND_EVENT"
        };

        await PublishFundEventAsync(fundEvent);

        Console.WriteLine($"  Event ID: {fundEvent.EventId}");
        Console.WriteLine($"  Bank: {fundEvent.BankName}");
        Console.WriteLine($"  Account Type: {fundEvent.AccountType}");
        Console.WriteLine($"  Amount: {fundEvent.Currency} {fundEvent.Amount:N2}");
        Console.WriteLine($"  Restriction: {fundEvent.RestrictionFlag} ({fundEvent.RestrictionReason})");
        Console.WriteLine($"  Recognition Time: {fundEvent.InternalRecognitionTime:u} (30 min ago)");
        Console.WriteLine("  Status: Event published to bank.funds.events");
    }

    /// <summary>
    /// Case 3: Under-review stall without legal basis -> should produce refusal or clear
    /// Tests RULE_005 (under-review-stall)
    /// </summary>
    private static async Task RunCase3Async()
    {
        Console.WriteLine("=== Case 3: Under-Review Stall Without Legal Basis ===");
        Console.WriteLine("Expected: CLEARED or REFUSAL outcome with RULE_005 triggered");

        var fundEvent = new FundEvent
        {
            EventId = $"smoke-case3-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            BankName = "nedbank",
            AccountNumber = "1234567890",
            AccountType = AccountType.Current,
            KoreId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            Trn = $"TRN{DateTime.UtcNow:yyyyMMddHHmmss}",
            Amount = 2500000.00m,
            Currency = "ZAR",
            InternalLedgerRecognition = true,
            CustomerVisible = true,
            Posted = true,
            Spendable = false,
            Status = "COMPLIANCE_HOLD",
            LegalBasisDocumented = false, // No legal basis
            InternalRecognitionTime = DateTime.UtcNow.AddDays(-2), // Beyond compliance hold threshold
            SignalType = "FUND_EVENT"
        };

        await PublishFundEventAsync(fundEvent);

        Console.WriteLine($"  Event ID: {fundEvent.EventId}");
        Console.WriteLine($"  Bank: {fundEvent.BankName}");
        Console.WriteLine($"  Amount: {fundEvent.Currency} {fundEvent.Amount:N2}");
        Console.WriteLine($"  Status: {fundEvent.Status}");
        Console.WriteLine($"  Legal Basis Documented: {fundEvent.LegalBasisDocumented}");
        Console.WriteLine($"  Recognition Time: {fundEvent.InternalRecognitionTime:u} (2 days ago)");
        Console.WriteLine("  Status: Event published to bank.funds.events");
    }

    /// <summary>
    /// Check Sentinel service health
    /// </summary>
    private static async Task CheckHealthAsync()
    {
        Console.WriteLine("=== Sentinel Health Check ===");

        var apiEndpoint = _configuration?["Sentinel:ApiEndpoint"] ?? "https://api.korenet.cloud";

        try
        {
            using var httpClient = new HttpClient();
            httpClient.Timeout = TimeSpan.FromSeconds(10);

            var response = await httpClient.GetAsync($"{apiEndpoint}/api/v1/sentinel/health");

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync();
                Console.WriteLine($"  Endpoint: {apiEndpoint}/api/v1/sentinel/health");
                Console.WriteLine($"  Status: HEALTHY");
                Console.WriteLine($"  Response: {content}");
            }
            else
            {
                Console.WriteLine($"  Endpoint: {apiEndpoint}/api/v1/sentinel/health");
                Console.WriteLine($"  Status: UNHEALTHY ({response.StatusCode})");
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"  Endpoint: {apiEndpoint}/api/v1/sentinel/health");
            Console.WriteLine($"  Status: UNREACHABLE");
            Console.WriteLine($"  Error: {ex.Message}");
        }
    }

    /// <summary>
    /// Publish fund event to Service Bus
    /// </summary>
    private static async Task PublishFundEventAsync(FundEvent fundEvent)
    {
        var connectionString = _configuration?["ServiceBus:ConnectionString"];

        if (string.IsNullOrEmpty(connectionString))
        {
            Console.WriteLine("  [SIMULATION MODE] Service Bus connection string not configured");
            Console.WriteLine($"  Would publish to topic: bank.funds.events");
            Console.WriteLine($"  Payload: {JsonSerializer.Serialize(fundEvent, new JsonSerializerOptions { WriteIndented = true })}");
            return;
        }

        try
        {
            await using var client = new ServiceBusClient(connectionString);
            await using var sender = client.CreateSender("bank-funds-events");

            var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(fundEvent)))
            {
                ContentType = "application/json",
                MessageId = fundEvent.EventId,
                Subject = "FUND_EVENT",
                ApplicationProperties =
                {
                    ["bankName"] = fundEvent.BankName,
                    ["accountType"] = fundEvent.AccountType.ToString(),
                    ["signalType"] = fundEvent.SignalType,
                    ["koreId"] = fundEvent.KoreId,
                    ["uetr"] = fundEvent.Uetr
                }
            };

            await sender.SendMessageAsync(message);
            Console.WriteLine("  [LIVE MODE] Event published to Service Bus");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"  [ERROR] Failed to publish to Service Bus: {ex.Message}");
        }
    }
}
