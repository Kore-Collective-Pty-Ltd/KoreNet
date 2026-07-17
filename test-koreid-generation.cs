using System;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Common.Fabric.Services;

class Program
{
    static async Task Main(string[] args)
    {
        Console.WriteLine("=== KoreID Display Number Generation Test ===");
        
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(databaseName: "TestKoreIdDb")
            .Options;
            
        using var context = new FabricDbContext(options);
        
        var loggerFactory = LoggerFactory.Create(builder => builder.AddConsole());
        var logger = loggerFactory.CreateLogger<KoreIdService>();
        
        var service = new KoreIdService();
        
        try
        {
            Console.WriteLine("Testing consolidated KoreID service...");
        var logger = loggerFactory.CreateLogger<KoreIdDisplayService>();
        
        var service = new KoreIdDisplayService(context, logger);
        
        try
        {
            Console.WriteLine("Initializing lookup tables...");
            await service.InitializeLookupsAsync();
            Console.WriteLine("✓ Lookup tables initialized");
            
            var testCases = new[]
            {
                new { Type = "01", Name = "Standard", Currency = "EUR" },
                new { Type = "02", Name = "Vault", Currency = "USD" },
                new { Type = "03", Name = "Transaction", Currency = "GBP" },
                new { Type = "04", Name = "Message", Currency = "ZAR" }
            };
            
            Console.WriteLine("\n=== Generated KoreID Display Numbers ===");
            
            foreach (var testCase in testCases)
            {
                var displayId = await service.GenerateKoreIdDisplayAsync(testCase.Type, null, testCase.Currency);
                var isValid = await service.ValidateKoreIdDisplayAsync(displayId);
                var fullGuid = await service.GetFullGuidAsync(displayId);
                
                Console.WriteLine($"\n{testCase.Name} ({testCase.Type}):");
                Console.WriteLine($"  Display ID: {displayId}");
                Console.WriteLine($"  Length: {displayId.Length} chars");
                Console.WriteLine($"  Valid: {isValid}");
                Console.WriteLine($"  Full GUID: {fullGuid}");
                
                ValidateFormat(displayId, testCase.Name);
            }
            
            Console.WriteLine("\n=== Testing Sequence Generation ===");
            for (int i = 0; i < 3; i++)
            {
                var seqId = await service.GenerateKoreIdDisplayAsync("01", null, "EUR");
                Console.WriteLine($"Sequence {i + 1}: {seqId}");
            }
            
            Console.WriteLine("\n✓ All tests completed successfully!");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"\n❌ Error: {ex.Message}");
            Console.WriteLine($"Stack trace: {ex.StackTrace}");
        }
    }
    
    static void ValidateFormat(string displayId, string typeName)
    {
        try
        {
            if (displayId.Length != 34)
            {
                Console.WriteLine($"  ❌ Invalid length: {displayId.Length} (expected 34)");
                return;
            }
            
            var parts = displayId.Split('/');
            if (parts.Length != 2)
            {
                Console.WriteLine($"  ❌ Invalid format: missing '/' separator");
                return;
            }
            
            var s1 = parts[0];
            var remaining = parts[1].Split('-');
            
            if (s1.Length != 8)
            {
                Console.WriteLine($"  ❌ S1 invalid length: {s1.Length} (expected 8)");
                return;
            }
            
            if (remaining.Length != 5)
            {
                Console.WriteLine($"  ❌ Invalid segment count: {remaining.Length} (expected 5)");
                return;
            }
            
            var expectedLengths = new[] { 8, 4, 4, 4, 12 }; // S2, S3, S4, S5, S6
            for (int i = 0; i < expectedLengths.Length; i++)
            {
                if (remaining[i].Length != expectedLengths[i])
                {
                    Console.WriteLine($"  ❌ S{i + 2} invalid length: {remaining[i].Length} (expected {expectedLengths[i]})");
                    return;
                }
            }
            
            var datePrefix = s1.Substring(0, 6);
            if (!DateTime.TryParseExact(datePrefix, "ddMMyy", null, System.Globalization.DateTimeStyles.None, out _))
            {
                Console.WriteLine($"  ❌ Invalid date format in S1: {datePrefix}");
                return;
            }
            
            Console.WriteLine($"  ✓ Format validation passed");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"  ❌ Validation error: {ex.Message}");
        }
    }
}
