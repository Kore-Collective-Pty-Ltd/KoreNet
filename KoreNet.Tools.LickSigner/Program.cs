using System;
using System.CommandLine;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using Common.Fabric.Security;

namespace KoreNet.Tools.LickSigner
{
    class Program
    {
        static async Task<int> Main(string[] args)
        {
            var fileOption = new Option<FileInfo?>(
                aliases: new[] { "--file", "-f" },
                description: "Path to JSON payload file (if omitted, reads from stdin)");

            var signerOption = new Option<string>(
                aliases: new[] { "--signer", "-s" },
                getDefaultValue: () => "bryan-maiden",
                description: "Signer ID for key lookup");

            var timestampOption = new Option<string?>(
                aliases: new[] { "--ts", "-t" },
                description: "Unix timestamp (if omitted, uses current time)");

            var modeOption = new Option<string>(
                aliases: new[] { "--mode", "-m" },
                getDefaultValue: () => "classic",
                description: "Signature mode: classic or universal");

            var nonceOption = new Option<string>(
                aliases: new[] { "--nonce", "-n" },
                getDefaultValue: () => Guid.Empty.ToString("N"),
                description: "Nonce for universal LICK mode");

            var rootCommand = new RootCommand("KoreNet LICK Signature Generator")
            {
                fileOption,
                signerOption,
                timestampOption,
                modeOption,
                nonceOption
            };

            rootCommand.SetHandler(async (file, signer, ts, mode, nonce) =>
            {
                try
                {
                    // Read payload
                    string payloadJson;
                    if (file != null && file.Exists)
                    {
                        payloadJson = await File.ReadAllTextAsync(file.FullName);
                    }
                    else if (file == null)
                    {
                        using var reader = new StreamReader(Console.OpenStandardInput(), Console.InputEncoding);
                        payloadJson = await reader.ReadToEndAsync();
                    }
                    else
                    {
                        Console.Error.WriteLine($"Error: File not found: {file.FullName}");
                        Environment.Exit(1);
                        return;
                    }

                    // Get timestamp
                    var timestamp = ts ?? DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();

                    // Initialize LICK key service
                    var lickKeyService = new LickKeyService();
                    var key = await lickKeyService.GetLickKeyAsync(signer);

                    // Convert key to bytes
                    byte[] keyBytes;
                    try
                    {
                        keyBytes = Convert.FromBase64String(key);
                    }
                    catch
                    {
                        keyBytes = Encoding.UTF8.GetBytes(key);
                    }

                    if (mode == "universal")
                    {
                        // Universal LICK mode
                        var signaturePayload = $"{payloadJson}|{timestamp}|{nonce}|{signer}";
                        using var hmac = new System.Security.Cryptography.HMACSHA256(keyBytes);
                        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(signaturePayload));
                        var sigB64 = Convert.ToBase64String(hash);

                        Console.WriteLine($"ts={timestamp}");
                        Console.WriteLine($"sig={sigB64}");
                        Console.WriteLine($"nonce={nonce}");
                        Console.WriteLine($"signer={signer}");
                    }
                    else
                    {
                        // Classic LICK mode
                        var canonical = LickHmac.Canonicalize(payloadJson);
                        var sigHex = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);

                        Console.WriteLine($"ts={timestamp}");
                        Console.WriteLine($"sig={sigHex}");
                    }

                    Environment.Exit(0);
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine($"Error: {ex.Message}");
                    Console.Error.WriteLine($"Stack trace: {ex.StackTrace}");
                    Environment.Exit(1);
                }
            }, fileOption, signerOption, timestampOption, modeOption, nonceOption);

            return await rootCommand.InvokeAsync(args);
        }
    }
}
