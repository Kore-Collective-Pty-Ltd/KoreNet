using System;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Azure.Storage.Blobs;
using KoreNet.API.Models;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services.Idempotency
{
    public class BlobBackupIdempotencyStore : ISettlementIdempotencyStore
    {
        private readonly ISettlementIdempotencyStore _primary;
        private readonly BlobContainerClient _container;

        public BlobBackupIdempotencyStore(IConfiguration config, ISettlementIdempotencyStore primary)
        {
            _primary = primary;
            var cs = config["Idempotency:Blob:ConnectionString"];
            var container = config["Idempotency:Blob:Container"] ?? "idempotency-backup";
            _container = new BlobContainerClient(cs, container);
            _container.CreateIfNotExists();
        }

        public async Task<(bool exists, OrchestrationResult? result)> TryGetAsync(string scope, string key)
        {
            var (exists, result) = await _primary.TryGetAsync(scope, key);
            if (exists) return (exists, result);
            try
            {
                var blob = _container.GetBlobClient($"{scope}/{key}.json");
                if (await blob.ExistsAsync())
                {
                    var dl = await blob.DownloadContentAsync();
                    var obj = JsonSerializer.Deserialize<OrchestrationResult>(dl.Value.Content.ToString());
                    if (obj != null) return (true, obj);
                }
            }
            catch { }
            return (false, null);
        }

        public async Task SetAsync(string scope, string key, OrchestrationResult result, TimeSpan ttl)
        {
            await _primary.SetAsync(scope, key, result, ttl);
            try
            {
                var blob = _container.GetBlobClient($"{scope}/{key}.json");
                var json = JsonSerializer.Serialize(result);
                await blob.UploadAsync(new BinaryData(Encoding.UTF8.GetBytes(json)), overwrite: true);
            }
            catch { }
        }
    }
}
