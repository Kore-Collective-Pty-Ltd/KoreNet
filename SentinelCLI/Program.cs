using System;
using System.CommandLine;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using System.Security.Cryptography;

namespace SentinelCLI
{
    class Program
    {
        private static readonly HttpClient httpClient = new HttpClient();
        
        static async Task<int> Main(string[] args)
        {
            var rootCommand = new RootCommand("Sentinel CLI - KoreNet Monitoring and Operations Tool");

            // Status command
            var statusCommand = new Command("status", "Check Sentinel system status");
            statusCommand.SetHandler(async () => await GetStatusAsync());
            rootCommand.AddCommand(statusCommand);

            // Trigger command
            var triggerCommand = new Command("trigger", "Raise a KRPT trigger");
            var payloadOption = new Option<string>("--payload", "JSON payload for the trigger") { IsRequired = true };
            var urlOption = new Option<string>("--url", "Sentinel operations URL") { IsRequired = false };
            var tokenOption = new Option<string>("--token", "Authentication token") { IsRequired = false };
            
            triggerCommand.AddOption(payloadOption);
            triggerCommand.AddOption(urlOption);
            triggerCommand.AddOption(tokenOption);
            triggerCommand.SetHandler(async (payload, url, token) => 
                await RaiseTriggerAsync(payload, url, token), payloadOption, urlOption, tokenOption);
            rootCommand.AddCommand(triggerCommand);

            // Monitor command
            var monitorCommand = new Command("monitor", "Monitor active triggers");
            monitorCommand.SetHandler(async () => await MonitorTriggersAsync());
            rootCommand.AddCommand(monitorCommand);

            // Generate signature command
            var signCommand = new Command("sign", "Generate LICK signature for payload");
            var signPayloadOption = new Option<string>("--payload", "Payload to sign") { IsRequired = true };
            var keyOption = new Option<string>("--key", "Signing key") { IsRequired = true };
            var signerOption = new Option<string>("--signer", "Signer name (BWM or BENJII)") { IsRequired = true };
            
            signCommand.AddOption(signPayloadOption);
            signCommand.AddOption(keyOption);
            signCommand.AddOption(signerOption);
            signCommand.SetHandler((payload, key, signer) => 
                GenerateSignature(payload, key, signer), signPayloadOption, keyOption, signerOption);
            rootCommand.AddCommand(signCommand);

            return await rootCommand.InvokeAsync(args);
        }

        private static async Task GetStatusAsync()
        {
            Console.WriteLine("🔍 Checking Sentinel System Status...");
            
            var endpoints = new[]
            {
                "https://api.korenet.cloud/health",
                "https://sentinel.korenet.cloud/health",
                "https://koretunnel.korenet.cloud/health"
            };

            foreach (var endpoint in endpoints)
            {
                try
                {
                    var response = await httpClient.GetAsync(endpoint);
                    var content = await response.Content.ReadAsStringAsync();
                    
                    Console.WriteLine($"✅ {endpoint}: {response.StatusCode}");
                    if (response.IsSuccessStatusCode && !string.IsNullOrEmpty(content))
                    {
                        Console.WriteLine($"   Response: {content}");
                    }
                }
                catch (Exception ex)
                {
                    Console.WriteLine($"❌ {endpoint}: {ex.Message}");
                }
            }
        }

        private static async Task RaiseTriggerAsync(string payload, string? url, string? token)
        {
            Console.WriteLine("🚀 Raising KRPT Trigger...");
            
            var opsUrl = url ?? Environment.GetEnvironmentVariable("SENTINEL_OPS_URL") ?? "https://api.korenet.cloud";
            var authToken = token ?? Environment.GetEnvironmentVariable("SENTINEL_TOKEN");
            
            if (string.IsNullOrEmpty(authToken))
            {
                Console.WriteLine("❌ Authentication token required. Set SENTINEL_TOKEN environment variable or use --token option.");
                return;
            }

            try
            {
                var payloadObj = JsonSerializer.Deserialize<object>(payload);
                
                // Generate LICK signatures
                var keyBwm = Environment.GetEnvironmentVariable("LICK_KEY_BWM") ?? "default-bwm-key";
                var keyBenjii = Environment.GetEnvironmentVariable("LICK_KEY_BENJII") ?? "default-benjii-key";
                
                var sigBwm = SignPayload(payload, keyBwm);
                var sigBenjii = SignPayload(payload, keyBenjii);

                var envelope = new
                {
                    payload = payloadObj,
                    security = new
                    {
                        required = new[] { "X-LICK-SIGNATURE-BWM", "X-LICK-SIGNATURE-BENJII" },
                        signatures = new[]
                        {
                            new { signer = "B.W. Maiden", alg = "HMACSHA512", sig = sigBwm },
                            new { signer = "General Benjii", alg = "HMACSHA512", sig = sigBenjii }
                        }
                    }
                };

                var jsonContent = JsonSerializer.Serialize(envelope, new JsonSerializerOptions { WriteIndented = true });
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");
                
                httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", authToken);

                var response = await httpClient.PostAsync($"{opsUrl}/api/krpt/triggers", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                Console.WriteLine($"📡 Response: {response.StatusCode}");
                Console.WriteLine($"📄 Content: {responseContent}");
                
                if (response.IsSuccessStatusCode)
                {
                    Console.WriteLine("✅ Trigger raised successfully!");
                }
                else
                {
                    Console.WriteLine("❌ Failed to raise trigger");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error: {ex.Message}");
            }
        }

        private static async Task MonitorTriggersAsync()
        {
            Console.WriteLine("📊 Monitoring Active Triggers...");
            Console.WriteLine("(This would connect to Sentinel monitoring endpoints)");
            
            // Placeholder for monitoring logic
            var mockTriggers = new[]
            {
                new { id = "TRG-001", status = "ACTIVE", type = "vault_transfer", created = DateTime.UtcNow.AddMinutes(-5) },
                new { id = "TRG-002", status = "COMPLETED", type = "compliance_check", created = DateTime.UtcNow.AddMinutes(-15) },
                new { id = "TRG-003", status = "PENDING", type = "liquidity_rebalance", created = DateTime.UtcNow.AddMinutes(-2) }
            };

            foreach (var trigger in mockTriggers)
            {
                var statusIcon = trigger.status switch
                {
                    "ACTIVE" => "🟡",
                    "COMPLETED" => "✅",
                    "PENDING" => "🔄",
                    _ => "❓"
                };
                
                Console.WriteLine($"{statusIcon} {trigger.id}: {trigger.type} - {trigger.status} ({trigger.created:HH:mm:ss})");
            }
        }

        private static void GenerateSignature(string payload, string key, string signer)
        {
            Console.WriteLine($"🔐 Generating LICK Signature for {signer}...");
            
            var signature = SignPayload(payload, key);
            
            Console.WriteLine($"📝 Payload: {payload}");
            Console.WriteLine($"🔑 Key: {key[..Math.Min(8, key.Length)]}...");
            Console.WriteLine($"✍️  Signer: {signer}");
            Console.WriteLine($"🔒 Signature: {signature}");
            
            Console.WriteLine("\n📋 Header Format:");
            Console.WriteLine($"X-LICK-SIGNATURE-{signer.ToUpper()}: {signature}");
        }

        private static string SignPayload(string payload, string key)
        {
            using var hmac = new HMACSHA512(Encoding.UTF8.GetBytes(key));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hash);
        }
    }
}