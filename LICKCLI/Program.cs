using System;
using System.CommandLine;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using System.Security.Cryptography;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.DependencyInjection;
using Common.Fabric.Security;

namespace LICKCLI
{
    class Program
    {
        private static IServiceProvider? _serviceProvider;
        
        static async Task<int> Main(string[] args)
        {
            var rootCommand = new RootCommand("LICK CLI - KoreNet LICK Authentication and Key Management Tool");

            SetupServices();

            var keyCommand = new Command("key", "LICK key management operations");
            
            var createKeyCommand = new Command("create", "Create a new LICK key");
            var keyNameOption = new Option<string>("--name", "Key name") { IsRequired = true };
            var keySizeOption = new Option<int>("--size", () => 4096, "Key size in bits");
            createKeyCommand.AddOption(keyNameOption);
            createKeyCommand.AddOption(keySizeOption);
            createKeyCommand.SetHandler(async (name, size) => await CreateKeyAsync(name, size), keyNameOption, keySizeOption);
            keyCommand.AddCommand(createKeyCommand);

            var listKeysCommand = new Command("list", "List all LICK keys");
            listKeysCommand.SetHandler(async () => await ListKeysAsync());
            keyCommand.AddCommand(listKeysCommand);

            var rotateKeyCommand = new Command("rotate", "Rotate a LICK key");
            var rotateKeyIdOption = new Option<string>("--key-id", "Key ID to rotate") { IsRequired = true };
            rotateKeyCommand.AddOption(rotateKeyIdOption);
            rotateKeyCommand.SetHandler(async (keyId) => await RotateKeyAsync(keyId), rotateKeyIdOption);
            keyCommand.AddCommand(rotateKeyCommand);

            rootCommand.AddCommand(keyCommand);

            var signCommand = new Command("sign", "Generate LICK signature for data");
            var dataOption = new Option<string>("--data", "Data to sign") { IsRequired = true };
            var keyIdOption = new Option<string>("--key-id", "Key ID for signing") { IsRequired = true };
            var algorithmOption = new Option<string>("--algorithm", () => "HMACSHA512", "Signature algorithm (HMACSHA512, RS256)");
            
            signCommand.AddOption(dataOption);
            signCommand.AddOption(keyIdOption);
            signCommand.AddOption(algorithmOption);
            signCommand.SetHandler(async (data, keyId, algorithm) => 
                await SignDataAsync(data, keyId, algorithm), dataOption, keyIdOption, algorithmOption);
            rootCommand.AddCommand(signCommand);

            var verifyCommand = new Command("verify", "Verify LICK signature");
            var verifyDataOption = new Option<string>("--data", "Original data") { IsRequired = true };
            var signatureOption = new Option<string>("--signature", "Signature to verify") { IsRequired = true };
            var verifyKeyIdOption = new Option<string>("--key-id", "Key ID for verification") { IsRequired = true };
            
            verifyCommand.AddOption(verifyDataOption);
            verifyCommand.AddOption(signatureOption);
            verifyCommand.AddOption(verifyKeyIdOption);
            verifyCommand.SetHandler(async (data, signature, keyId) => 
                await VerifySignatureAsync(data, signature, keyId), verifyDataOption, signatureOption, verifyKeyIdOption);
            rootCommand.AddCommand(verifyCommand);

            var dualSignCommand = new Command("dual-sign", "Generate dual LICK signatures (BWM + BENJII)");
            var dualDataOption = new Option<string>("--data", "Data to sign") { IsRequired = true };
            var bwmKeyOption = new Option<string>("--bwm-key", "BWM signing key") { IsRequired = false };
            var benjiiKeyOption = new Option<string>("--benjii-key", "BENJII signing key") { IsRequired = false };
            
            dualSignCommand.AddOption(dualDataOption);
            dualSignCommand.AddOption(bwmKeyOption);
            dualSignCommand.AddOption(benjiiKeyOption);
            dualSignCommand.SetHandler(async (data, bwmKey, benjiiKey) => 
                await GenerateDualSignatureAsync(data, bwmKey, benjiiKey), dualDataOption, bwmKeyOption, benjiiKeyOption);
            rootCommand.AddCommand(dualSignCommand);

            var envelopeCommand = new Command("envelope", "Create LICK authentication envelope");
            var payloadOption = new Option<string>("--payload", "JSON payload to wrap") { IsRequired = true };
            var envelopeBwmKeyOption = new Option<string>("--bwm-key", "BWM signing key") { IsRequired = false };
            var envelopeBenjiiKeyOption = new Option<string>("--benjii-key", "BENJII signing key") { IsRequired = false };
            
            envelopeCommand.AddOption(payloadOption);
            envelopeCommand.AddOption(envelopeBwmKeyOption);
            envelopeCommand.AddOption(envelopeBenjiiKeyOption);
            envelopeCommand.SetHandler(async (payload, bwmKey, benjiiKey) => 
                await CreateLickEnvelopeAsync(payload, bwmKey, benjiiKey), payloadOption, envelopeBwmKeyOption, envelopeBenjiiKeyOption);
            rootCommand.AddCommand(envelopeCommand);

            var vaultCommand = new Command("vault", "Azure Key Vault operations");
            
            var vaultListCommand = new Command("list", "List keys from Azure Key Vault");
            vaultListCommand.SetHandler(async () => await ListVaultKeysAsync());
            vaultCommand.AddCommand(vaultListCommand);

            var vaultGetCommand = new Command("get", "Get key from Azure Key Vault");
            var vaultKeyIdOption = new Option<string>("--key-id", "Key ID to retrieve") { IsRequired = true };
            vaultGetCommand.AddOption(vaultKeyIdOption);
            vaultGetCommand.SetHandler(async (keyId) => await GetVaultKeyAsync(keyId), vaultKeyIdOption);
            vaultCommand.AddCommand(vaultGetCommand);

            rootCommand.AddCommand(vaultCommand);

            return await rootCommand.InvokeAsync(args);
        }

