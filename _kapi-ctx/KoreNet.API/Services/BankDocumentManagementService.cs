using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public sealed class BankDocumentManagementService : IBankDocumentManagementService
    {
        private static readonly Dictionary<string, string> DocSubfolder = new(StringComparer.OrdinalIgnoreCase)
        {
            ["pay_pack"]       = "Pay Packs",
            ["final_pack"]     = "Pay Packs",
            ["deposit_slip"]   = "Pay Packs",
            ["swift"]          = "Correspondence",
            ["mt103"]          = "Correspondence",
            ["mt199"]          = "Correspondence",
            ["letter"]         = "Correspondence",
            ["settlement"]     = "Settlement",
            ["reconciliation"] = "Settlement",
            ["sitrep"]         = "Settlement",
            ["exception"]      = "Settlement",
            ["vault"]          = "Vault Documents",
            ["pof"]            = "Vault Documents",
            ["custody"]        = "Vault Documents",
            ["lick"]           = "Vault Documents",
            ["kip"]            = "KIP Reports",
            ["kyc"]            = "KIP Reports",
            ["aml"]            = "KIP Reports",
            ["transaction"]    = "Transactions",
            ["fx"]             = "Transactions",
            ["crypto"]         = "Transactions",
            ["statement"]      = "Statements",
            ["nostro"]         = "Statements",
            ["compliance"]     = "Compliance",
            ["audit"]          = "Compliance",
            ["regulatory"]     = "Compliance",
        };

        private readonly ISharePointDocumentService _sp;
        private readonly ILogger<BankDocumentManagementService> _logger;
        private readonly IReadOnlyList<BankDocumentSite> _banks;
        private readonly Dictionary<string, BankDocumentSite> _byKey;
        private readonly Dictionary<string, BankDocumentSite> _bySwift;

        public BankDocumentManagementService(
            ISharePointDocumentService sp,
            ILogger<BankDocumentManagementService> logger)
        {
            _sp     = sp;
            _logger = logger;
            _banks  = LoadManifest();
            _byKey  = _banks.ToDictionary(b => b.Key,   StringComparer.OrdinalIgnoreCase);
            _bySwift= _banks.ToDictionary(b => b.Swift, StringComparer.OrdinalIgnoreCase);
        }

        public async Task<SharePointUploadResult> UploadForBankAsync(
            byte[] content, string filename, string docType,
            string? bankKey = null, string? bankSwift = null,
            string? correlationId = null, CancellationToken ct = default)
        {
            var site    = Resolve(bankKey, bankSwift);
            var sub     = DocSubfolder.TryGetValue(docType.ToLowerInvariant().Replace("-", "_"), out var s) ? s : "Pay Packs";
            var folder  = site != null ? $"{site.SpFolder}/{sub}" : null;

            if (site != null)
                _logger.LogInformation("BankDocSP: {Bank} {Folder}", site.DisplayName, folder);
            else
                _logger.LogWarning("BankDocSP: bank not found (key={Key} swift={Swift}) — generic folder", bankKey, bankSwift);

            return await _sp.UploadBytesAsync(content, docType, filename, folder, correlationId, ct);
        }

        public string? GetBankSpUrl(string? bankKey = null, string? bankSwift = null)
            => Resolve(bankKey, bankSwift)?.SpUrl;

        public IReadOnlyList<BankDocumentSite> ListBanks() => _banks;

        private BankDocumentSite? Resolve(string? key, string? swift)
        {
            if (key   != null && _byKey.TryGetValue(key,   out var b1)) return b1;
            if (swift != null && _bySwift.TryGetValue(swift, out var b2)) return b2;
            return null;
        }

        private static IReadOnlyList<BankDocumentSite> LoadManifest()
        {
            var path = Path.Combine(AppContext.BaseDirectory, "bank_sp_manifest.json");
            if (!File.Exists(path))
                path = Path.Combine(AppDomain.CurrentDomain.BaseDirectory,
                    "..", "..", "..", "..", "korenet_infrastructure", "services", "bank_sp_manifest.json");
            if (!File.Exists(path)) return Array.Empty<BankDocumentSite>();

            using var doc = JsonDocument.Parse(File.ReadAllText(path));
            var list = new List<BankDocumentSite>();
            foreach (var b in doc.RootElement.GetProperty("banks").EnumerateArray())
            {
                var subs = b.TryGetProperty("subfolders", out var sf)
                    ? sf.EnumerateArray().Select(x => x.GetString()!).ToArray()
                    : Array.Empty<string>();
                list.Add(new BankDocumentSite(
                    Key:         b.GetProperty("key").GetString()!,
                    DisplayName: b.GetProperty("display").GetString()!,
                    BankName:    b.GetProperty("bankName").GetString()!,
                    Swift:       b.GetProperty("swift").GetString()!,
                    Region:      b.GetProperty("region").GetString()!,
                    Currency:    b.TryGetProperty("currency", out var cur) ? cur.GetString()! : "",
                    SpFolder:    b.GetProperty("spFolder").GetString()!,
                    SpUrl:       b.GetProperty("spUrl").GetString()!,
                    Subfolders:  subs
                ));
            }
            return list;
        }
    }
}
