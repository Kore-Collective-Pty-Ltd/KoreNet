using System;
using System.IO;
using System.IO.Compression;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KorePulse.Core;
using KorePulse.Core.Interfaces;

namespace KorePulse.Services.Services
{
    public class KrptService : BaseService, IKrptService
    {
        private readonly IConfiguration _config;
        public KrptService(ILogger<KrptService> logger, IConfiguration config) : base(logger)
        {
            _config = config;
        }

        public async Task<string> ExportKrptAsync(byte[] data, string contentType)
        {
            LogInfo("Starting KRPT export process.");
            var envelope = new
            {
                Metadata = new {
                    TimestampUtc = DateTime.UtcNow,
                    ContentType = contentType,
                    Application = _config["KorePulse:ApplicationName"] ?? "KorePulse"
                },
                Payload = Convert.ToBase64String(await CompressAsync(data))
            };
            var json = JsonSerializer.Serialize(envelope);
            var result = Convert.ToBase64String(Encoding.UTF8.GetBytes(json));
            LogInfo("KRPT export completed.");
            return result;
        }

        public async Task<byte[]> ImportKrptAsync(string krptPayload)
        {
            LogInfo("Starting KRPT import process.");
            byte[] jsonBytes = Convert.FromBase64String(krptPayload);
            var json = Encoding.UTF8.GetString(jsonBytes);
            var doc = JsonDocument.Parse(json);
            var payloadB64 = doc.RootElement.GetProperty("Payload").GetString();
            var compressed = Convert.FromBase64String(payloadB64);
            var data = await DecompressAsync(compressed);
            LogInfo("KRPT import completed.");
            return data;
        }

        private static async Task<byte[]> CompressAsync(byte[] input)
        {
            using var ms = new MemoryStream();
            using var gzip = new GZipStream(ms, CompressionLevel.Optimal, true);
            await gzip.WriteAsync(input, 0, input.Length);
            gzip.Close();
            return ms.ToArray();
        }

        private static async Task<byte[]> DecompressAsync(byte[] input)
        {
            using var ms = new MemoryStream(input);
            using var gzip = new GZipStream(ms, CompressionMode.Decompress);
            using var outMs = new MemoryStream();
            await gzip.CopyToAsync(outMs);
            return outMs.ToArray();
        }
    }
}