        private static void SetupServices()
        {
            var configuration = new ConfigurationBuilder()
                .AddJsonFile("appsettings.json", optional: true)
                .AddEnvironmentVariables()
                .Build();

            var services = new ServiceCollection();
            services.AddSingleton<IConfiguration>(configuration);
            services.AddLogging(builder => builder.AddConsole());
            services.AddScoped<ILICKKeyService, LICKKeyService>();

            _serviceProvider = services.BuildServiceProvider();
        }

        private static async Task CreateKeyAsync(string name, int size)
        {
            Console.WriteLine($"🔑 Creating LICK key: {name} (size: {size} bits)");
            
            try
            {
                var lickService = _serviceProvider!.GetRequiredService<ILICKKeyService>();
                var keyId = await lickService.CreateLICKKeyAsync(name, size);
                
                Console.WriteLine($"✅ Key created successfully!");
                Console.WriteLine($"🆔 Key ID: {keyId}");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error creating key: {ex.Message}");
            }
        }

        private static async Task ListKeysAsync()
        {
            Console.WriteLine("📋 Listing LICK keys...");
            
            try
            {
                var lickService = _serviceProvider!.GetRequiredService<ILICKKeyService>();
                var keys = await lickService.ListLICKKeysAsync();
                
                if (keys.Count == 0)
                {
                    Console.WriteLine("📭 No LICK keys found");
                    return;
                }

                Console.WriteLine($"🔑 Found {keys.Count} LICK key(s):");
                foreach (var key in keys)
                {
                    Console.WriteLine($"  • {key}");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error listing keys: {ex.Message}");
            }
        }

        private static async Task RotateKeyAsync(string keyId)
        {
            Console.WriteLine($"🔄 Rotating LICK key: {keyId}");
            
            try
            {
                var lickService = _serviceProvider!.GetRequiredService<ILICKKeyService>();
                var success = await lickService.RotateLICKKeyAsync(keyId);
                
                if (success)
                {
                    Console.WriteLine("✅ Key rotated successfully!");
                }
                else
                {
                    Console.WriteLine("❌ Key rotation failed");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error rotating key: {ex.Message}");
            }
        }

        private static async Task SignDataAsync(string data, string keyId, string algorithm)
        {
            Console.WriteLine($"🔐 Signing data with {algorithm}...");
            
            try
            {
                if (algorithm.ToUpper() == "HMACSHA512")
                {
                    var signature = SignWithHMACSHA512(data, keyId);
                    Console.WriteLine($"✅ HMACSHA512 Signature: {signature}");
                }
                else if (algorithm.ToUpper() == "RS256")
                {
                    var lickService = _serviceProvider!.GetRequiredService<ILICKKeyService>();
                    var signature = await lickService.SignWithLICKKeyAsync(keyId, data);
                    Console.WriteLine($"✅ RS256 Signature: {signature}");
                }
                else
                {
                    Console.WriteLine($"❌ Unsupported algorithm: {algorithm}");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error signing data: {ex.Message}");
            }
        }

        private static async Task VerifySignatureAsync(string data, string signature, string keyId)
        {
            Console.WriteLine("🔍 Verifying signature...");
            
            try
            {
                var lickService = _serviceProvider!.GetRequiredService<ILICKKeyService>();
                var isValid = await lickService.ValidateLICKSignatureAsync(keyId, data, signature);
                
                if (isValid)
                {
                    Console.WriteLine("✅ Signature is valid!");
                }
                else
                {
                    Console.WriteLine("❌ Signature is invalid!");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error verifying signature: {ex.Message}");
            }
        }

        private static async Task GenerateDualSignatureAsync(string data, string? bwmKey, string? benjiiKey)
        {
            Console.WriteLine("🔐 Generating dual LICK signatures (BWM + BENJII)...");
            
            // PRODUCTION ENFORCEMENT: LICK signing keys must be configured
            var actualBwmKey = bwmKey ?? Environment.GetEnvironmentVariable("LICK_KEY_BWM");
            var actualBenjiiKey = benjiiKey ?? Environment.GetEnvironmentVariable("LICK_KEY_BENJII");
            
            if (string.IsNullOrEmpty(actualBwmKey) || string.IsNullOrEmpty(actualBenjiiKey))
            {
                Console.WriteLine("❌ PRODUCTION ENFORCEMENT: LICK_KEY_BWM and LICK_KEY_BENJII must be configured via --bwm-key/--benjii-key options or environment variables.");
                return;
            }
            
            try
            {
                var bwmSignature = SignWithHMACSHA512(data, actualBwmKey);
                var benjiiSignature = SignWithHMACSHA512(data, actualBenjiiKey);
                
                Console.WriteLine("✅ Dual signatures generated:");
                Console.WriteLine($"🔑 BWM Signature: {bwmSignature}");
                Console.WriteLine($"🔑 BENJII Signature: {benjiiSignature}");
                
                Console.WriteLine("\n📋 HTTP Headers:");
                Console.WriteLine($"X-LICK-SIGNATURE-BWM: {bwmSignature}");
                Console.WriteLine($"X-LICK-SIGNATURE-BENJII: {benjiiSignature}");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error generating dual signatures: {ex.Message}");
            }
        }

        private static async Task CreateLickEnvelopeAsync(string payload, string? bwmKey, string? benjiiKey)
        {
            Console.WriteLine("📦 Creating LICK authentication envelope...");
            
            // PRODUCTION ENFORCEMENT: LICK signing keys must be configured
            var actualBwmKey = bwmKey ?? Environment.GetEnvironmentVariable("LICK_KEY_BWM");
            var actualBenjiiKey = benjiiKey ?? Environment.GetEnvironmentVariable("LICK_KEY_BENJII");
            
            if (string.IsNullOrEmpty(actualBwmKey) || string.IsNullOrEmpty(actualBenjiiKey))
            {
                Console.WriteLine("❌ PRODUCTION ENFORCEMENT: LICK_KEY_BWM and LICK_KEY_BENJII must be configured via --bwm-key/--benjii-key options or environment variables.");
                return;
            }
            
            try
            {
                var payloadObj = JsonSerializer.Deserialize<object>(payload);
                var bwmSignature = SignWithHMACSHA512(payload, actualBwmKey);
                var benjiiSignature = SignWithHMACSHA512(payload, actualBenjiiKey);
                
                var envelope = new
                {
                    payload = payloadObj,
                    security = new
                    {
                        required = new[] { "X-LICK-SIGNATURE-BWM", "X-LICK-SIGNATURE-BENJII" },
                        signatures = new[]
                        {
                            new { signer = "B.W. Maiden", alg = "HMACSHA512", sig = bwmSignature },
                            new { signer = "General Benjii", alg = "HMACSHA512", sig = benjiiSignature }
                        }
                    }
                };
                
                var envelopeJson = JsonSerializer.Serialize(envelope, new JsonSerializerOptions { WriteIndented = true });
                Console.WriteLine("✅ LICK envelope created:");
                Console.WriteLine(envelopeJson);
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error creating envelope: {ex.Message}");
            }
        }

        private static async Task ListVaultKeysAsync()
        {
            Console.WriteLine("🔑 Listing Azure Key Vault keys...");
            
            try
            {
                var lickService = _serviceProvider!.GetRequiredService<ILICKKeyService>();
                var keys = await lickService.ListLICKKeysAsync();
                
                Console.WriteLine($"🔑 Found {keys.Count} key(s) in Azure Key Vault:");
                foreach (var key in keys)
                {
                    Console.WriteLine($"  • {key}");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error accessing Azure Key Vault: {ex.Message}");
            }
        }

        private static async Task GetVaultKeyAsync(string keyId)
        {
            Console.WriteLine($"🔍 Retrieving key from Azure Key Vault: {keyId}");
            
            try
            {
                var lickService = _serviceProvider!.GetRequiredService<ILICKKeyService>();
                var key = await lickService.GetLICKKeyAsync(keyId);
                
                Console.WriteLine("✅ Key retrieved successfully:");
                Console.WriteLine($"🆔 Key ID: {key.Id}");
                Console.WriteLine($"📛 Key Name: {key.Name}");
                Console.WriteLine($"🔧 Key Type: {key.KeyType}");
                Console.WriteLine($"📅 Created: {key.Properties.CreatedOn}");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"❌ Error retrieving key: {ex.Message}");
            }
        }

        private static string SignWithHMACSHA512(string data, string key)
        {
            using var hmac = new HMACSHA512(Encoding.UTF8.GetBytes(key));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToBase64String(hash);
        }
    }
}
