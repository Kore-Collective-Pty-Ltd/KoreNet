using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services.Interfaces
{
    public record SharePointUploadResult(
        bool Success,
        string SpUrl,
        string SpItemId,
        string Folder,
        string Filename,
        long Bytes,
        string CorrelationId,
        DateTimeOffset UploadedAt
    );

    /// <summary>
    /// Sovereign document store — all KoreNet generated documents go to
    /// SharePoint (docs.korenet.cloud / 4one7.sharepoint.com/sites/Docs).
    /// </summary>
    public interface ISharePointDocumentService
    {
        /// <summary>Upload a file from a local path.</summary>
        Task<SharePointUploadResult> UploadFileAsync(
            string filePath,
            string docType,
            string? spFolder = null,
            string? remoteFilename = null,
            string? correlationId = null,
            CancellationToken ct = default);

        /// <summary>Upload raw bytes.</summary>
        Task<SharePointUploadResult> UploadBytesAsync(
            byte[] content,
            string docType,
            string filename,
            string? spFolder = null,
            string? correlationId = null,
            CancellationToken ct = default);

        /// <summary>Resolve the SharePoint folder path for a document type.</summary>
        string ResolveFolder(string docType);
    }
}
