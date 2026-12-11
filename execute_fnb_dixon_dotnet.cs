using System;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using System.Text.Json;

class Program
{
    private static readonly HttpClient client = new HttpClient();
    private static readonly string jwtToken = Environment.GetEnvironmentVariable("KORENET_JWT_TOKEN")
        ?? throw new InvalidOperationException("KORENET_JWT_TOKEN env var is required (W26 — no hardcoded token)");

    static async Task Main(string[] args)
    {
        Console.WriteLine("🚀 FNB DIXON TRANSFER EXECUTION - DOTNET VERSION");
        Console.WriteLine("================================================================================");
        
        client.DefaultRequestHeaders.Add("Authorization", $"Bearer {jwtToken}");
        client.DefaultRequestHeaders.Add("Content-Type", "application/json");
        
        var transferPayload = new
        {
            requestId = $"FNB-DIXON-20B-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}",
            totalAmount = 20000000000.0,
            currency = "ZAR",
            priority = "URGENT",
            settlementMode = "T+0",
            originCountry = "ZA",
            initiatorKoreId = "bryan-maiden",
            forceCredit = true,
            nudgeAccount = true,
            beneficiaryDetails = new
            {
                name = "Dixon Attorneys",
                account = "6304 2640 359",
                bank = "First National Bank – Hatfield",
                swift = "FIRNZAJJ",
                branchCode = "250 655",
                country = "ZA"
            },
            complianceChecks = new[] { "SARB_COMPLIANCE", "FIC_VERIFICATION", "AML_SCREENING", "SANCTIONS_CHECK" },
            approvedExecution = true,
            signers = new[] { "General Benjii", "BW Maiden", "settlement.executor@korenet.vip" },
            reference = "KORENET T+0 FORCE CREDIT - Dixon Attorneys - BLC-001"
        };

        try
        {
            Console.WriteLine("💰 Executing FNB Dixon Force Credit Transfer...");
            
            var json = JsonSerializer.Serialize(transferPayload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");
            
            // PRODUCTION: Use production API endpoint
            var apiBaseUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud";
            var response = await client.PostAsync($"{apiBaseUrl}/api/v1/forced-credit/apply-all", content);
            
            Console.WriteLine($"Response Status: {response.StatusCode}");
            var responseContent = await response.Content.ReadAsStringAsync();
            Console.WriteLine($"Response Content: {responseContent}");
            
            if (response.IsSuccessStatusCode)
            {
                Console.WriteLine("✅ FNB Dixon transfer executed successfully!");
            }
            else
            {
                Console.WriteLine($"❌ Transfer failed with status: {response.StatusCode}");
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"❌ Exception occurred: {ex.Message}");
        }
        
        Console.WriteLine("================================================================================");
    }
}
