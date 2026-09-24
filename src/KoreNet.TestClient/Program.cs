using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography.X509Certificates;
using KoreNet.Extensions;
using KoreNet.Services;

namespace KoreNet.TestClient
{
    public class Program
    {
        public static async Task Main(string[] args)
        {
            Console.WriteLine("🚀 KoreNet Production API Test Client");
            Console.WriteLine("=====================================\n");

            // Build configuration
            var configuration = new ConfigurationBuilder()
                .SetBasePath(Directory.GetCurrentDirectory())
                .AddJsonFile("appsettings.json", optional: false, reloadOnChange: true)
                .AddEnvironmentVariables()
                .Build();

            // Build host with services
            var host = CreateHostBuilder(args, configuration).Build();

            // Get services
            var apiClient = host.Services.GetRequiredService<IKoreNetApiClient>();
            var logger = host.Services.GetRequiredService<ILogger<Program>>();

            try
            {
                // Test all API endpoints
                await TestApiEndpoints(apiClient, logger);
            }
            catch (Exception ex)
            {
                logger.LogError(ex, "Test execution failed");
                Console.WriteLine($"❌ Test failed: {ex.Message}");
            }

            Console.WriteLine("\n✅ Test completed. Press any key to exit...");
            Console.ReadKey();
        }

        private static IHostBuilder CreateHostBuilder(string[] args, IConfiguration configuration) =>
            Host.CreateDefaultBuilder(args)
                .ConfigureServices((context, services) =>
                {
                    // Add KoreNet API services
                    services.AddKoreNetApi(configuration);
                    
                    // Add logging
                    services.AddLogging(builder =>
                    {
                        builder.AddConsole();
                        builder.SetMinimumLevel(LogLevel.Information);
                    });
                });

        private static async Task TestApiEndpoints(IKoreNetApiClient apiClient, ILogger logger)
        {
            var services = new Dictionary<string, string>
            {
                { "KeyManagement", "keymanagement" },
                { "Authentication", "authentication" },
                { "Identity", "identity" },
                { "LickVerification", "lickverification" },
                { "OpenBanking", "openbanking" }
            };

            Console.WriteLine("🧪 Testing API Endpoints...\n");

            foreach (var service in services)
            {
                Console.Write($"   {service.Key,-20}: ");
                
                try
                {
                    var isHealthy = await apiClient.HealthCheckAsync(service.Value);
                    
                    if (isHealthy)
                    {
                        Console.WriteLine("✅ Healthy", Color.Green);
                        logger.LogInformation("{Service} API is healthy", service.Key);
                    }
                    else
                    {
                        Console.WriteLine("⚠️  Unhealthy", Color.Yellow);
                        logger.LogWarning("{Service} API is unhealthy", service.Key);
                    }
                }
                catch (Exception ex)
                {
                    Console.WriteLine($"❌ Error: {ex.Message}", Color.Red);
                    logger.LogError(ex, "Error testing {Service} API", service.Key);
                }
                
                // Small delay between requests
                await Task.CompletedTask; // PRODUCTION: Real operation - no artificial delays
            }

            Console.WriteLine("\n📊 Certificate Information:");
            await DisplayCertificateInfo();
        }

        private static async Task DisplayCertificateInfo()
        {
            try
            {
                // Check if certificates are installed
                using var store = new X509Store(StoreName.My, StoreLocation.CurrentUser);
                store.Open(OpenFlags.ReadOnly);
                
                var allCerts = store.Certificates;
                var korenetCerts = allCerts.Cast<X509Certificate2>()
                    .Where(c => c.Subject.Contains("korenet", StringComparison.OrdinalIgnoreCase) ||
                               c.Issuer.Contains("korenet", StringComparison.OrdinalIgnoreCase))
                    .ToList();

                if (korenetCerts.Any())
                {
                    Console.WriteLine($"   Found {korenetCerts.Count} KoreNet certificate(s)");
                    
                    foreach (var cert in korenetCerts)
                    {
                        Console.WriteLine($"   • Subject: {cert.Subject}");
                        Console.WriteLine($"     Thumbprint: {cert.Thumbprint}");
                        Console.WriteLine($"     Expires: {cert.NotAfter:yyyy-MM-dd}");
                        Console.WriteLine($"     Valid: {(cert.NotAfter > DateTime.Now ? "Yes" : "No")}");
                        Console.WriteLine();
                    }
                }
                else
                {
                    Console.WriteLine("   ⚠️  No KoreNet certificates found in certificate store");
                    Console.WriteLine("   💡 Run the certificate installation script first:");
                    Console.WriteLine("      .\\config\\api-certificates.ps1 -InstallCertificates");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"   ❌ Error checking certificates: {ex.Message}");
            }
        }
    }

    // Extension for colored console output
    public static class ConsoleExtensions
    {
        public static void WriteLine(string text, ConsoleColor color)
        {
            var originalColor = Console.ForegroundColor;
            Console.ForegroundColor = color;
            Console.WriteLine(text);
            Console.ForegroundColor = originalColor;
        }
    }

    // Enum for colors
    public enum Color
    {
        Green = ConsoleColor.Green,
        Yellow = ConsoleColor.Yellow,
        Red = ConsoleColor.Red,
        Cyan = ConsoleColor.Cyan
    }
}