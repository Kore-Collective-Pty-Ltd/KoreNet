using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Core;
using Azure.Identity;
using KoreNet.API.Services.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Uploads KoreNet documents to SharePoint (docs.korenet.cloud).
    /// Auth: DefaultAzureCredential (Workload Identity in-cluster; az CLI in dev).
    /// </summary>
    public sealed class SharePointDocumentService : ISharePointDocumentService
    {
        private const string SiteId   = "4one7.sharepoint.com,e7b55207-7058-4a80-82de-df7e9f282616,086f00bc-5850-468a-8203-60b5ae4ef12e";
        private const string DriveId  = "b!B1K151hwgEqC3t9-nygmFrwAbwhQWIpGggNgta5O8S7_jxULDnAuTK8x1sA9QtDX";
        private const string GraphBase = "https://graph.microsoft.com/v1.0";

        private static readonly Dictionary<string, string> FolderMap = new(StringComparer.OrdinalIgnoreCase)
        {
            ["pay_pack"]       = "01 - Payment Packs/Approved",
            ["final_pack"]     = "01 - Payment Packs/Approved",
            ["swift"]          = "01 - Payment Packs/SWIFT Messages",
            ["deposit_slip"]   = "01 - Payment Packs/Deposit Slips",
            ["settlement"]     = "02 - Settlement Records/Daily SITREPs",
            ["reconciliation"] = "02 - Settlement Records/Reconciliation",
            ["exception"]      = "02 - Settlement Records/Exceptions",
            ["sitrep"]         = "02 - Settlement Records/Daily SITREPs",
            ["vault"]          = "03 - Vault Documents/Active",
            ["pof"]            = "03 - Vault Documents/Active",
            ["custody"]        = "03 - Vault Documents/Custody Manifests",
            ["lick"]           = "03 - Vault Documents/LICK Anchors",
            ["kip"]            = "04 - KIP Reports/Approved",
            ["kyc"]            = "04 - KIP Reports/Approved",
            ["ncd"]            = "05 - NCD Documents/Certificates",
            ["trade"]          = "05 - NCD Documents/Trade Documents",
            ["compliance"]     = "06 - Legal & Compliance/Regulatory Filings",
            ["audit"]          = "06 - Legal & Compliance/Audit Trails",
            ["contract"]       = "06 - Legal & Compliance/Contracts",
            ["pci"]            = "06 - Legal & Compliance/PCI-DSS",
            ["runbook"]        = "07 - Operations/Runbooks",
            ["deployment"]     = "07 - Operations/Deployment Artifacts",
            ["incident"]       = "07 - Operations/Incident Reports",
            ["build"]          = "07 - Operations/Build Logs",
            ["onboarding"]     = "08 - Client Documents/Onboarding",
            ["statement"]      = "08 - Client Documents/Statements",
            ["treasury"]       = "09 - Treasury/Positions",
            ["fx"]             = "09 - Treasury/FX Records",
            ["nostro"]         = "09 - Treasury/Nostro Reports",
            ["esim"]           = "10 - eSIM & IoT/Provisioning",
            ["iot"]            = "10 - eSIM & IoT/Device Manifests",
            ["billing"]        = "10 - eSIM & IoT/Billing Records",
            ["transaction"]    = "11 - Transactions/Payment Execution",
            ["crypto"]         = "11 - Transactions/Crypto",
            ["approval"]       = "11 - Transactions/Approvals",
        };

        private readonly ILogger<SharePointDocumentService> _logger;
        private readonly IHttpClientFactory _http;
        private readonly TokenCredential _credential;
        private AccessToken _cachedToken;

        public SharePointDocumentService(
            ILogger<SharePointDocumentService> logger,
            IHttpClientFactory http)
        {
            _logger     = logger;
            _http       = http;
            _credential = global::Common.Fabric.Security.AzureCredentialFactory.Create();
        }

        public string ResolveFolder(string docType)
        {
            var key = docType.ToLowerInvariant().Replace("-", "_").Replace(" ", "_");
            return FolderMap.TryGetValue(key, out var folder) ? folder : "99 - Archive/Legacy Local";
        }

        public async Task<SharePointUploadResult> UploadFileAsync(
            string filePath, string docType,
            string? spFolder = null, string? remoteFilename = null,
            string? correlationId = null, CancellationToken ct = default)
        {
            var bytes    = await File.ReadAllBytesAsync(filePath, ct);
            var filename = remoteFilename ?? Path.GetFileName(filePath);
            return await UploadBytesAsync(bytes, docType, filename, spFolder, correlationId, ct);
        }

        public async Task<SharePointUploadResult> UploadBytesAsync(
            byte[] content, string docType, string filename,
            string? spFolder = null, string? correlationId = null, CancellationToken ct = default)
        {
            var folder = spFolder ?? ResolveFolder(docType);
            var cid    = correlationId ?? Guid.NewGuid().ToString();
            var enc    = Uri.EscapeDataString(folder).Replace("%2F", "/");
            var url    = $"{GraphBase}/drives/{DriveId}/root:/{enc}/{Uri.EscapeDataString(filename)}:/content";

            for (int attempt = 0; attempt < 2; attempt++)
            {
                try
                {
                    var token = await GetTokenAsync(ct);
                    var client = _http.CreateClient();
                    using var req = new HttpRequestMessage(HttpMethod.Put, url);
                    req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
                    req.Content = new ByteArrayContent(content);
                    req.Content.Headers.ContentType = new MediaTypeHeaderValue("application/octet-stream");

                    var resp = await client.SendAsync(req, ct);
                    if (resp.StatusCode == System.Net.HttpStatusCode.Unauthorized && attempt == 0)
                    {
                        _cachedToken = default;
                        continue;
                    }
                    resp.EnsureSuccessStatusCode();

                    var json    = await resp.Content.ReadAsStringAsync(ct);
                    using var doc = JsonDocument.Parse(json);
                    var spUrl   = doc.RootElement.TryGetProperty("webUrl", out var wu) ? wu.GetString() ?? "" : "";
                    var itemId  = doc.RootElement.TryGetProperty("id",     out var id) ? id.GetString() ?? "" : "";

                    _logger.LogInformation(
                        "{{\"event\":\"SharePointUpload\",\"correlationId\":\"{Cid}\",\"severity\":\"INFO\"," +
                        "\"source\":\"SharePointDocumentService\",\"timestamp\":\"{Ts}\"," +
                        "\"file\":\"{File}\",\"folder\":\"{Folder}\",\"bytes\":{Bytes},\"spUrl\":\"{SpUrl}\"}}",
                        cid, DateTimeOffset.UtcNow, filename, folder, content.Length, spUrl);

                    return new SharePointUploadResult(
                        Success:       true,
                        SpUrl:         spUrl,
                        SpItemId:      itemId,
                        Folder:        folder,
                        Filename:      filename,
                        Bytes:         content.Length,
                        CorrelationId: cid,
                        UploadedAt:    DateTimeOffset.UtcNow);
                }
                catch (Exception ex) when (attempt == 0)
                {
                    _logger.LogWarning(ex, "SharePoint upload attempt 1 failed, retrying after token refresh");
                    _cachedToken = default;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex,
                        "{{\"event\":\"SharePointUploadFailed\",\"correlationId\":\"{Cid}\",\"severity\":\"HIGH\"," +
                        "\"source\":\"SharePointDocumentService\",\"file\":\"{File}\"}}",
                        cid, filename);
                    throw;
                }
            }

            return new SharePointUploadResult(false, "", "", folder, filename, content.Length, cid, DateTimeOffset.UtcNow);
        }

        private async ValueTask<string> GetTokenAsync(CancellationToken ct)
        {
            if (_cachedToken.ExpiresOn > DateTimeOffset.UtcNow.AddMinutes(5))
                return _cachedToken.Token;
            _cachedToken = await _credential.GetTokenAsync(
                new TokenRequestContext(["https://graph.microsoft.com/.default"]), ct);
            return _cachedToken.Token;
        }
    }
}
