using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

class Program
{
    static void Main()
    {
        // Use actual Python payload (with + not \u002B)
        string bodyFromPython = @"{""IoltaAccount"":{""AccountName"":""Kore Collective Pty Ltd"",""Bank"":""Capitec Bank"",""AccountNumber"":""1053597150"",""RoutingNumber"":""470010"",""AchNumber"":""470010"",""SwiftCode"":""CABLZAJJ""},""IoltaCreditLineAmount"":1000000000,""IoltaCreditLineCurrency"":""ZAR"",""CorporateAccount"":{""EntityName"":""Kore Collective Pty Ltd"",""TradingAs"":""Kore Collective Pty Ltd"",""Email"":""bryan@korenet.cloud"",""PhoneNumber"":""+27 11 123 4567""},""CorporateAccountLimit"":1000000000,""CorporateCreditLineAmount"":1000000000,""CorporateCreditLineCurrency"":""ZAR"",""BankerLevel"":28,""FundingAmount"":0,""FundingCurrency"":""ZAR"",""FundingSourceVaultId"":""INVESTEC-NOSTRO-MARJORIE-20B"",""AuthorizedSigners"":[""General Benjii"",""BW Maiden"",""settlement.executor@korenet.vip""],""CreditLineFeatures"":{""active"":true,""usable"":true,""spendable"":true,""monetizable"":true,""transferable"":true,""callable"":true,""transactable"":true}}";
        
        Console.WriteLine("Body from Python (first 300 chars):");
        Console.WriteLine(bodyFromPython.Substring(0, Math.Min(300, bodyFromPython.Length)));
        Console.WriteLine();
        
        // Canonicalize it
        string canonical = Canonicalize(bodyFromPython);
        Console.WriteLine("After C# canonicalization (first 300 chars):");
        Console.WriteLine(canonical.Substring(0, Math.Min(300, canonical.Length)));
        Console.WriteLine();
        
        int idx = canonical.IndexOf("PhoneNumber");
        Console.WriteLine("Phone number section:");
        Console.WriteLine(canonical.Substring(idx, 40));
        Console.WriteLine();
        
        // Compute signature
        string timestamp = "1732365136";
        string keyStr = "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885";
        byte[] keyBytes = Convert.FromBase64String(keyStr);
        
        string sig = ComputeHexHmac(canonical, timestamp, keyBytes);
        Console.WriteLine($"Signature: {sig}");
    }
    
    static string Canonicalize(string bodyJson)
    {
        try
        {
            using var doc = JsonDocument.Parse(bodyJson);
            var options = new JsonSerializerOptions
            {
                WriteIndented = false,
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            };
            return JsonSerializer.Serialize(doc.RootElement, options);
        }
        catch
        {
            return bodyJson.Trim();
        }
    }
    
    static string ComputeHexHmac(string canonical, string ts, byte[] key)
    {
        var data = Encoding.UTF8.GetBytes(canonical + "\n" + ts);
        using var hmac = new HMACSHA256(key);
        var sig = hmac.ComputeHash(data);
        return Convert.ToHexString(sig).ToLowerInvariant();
    }
}
