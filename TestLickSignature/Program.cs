using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace TestLickSignature
{
    class Program
    {
        static void Main(string[] args)
        {
            // Test data - will be replaced with actual values from Python logs
            string bodySample = @"{""IoltaAccount"":{""AccountName"":""Kore Collective Pty Ltd"",""Bank"":""Capitec Bank"",""AccountNumber"":""1053597150"",""RoutingNumber"":""470010"",""AchNumber"":""470010"",""SwiftCode"":""CABLZAJJ""},""IoltaCreditLineAmount"":1000000000,""IoltaCreditLineCurrency"":""ZAR"",""CorporateAccount"":{""EntityName"":""Kore Collective Pty Ltd"",""TradingAs"":""Kore Collective Pty Ltd"",""Email"":""bryan@korenet.cloud"",""PhoneNumber"":""+27 11 123 4567""},""CorporateAccountLimit"":1000000000,""CorporateCreditLineAmount"":1000000000,""CorporateCreditLineCurrency"":""ZAR"",""BankerLevel"":28,""FundingAmount"":0,""FundingCurrency"":""ZAR"",""FundingSourceVaultId"":""INVESTEC-NOSTRO-MARJORIE-20B"",""AuthorizedSigners"":[""General Benjii"",""BW Maiden"",""settlement.executor@korenet.vip""],""CreditLineFeatures"":{""active"":true,""usable"":true,""spendable"":true,""monetizable"":true,""transferable"":true,""callable"":true,""transactable"":true}}";
            string timestamp = "1732365136";
            
            // Key from Azure Key Vault LICK-KEY-BRYAN-MAIDEN (hex string)
            string keyHex = "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885";
            
            Console.WriteLine("=== LICK Signature Test ===");
            Console.WriteLine($"Body length: {bodySample.Length}");
            Console.WriteLine($"Timestamp: {timestamp}");
            Console.WriteLine($"Key (hex): {keyHex}");
            Console.WriteLine();
            
            // Canonicalize using LickHmac logic
            string canonical = Canonicalize(bodySample);
            Console.WriteLine($"Canonical: {canonical}");
            Console.WriteLine($"Canonical length: {canonical.Length}");
            Console.WriteLine();
            
            // Try different key interpretations
            Console.WriteLine("=== Attempt 1: Key as hex bytes ===");
            byte[] keyBytes1 = HexStringToByteArray(keyHex);
            string sig1 = ComputeHexHmac(canonical, timestamp, keyBytes1);
            Console.WriteLine($"Signature: {sig1}");
            Console.WriteLine();
            
            Console.WriteLine("=== Attempt 2: Key as UTF-8 string ===");
            byte[] keyBytes2 = Encoding.UTF8.GetBytes(keyHex);
            string sig2 = ComputeHexHmac(canonical, timestamp, keyBytes2);
            Console.WriteLine($"Signature: {sig2}");
            Console.WriteLine();
            
            Console.WriteLine("=== Attempt 3: Key as base64 (if valid) ===");
            try
            {
                byte[] keyBytes3 = Convert.FromBase64String(keyHex);
                string sig3 = ComputeHexHmac(canonical, timestamp, keyBytes3);
                Console.WriteLine($"Signature: {sig3}");
            }
            catch
            {
                Console.WriteLine("Key is not valid base64");
            }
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
        
        static byte[] HexStringToByteArray(string hex)
        {
            int numberChars = hex.Length;
            byte[] bytes = new byte[numberChars / 2];
            for (int i = 0; i < numberChars; i += 2)
                bytes[i / 2] = Convert.ToByte(hex.Substring(i, 2), 16);
            return bytes;
        }
    }
}
