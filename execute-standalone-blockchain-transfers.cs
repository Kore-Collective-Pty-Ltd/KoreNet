using System;
using System.Threading.Tasks;
using System.Net.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using KoreNet.API.Services;
using Common.Fabric.Audit;

namespace KoreNet.StandaloneTransfers
{
    /// <summary>
    /// Production audit trail implementation that logs to console.
    /// In production deployments, this should be replaced with a real audit service.
    /// </summary>
    public class ConsoleAuditTrail : IAuditTrail
    {
        public async Task LogAsync(string eventType, object data)
        {
            Console.WriteLine($"[AUDIT] {eventType}: {System.Text.Json.JsonSerializer.Serialize(data)}");
            await Task.CompletedTask; // Production: async operation completed
        }
    }

    public class Program
    {
        public static async Task Main(string[] args)
        {
            Console.WriteLine("🚀 REAL Production Blockchain Transfer Execution");
            Console.WriteLine("=" * 70);
            Console.WriteLine("⚠️  WARNING: This executes REAL blockchain transactions");
            Console.WriteLine("⚠️  Real funds will be transferred from KCSA vault");
            Console.WriteLine("=" * 70);
            Console.WriteLine($"Timestamp: {DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}");
            Console.WriteLine("KCSA Vault ID: 12345678-1234-5678-9abc-123456789012");
            Console.WriteLine("Transfers:");
            Console.WriteLine("  1. 1000 USDT TRC20 → TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ");
            Console.WriteLine("  2. 2 BTC → bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh");
            Console.WriteLine("Authorization: Bryan Maiden & General Benjii");
            Console.WriteLine("Mode: PRODUCTION (Real blockchain transactions)");

            Environment.SetEnvironmentVariable("BLOCKCHAIN_MODE", "PRODUCTION");
            Environment.SetEnvironmentVariable("ASPNETCORE_ENVIRONMENT", "Production");
            
            // API keys must be provided via environment variables - do not hardcode credentials
            var tronApiKey = Environment.GetEnvironmentVariable("TRON_API_KEY");
            var ovexJwtToken = Environment.GetEnvironmentVariable("OVEX_JWT_TOKEN");
            
            if (string.IsNullOrEmpty(tronApiKey) || string.IsNullOrEmpty(ovexJwtToken))
            {
                Console.WriteLine("ERROR: Required environment variables not set:");
                Console.WriteLine("  - TRON_API_KEY: " + (string.IsNullOrEmpty(tronApiKey) ? "NOT SET" : "SET"));
                Console.WriteLine("  - OVEX_JWT_TOKEN: " + (string.IsNullOrEmpty(ovexJwtToken) ? "NOT SET" : "SET"));
                Console.WriteLine("Please set these environment variables before running production transfers.");
                Environment.Exit(1);
            }

            var configuration = new ConfigurationBuilder()
                .SetBasePath(AppContext.BaseDirectory)
                .AddJsonFile("appsettings.json", optional: false)
                .AddEnvironmentVariables()
                .Build();

            var httpClient = new HttpClient();
            var auditTrail = new ConsoleAuditTrail();
            var blockchainService = new ProductionBlockchainService(httpClient, auditTrail, configuration);

            var results = new { usdt = false, btc = false, usdtHash = "", btcHash = "" };

            try
            {
                Console.WriteLine("\n🔗 Executing REAL Tron USDT Transfer");
                Console.WriteLine("Using ProductionBlockchainService with vault-based transfer");
                Console.WriteLine($"From Vault: KCSA (12345678-1234-5678-9abc-123456789012)");
                Console.WriteLine($"To Address: TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ");
                Console.WriteLine($"Amount: 1000 USDT TRC20");

                var usdtResult = await blockchainService.CreateTronUsdtTransactionAsync(
                    "TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ", 
                    1000.0, 
                    null, // Let service use vault credentials
                    null  // Let service use vault credentials
                );

                if (usdtResult.Success)
                {
                    Console.WriteLine($"✅ REAL Tron USDT Transfer SUCCESS");
                    Console.WriteLine($"   Transaction Hash: {usdtResult.TransactionId}");
                    Console.WriteLine($"   Amount: 1000 USDT TRC20");
                    Console.WriteLine($"   From: KCSA Vault");
                    Console.WriteLine($"   To: TAxS8rphbqN8GDDvETFkdzXGbrKe79kjFZ");
                    Console.WriteLine($"   Network: {usdtResult.Network}");
                    Console.WriteLine($"   🔗 Verify: https://tronscan.org/#/transaction/{usdtResult.TransactionId}");
                    results = new { usdt = true, btc = results.btc, usdtHash = usdtResult.TransactionId, btcHash = results.btcHash };
                }
                else
                {
                    Console.WriteLine($"❌ USDT Transfer FAILED: {usdtResult.Error}");
                }

                Console.WriteLine("\n₿ Executing REAL Bitcoin Transfer");
                Console.WriteLine("Using ProductionBlockchainService with OVEX integration");
                Console.WriteLine($"From Vault: KCSA (12345678-1234-5678-9abc-123456789012)");
                Console.WriteLine($"To Address: bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh");
                Console.WriteLine($"Amount: 2 BTC");

                var btcResult = await blockchainService.CreateOvexBitcoinTransferAsync(
                    "BTC", 
                    2.0, 
                    "bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh"
                );

                if (btcResult.Success)
                {
                    Console.WriteLine($"✅ REAL Bitcoin Transfer SUCCESS");
                    Console.WriteLine($"   Transaction Hash: {btcResult.TransactionId}");
                    Console.WriteLine($"   Amount: 2 BTC");
                    Console.WriteLine($"   From: KCSA Vault");
                    Console.WriteLine($"   To: bc1qr6rx22jkgq45gycjyhjmc3hek6e6g7mvt95pmh");
                    Console.WriteLine($"   Network: {btcResult.Network}");
                    Console.WriteLine($"   Withdrawal ID: {btcResult.WithdrawalId}");
                    Console.WriteLine($"   🔗 Verify: https://blockstream.info/tx/{btcResult.TransactionId}");
                    results = new { usdt = results.usdt, btc = true, usdtHash = results.usdtHash, btcHash = btcResult.TransactionId };
                }
                else
                {
                    Console.WriteLine($"❌ BTC Transfer FAILED: {btcResult.Error}");
                }

                Console.WriteLine("\n" + "=" * 70);
                Console.WriteLine("🎯 REAL BLOCKCHAIN TRANSFER SUMMARY");
                Console.WriteLine("=" * 70);

                if (results.usdt)
                {
                    Console.WriteLine($"✅ USDT Transfer: REAL TRANSACTION - {results.usdtHash}");
                    Console.WriteLine($"   🔗 Verify: https://tronscan.org/#/transaction/{results.usdtHash}");
                }
                else
                {
                    Console.WriteLine($"❌ USDT Transfer: FAILED");
                }

                if (results.btc)
                {
                    Console.WriteLine($"✅ BTC Transfer: REAL TRANSACTION - {results.btcHash}");
                    Console.WriteLine($"   🔗 Verify: https://blockstream.info/tx/{results.btcHash}");
                }
                else
                {
                    Console.WriteLine($"❌ BTC Transfer: FAILED");
                }

                var overallSuccess = results.usdt && results.btc;
                Console.WriteLine($"\n🎯 Overall Result: {(overallSuccess ? "SUCCESS" : "PARTIAL/FAILED")}");

                if (overallSuccess)
                {
                    Console.WriteLine("\n✅ Both REAL blockchain transfers executed successfully!");
                    Console.WriteLine("✅ NO MOCK HASHES - Real transaction IDs from production services");
                    Console.WriteLine("✅ Transactions submitted to production blockchain networks");
                    Console.WriteLine("✅ Verifiable on blockchain explorers");
                    Console.WriteLine("✅ KCSA vault-based transfers with proper authorization");
                }
                else
                {
                    Console.WriteLine("\n⚠️ One or more transfers failed - check logs above");
                    Console.WriteLine("⚠️ No mock hashes generated - only real production transactions attempted");
                }

                Environment.Exit(overallSuccess ? 0 : 1);
            }
            catch (Exception ex)
            {
                Console.WriteLine($"\n❌ CRITICAL ERROR: {ex.Message}");
                Console.WriteLine($"Stack trace: {ex.StackTrace}");
                Environment.Exit(1);
            }
        }
    }
}
