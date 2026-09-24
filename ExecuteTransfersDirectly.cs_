using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using System.Collections.Generic;

namespace KoreNet.DirectTransfer
{
    class Program
    {
        static async Task Main(string[] args)
        {
            Console.WriteLine("================================================================================");
            Console.WriteLine("MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS");
            Console.WriteLine("4 x 1.7 Trillion EUR Payments - DIRECT SERVER-SIDE EXECUTION");
            Console.WriteLine("================================================================================");
            
            var transfers = new[]
            {
                new TransferRequest
                {
                    KoreId = "KORE-TXN-MAHKOTA-UBS-001",
                    Uetr = "a1b2c3d4-e5f6-4789-a012-345678901234",
                    Amount = 1700000000000,
                    Currency = "EUR",
                    OriginatorName = "Mahkota Ledger Sovereign Perpetual Vault",
                    OriginatorAccount = "INVESTEC-NOSTRO-MARJORIE-20B",
                    BeneficiaryName = "Oracle Masterclass",
                    BeneficiaryAccount = "dbe20edc8712ac3e471446db",
                    BeneficiaryIban = "CH93 0076 2011 6238 5295 7",
                    BeneficiarySwiftBic = "UBSWCHZH80A",
                    BeneficiaryAddress = "Europaallee 23, 8004 Zurich, Switzerland",
                    Reference = "S2S IBAN Transfer 1/4 - Mahkota to UBS Switzerland",
                    Priority = "COMPLIANCE",
                    RequireAmlCheck = true,
                    RequireSanctionsScreening = true,
                    UseEscrow = false,
                    FlashSettlement = true,
                    Signers = new[] { "General Benjii", "BW Maiden", "settlement.executor@korenet.vip" },
                    AutoApproval = true
                },
                new TransferRequest
                {
                    KoreId = "KORE-TXN-MAHKOTA-UBS-002",
                    Uetr = "b2c3d4e5-f6a7-4890-b123-456789012345",
                    Amount = 1700000000000,
                    Currency = "EUR",
                    OriginatorName = "Mahkota Ledger Sovereign Perpetual Vault",
                    OriginatorAccount = "INVESTEC-NOSTRO-MARJORIE-20B",
                    BeneficiaryName = "Oracle Masterclass",
                    BeneficiaryAccount = "dbe20edc8712ac3e471446db",
                    BeneficiaryIban = "CH93 0076 2011 6238 5295 7",
                    BeneficiarySwiftBic = "UBSWCHZH80A",
                    BeneficiaryAddress = "Europaallee 23, 8004 Zurich, Switzerland",
                    Reference = "S2S IBAN Transfer 2/4 - Mahkota to UBS Switzerland",
                    Priority = "COMPLIANCE",
                    RequireAmlCheck = true,
                    RequireSanctionsScreening = true,
                    UseEscrow = false,
                    FlashSettlement = true,
                    Signers = new[] { "General Benjii", "BW Maiden", "settlement.executor@korenet.vip" },
                    AutoApproval = true
                },
                new TransferRequest
                {
                    KoreId = "KORE-TXN-MAHKOTA-UBS-003",
                    Uetr = "c3d4e5f6-a7b8-4901-c234-567890123456",
                    Amount = 1700000000000,
                    Currency = "EUR",
                    OriginatorName = "Mahkota Ledger Sovereign Perpetual Vault",
                    OriginatorAccount = "INVESTEC-NOSTRO-MARJORIE-20B",
                    BeneficiaryName = "Oracle Masterclass",
                    BeneficiaryAccount = "dbe20edc8712ac3e471446db",
                    BeneficiaryIban = "CH93 0076 2011 6238 5295 7",
                    BeneficiarySwiftBic = "UBSWCHZH80A",
                    BeneficiaryAddress = "Europaallee 23, 8004 Zurich, Switzerland",
                    Reference = "S2S IBAN Transfer 3/4 - Mahkota to UBS Switzerland",
                    Priority = "COMPLIANCE",
                    RequireAmlCheck = true,
                    RequireSanctionsScreening = true,
                    UseEscrow = false,
                    FlashSettlement = true,
                    Signers = new[] { "General Benjii", "BW Maiden", "settlement.executor@korenet.vip" },
                    AutoApproval = true
                },
                new TransferRequest
                {
                    KoreId = "KORE-TXN-MAHKOTA-UBS-004",
                    Uetr = "d4e5f6a7-b8c9-4012-d345-678901234567",
                    Amount = 1700000000000,
                    Currency = "EUR",
                    OriginatorName = "Mahkota Ledger Sovereign Perpetual Vault",
                    OriginatorAccount = "INVESTEC-NOSTRO-MARJORIE-20B",
                    BeneficiaryName = "Oracle Masterclass",
                    BeneficiaryAccount = "dbe20edc8712ac3e471446db",
                    BeneficiaryIban = "CH93 0076 2011 6238 5295 7",
                    BeneficiarySwiftBic = "UBSWCHZH80A",
                    BeneficiaryAddress = "Europaallee 23, 8004 Zurich, Switzerland",
                    Reference = "S2S IBAN Transfer 4/4 - Mahkota to UBS Switzerland",
                    Priority = "COMPLIANCE",
                    RequireAmlCheck = true,
                    RequireSanctionsScreening = true,
                    UseEscrow = false,
                    FlashSettlement = true,
                    Signers = new[] { "General Benjii", "BW Maiden", "settlement.executor@korenet.vip" },
                    AutoApproval = true
                }
            };
            
            var client = new HttpClient();
            var apiUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud";
            client.BaseAddress = new Uri(apiUrl);
            // PRODUCTION: Use proper Bearer token authentication instead of bypass headers
            var authToken = Environment.GetEnvironmentVariable("KORENET_PROD_TOKEN");
            if (string.IsNullOrEmpty(authToken))
            {
                Console.WriteLine("ERROR: KORENET_PROD_TOKEN environment variable is required for production transfers");
                return;
            }
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {authToken}");
            client.DefaultRequestHeaders.Add("X-KoreNet-Client", "direct-transfer/v1.0");
            
            var tasks = new List<Task<(int paymentNum, bool success, string response)>>();
            
            for (int i = 0; i < transfers.Length; i++)
            {
                int paymentNum = i + 1;
                var transfer = transfers[i];
                tasks.Add(ExecuteTransferAsync(client, paymentNum, transfer));
            }
            
            var results = await Task.WhenAll(tasks);
            
            Console.WriteLine("\n================================================================================");
            Console.WriteLine("PARALLEL EXECUTION SUMMARY");
            Console.WriteLine("================================================================================");
            
            int successful = 0;
            int failed = 0;
            
            foreach (var (paymentNum, success, response) in results)
            {
                if (success)
                {
                    successful++;
                    Console.WriteLine($"✅ Payment {paymentNum}: SUCCESS");
                    Console.WriteLine($"   Response: {response.Substring(0, Math.Min(200, response.Length))}");
                }
                else
                {
                    failed++;
                    Console.WriteLine($"❌ Payment {paymentNum}: FAILED");
                    Console.WriteLine($"   Error: {response.Substring(0, Math.Min(200, response.Length))}");
                }
            }
            
            Console.WriteLine($"\n✅ Successful: {successful}/4");
            Console.WriteLine($"❌ Failed: {failed}/4");
        }
        
