using System;
using System.IO;
using Common.Fabric.Security;

class TestLickCanonicalizer
{
    static void Main(string[] args)
    {
        if (args.Length < 2)
        {
            Console.WriteLine("Usage: dotnet run <json-file> <timestamp>");
            return;
        }
        
        var jsonFile = args[0];
        var timestamp = args[1];
        
        if (!File.Exists(jsonFile))
        {
            Console.WriteLine($"File not found: {jsonFile}");
            return;
        }
        
        var json = File.ReadAllText(jsonFile);
        Console.WriteLine("=== INPUT JSON ===");
        Console.WriteLine($"Length: {json.Length} bytes");
        Console.WriteLine($"First 200 chars: {json.Substring(0, Math.Min(200, json.Length))}");
        Console.WriteLine();
        
        var canonical = LickHmac.Canonicalize(json);
        Console.WriteLine("=== C# CANONICAL OUTPUT ===");
        Console.WriteLine($"Length: {canonical.Length} bytes");
        Console.WriteLine($"First 200 chars: {canonical.Substring(0, Math.Min(200, canonical.Length))}");
        Console.WriteLine();
        
        Console.WriteLine("=== FULL CANONICAL (for Python comparison) ===");
        Console.WriteLine(canonical);
        Console.WriteLine();
        
        // If we have a key in environment, compute the signature
        var keyEnv = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
        if (!string.IsNullOrEmpty(keyEnv))
        {
            byte[] keyBytes;
            try
            {
                keyBytes = Convert.FromBase64String(keyEnv);
            }
            catch
            {
                keyBytes = System.Text.Encoding.UTF8.GetBytes(keyEnv);
            }
            
            var signature = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);
            Console.WriteLine("=== C# SIGNATURE ===");
            Console.WriteLine($"Timestamp: {timestamp}");
            Console.WriteLine($"Signature: {signature}");
            Console.WriteLine();
            Console.WriteLine("This signature should match what the server expects!");
        }
        else
        {
            Console.WriteLine("(Set KORE_LICK_HMAC_KEY environment variable to compute signature)");
        }
    }
}
