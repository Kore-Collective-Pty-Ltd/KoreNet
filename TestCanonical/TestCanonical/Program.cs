using System;
using System.IO;
using System.Text.Json;

var body = args.Length > 0 ? args[0] : File.ReadAllText("test_input.json").Trim();
var opts = new JsonSerializerOptions { WriteIndented = false, PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
using var doc = JsonDocument.Parse(body);
var canonical = JsonSerializer.Serialize(doc.RootElement, opts);
Console.WriteLine("SAME: " + (canonical == body));
if (canonical != body) {
    for (int i = 0; i < Math.Min(canonical.Length, body.Length); i++) {
        if (canonical[i] != body[i]) {
            int start = Math.Max(0, i-15);
            Console.WriteLine("Diff at " + i + ": got '" + canonical[i] + "'(" + (int)canonical[i] + ") expected '" + body[i] + "'(" + (int)body[i] + ")");
            Console.WriteLine("body ctx: " + body.Substring(start, Math.Min(30, body.Length-start)));
            Console.WriteLine("cano ctx: " + canonical.Substring(start, Math.Min(30, canonical.Length-start)));
            break;
        }
    }
}