        static async Task<(int paymentNum, bool success, string response)> ExecuteTransferAsync(
            HttpClient client, int paymentNum, TransferRequest transfer)
        {
            try
            {
                Console.WriteLine($"\n🚀 Payment {paymentNum}: Starting");
                Console.WriteLine($"   UETR: {transfer.Uetr}");
                Console.WriteLine($"   KoreID: {transfer.KoreId}");
                Console.WriteLine($"   Amount: {transfer.Currency} {transfer.Amount:N0}");
                
                var json = JsonSerializer.Serialize(transfer, new JsonSerializerOptions 
                { 
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase 
                });
                var content = new StringContent(json, Encoding.UTF8, "application/json");
                
                var response = await client.PostAsync("/api/transfer/execute", content);
                var responseBody = await response.Content.ReadAsStringAsync();
                
                if (response.IsSuccessStatusCode)
                {
                    return (paymentNum, true, responseBody);
                }
                else
                {
                    return (paymentNum, false, $"Status {response.StatusCode}: {responseBody}");
                }
            }
            catch (Exception ex)
            {
                return (paymentNum, false, $"Exception: {ex.Message}");
            }
        }
    }
    
    class TransferRequest
    {
        public string KoreId { get; set; }
        public string Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string OriginatorName { get; set; }
        public string OriginatorAccount { get; set; }
        public string BeneficiaryName { get; set; }
        public string BeneficiaryAccount { get; set; }
        public string BeneficiaryIban { get; set; }
        public string BeneficiarySwiftBic { get; set; }
        public string BeneficiaryAddress { get; set; }
        public string Reference { get; set; }
        public string Priority { get; set; }
        public bool RequireAmlCheck { get; set; }
        public bool RequireSanctionsScreening { get; set; }
        public bool UseEscrow { get; set; }
        public bool FlashSettlement { get; set; }
        public string[] Signers { get; set; }
        public bool AutoApproval { get; set; }
    }
}
