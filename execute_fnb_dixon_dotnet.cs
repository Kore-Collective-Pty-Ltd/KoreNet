using System;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using System.Text.Json;

class Program
{
    private static readonly HttpClient client = new HttpClient();
    private static readonly string jwtToken = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTc5MjYwOTAsImlhdCI6MTc1NzgzOTY5MCwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6ImtvcmV2YXVsdC53cml0ZSx0cmFuc2ZlcnMucmVhZCx0cmFuc2ZlcnMud3JpdGUscGRmLnZpZXcsa29yZXZhdWx0LnJlYWQsYmxvY2tjaGFpbjpwcm9kdWN0aW9uLHZhdWx0X2FkbWluOmFjY2VzcyIsInBlcm1pc3Npb25zIjoidmF1bHQ6Y3JlYXRlLHZhdWx0OnJlYWQsdmF1bHQ6dXBkYXRlLHZhdWx0OmRlbGV0ZSx0cmFuc2ZlcjpleGVjdXRlLHRyYW5zZmVyOnJlYWQsdHJhbnNmZXI6YXBwcm92ZSxibG9ja2NoYWluOmFjY2VzcyxibG9ja2NoYWluOm1haW5uZXQsYmxvY2tjaGFpbjpwcm9kdWN0aW9uLGFkbWluOmFjY2Vzcyx2YXVsdF9hZG1pbjphY2Nlc3MiLCJ2YXVsdF9hY2Nlc3MiOlsiKiJdLCJibG9ja2NoYWluX21vZGUiOiJQUk9EVUNUSU9OIiwiYnJpZGdlX2FjY2VzcyI6dHJ1ZSwid2lzZV9pbnRlZ3JhdGlvbiI6dHJ1ZSwiaHR0cDovL3NjaGVtYXMueG1sc29hcC5vcmcvd3MvMjAwNS8wNS9pZGVudGl0eS9jbGFpbXMvbmFtZSI6ImJyeWFuQGtvcmVuZXQuY2xvdWQiLCJodHRwOi8vc2NoZW1hcy54bWxzb2FwLm9yZy93cy8yMDA1LzA1L2lkZW50aXR5L2NsYWltcy9uYW1laWRlbnRpZmllciI6ImJyeWFuQGtvcmVuZXQuY2xvdWQifQ.c15G02l5_ZS5_hkeAjfc3gR-d80OlvQCd--m4btNI9g";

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
