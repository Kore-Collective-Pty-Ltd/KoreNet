using System.IO;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IBlobStorageService
    {
        Task<string> UploadAsync(string container, string blobName, Stream content, string contentType, CancellationToken ct);
        bool IsConfigured { get; }
        string GetContainer();
    }
}
