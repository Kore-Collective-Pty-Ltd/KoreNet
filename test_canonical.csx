using System;
using System.Text;
using System.Text.Json;
using System.Text.Unicode;
using System.Text.Encodings.Web;

var Compact = new JsonSerializerOptions { WriteIndented = false, PropertyNamingPolicy = JsonNamingPolicy.CamelCase };

string bodyJson = args[0];
using var doc = JsonDocument.Parse(bodyJson);
var canonical = JsonSerializer.Serialize(doc.RootElement, Compact);
Console.WriteLine("CANONICAL:");
Console.WriteLine(canonical);
Console.WriteLine("DIFFERS: " + (canonical != bodyJson ? "YES" : "NO"));
if (canonical != bodyJson) {
    // find first difference
    for (int i = 0; i < Math.Min(canonical.Length, bodyJson.Length); i++) {
        if (canonical[i] != bodyJson[i]) {
            Console.WriteLine("First diff at index " + i + ": canonical='" + canonical[i] + "'(" + (int)canonical[i] + ") body='" + bodyJson[i] + "'(" + (int)bodyJson[i] + ")");
            Console.WriteLine("Context: " + bodyJson.Substring(Math.Max(0,i-20), Math.Min(40, bodyJson.Length-Math.Max(0,i-20))));
            break;
        }
    }
}
