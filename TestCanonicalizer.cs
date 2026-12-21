using System;
using System.IO;
using Common.Fabric.Security;

class TestCanonicalizer
{
    static void Main(string[] args)
    {
        if (args.Length == 0)
        {
            Console.WriteLine("Usage: dotnet run <json-file>");
            return;
        }
        
        var jsonFile = args[0];
        if (!File.Exists(jsonFile))
        {
            Console.WriteLine($"File not found: {jsonFile}");
            return;
        }
        
        var json = File.ReadAllText(jsonFile);
        Console.WriteLine("=== INPUT JSON ===");
        Console.WriteLine(json.Substring(0, Math.Min(200, json.Length)));
        Console.WriteLine();
        
        var canonical = LickHmac.Canonicalize(json);
        Console.WriteLine("=== C# CANONICAL OUTPUT ===");
        Console.WriteLine(canonical.Substring(0, Math.Min(200, canonical.Length)));
        Console.WriteLine();
        
        Console.WriteLine("=== FULL CANONICAL OUTPUT ===");
        Console.WriteLine(canonical);
    }
}
