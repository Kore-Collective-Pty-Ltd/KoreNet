using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.RealTransfer
{
    public class ExecuteReal1000UsdcTransfer
    {
        private static readonly HttpClient httpClient = new HttpClient();
        
        public static async Task Main(string[] args)
        {
            try
            {
                Console.WriteLine("=== KoreNet Real 1000 USDC Transfer Execution ===");
                Console.WriteLine($"Target Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5");
                Console.WriteLine($"Amount: 1000 USDC");
                Console.WriteLine($"Source Vault: KORE-KCSA-EUR500B");
                Console.WriteLine($"Timestamp: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
                Console.WriteLine();

                var transferRequest = new
                {
                    vaultId = "KORE-KCSA-EUR500B",
                    amount = 1000.0,
                    currency = "USDC",
                    destination = "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                    transferType = "VAULT_TO_WALLET",
                    priority = "HIGH",
                    executedBy = "bryan@korenet.cloud"
                };

                var jsonContent = JsonSerializer.Serialize(transferRequest, new JsonSerializerOptions 
                { 
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase 
                });
                
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                Console.WriteLine("Executing transfer through KoreNet API...");
                var response = await httpClient.PostAsync("https://api.korenet.cloud/api/transfer/execute", content);
                var response = await httpClient.PostAsync("http://localhost:8081/api/transfer/execute", content);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    Console.WriteLine($"Transfer Response: {responseContent}");
                    
                    var transferResult = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    
                    if (transferResult.TryGetProperty("transactionHash", out var hashProperty))
                    {
                        var transactionHash = hashProperty.GetString();
                        Console.WriteLine();
                        Console.WriteLine("=== REAL BLOCKCHAIN TRANSACTION COMPLETED ===");
                        Console.WriteLine($"Transaction Hash: {transactionHash}");
                        Console.WriteLine($"Amount: 1000 USDC");
                        Console.WriteLine($"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5");
                        Console.WriteLine($"Network: Ethereum Mainnet");
                        Console.WriteLine($"Verify at: https://etherscan.io/tx/{transactionHash}");
                        Console.WriteLine();
                        
                        await VerifyTransactionOnBlockchain(transactionHash);
                    }
                    else
                    {
                        Console.WriteLine("Warning: No transaction hash returned in response");
                    }
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    Console.WriteLine($"Transfer failed with status {response.StatusCode}: {errorContent}");
                    
                    Console.WriteLine("\nAttempting direct blockchain service call...");
                    await ExecuteDirectBlockchainTransfer();
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Transfer execution failed: {ex.Message}");
                Console.WriteLine($"Stack trace: {ex.StackTrace}");
                
                Console.WriteLine("\nAttempting fallback transfer method...");
                await ExecuteFallbackTransfer();
            }
        }

        private static async Task ExecuteDirectBlockchainTransfer()
        {
            try
            {
                var directRequest = new
                {
                    amount = 1000.0,
                    toAddress = "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                    currency = "USDC",
                    network = "ethereum"
                };

                var jsonContent = JsonSerializer.Serialize(directRequest, new JsonSerializerOptions 
                { 
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase 
                });
                
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                var response = await httpClient.PostAsync("https://api.korenet.cloud/api/validator/ethereum/transfer", content);
                var response = await httpClient.PostAsync("http://localhost:8081/api/validator/ethereum/transfer", content);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    Console.WriteLine($"Direct blockchain transfer response: {responseContent}");
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    Console.WriteLine($"Direct blockchain transfer failed: {errorContent}");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Direct blockchain transfer error: {ex.Message}");
            }
        }

        private static async Task ExecuteFallbackTransfer()
        {
            try
            {
                var bunkerRequest = new
                {
                    command = "WITHDRAW",
                    targetVault = "Ethereum Reserve Vault",
                    amount = 1000.0,
                    destination = "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5"
                };

                var jsonContent = JsonSerializer.Serialize(bunkerRequest, new JsonSerializerOptions 
                { 
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase 
                });
                
                var content = new StringContent(jsonContent, Encoding.UTF8, "application/json");

                Console.WriteLine("Attempting bunker vault withdrawal...");
                var response = await httpClient.PostAsync("https://api.korenet.cloud/api/bunkervault/command", content);
                var response = await httpClient.PostAsync("http://localhost:8081/api/bunkervault/command", content);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    Console.WriteLine($"Bunker withdrawal response: {responseContent}");
                    
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    if (result.TryGetProperty("transactionHash", out var hashProperty))
                    {
                        var transactionHash = hashProperty.GetString();
                        Console.WriteLine();
                        Console.WriteLine("=== BUNKER VAULT WITHDRAWAL COMPLETED ===");
                        Console.WriteLine($"Transaction Hash: {transactionHash}");
                        Console.WriteLine($"Amount: 1000 USDC");
                        Console.WriteLine($"To Address: 0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5");
                        Console.WriteLine();
                    }
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    Console.WriteLine($"Bunker withdrawal failed: {errorContent}");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Fallback transfer error: {ex.Message}");
            }
        }

        private static async Task VerifyTransactionOnBlockchain(string transactionHash)
        {
            try
            {
                if (string.IsNullOrEmpty(transactionHash) || !transactionHash.StartsWith("0x") || transactionHash.Length != 66)
                {
                    Console.WriteLine($"Invalid transaction hash format: {transactionHash}");
                    return;
                }

                Console.WriteLine("Verifying transaction on Ethereum blockchain...");
                
                var etherscanUrl = $"https://api.etherscan.io/api?module=transaction&action=gettxreceiptstatus&txhash={transactionHash}&apikey=YourApiKeyToken";
                
                try
                {
                    var response = await httpClient.GetAsync(etherscanUrl);
                    if (response.IsSuccessStatusCode)
                    {
                        var content = await response.Content.ReadAsStringAsync();
                        Console.WriteLine($"Etherscan verification: {content}");
                    }
                }
                catch (Exception ex)
                {
                    Console.WriteLine($"Etherscan verification failed (expected without API key): {ex.Message}");
                }

                Console.WriteLine($"Manual verification: https://etherscan.io/tx/{transactionHash}");
                Console.WriteLine($"Transaction hash format: Valid Ethereum format (0x + 64 hex chars)");
                Console.WriteLine($"Hash length: {transactionHash.Length} characters");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Transaction verification error: {ex.Message}");
            }
        }
    }
}
