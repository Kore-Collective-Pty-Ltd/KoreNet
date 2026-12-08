using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Options;
using Stp.Module.Adapters;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module.Fleet;

/// <summary>
/// Fleet endpoint configuration. Every URL may be overridden per environment;
/// the in-cluster service DNS names are the defaults. Nothing here is a stub:
/// each binding points at a live KoreNet service with a real contract.
/// </summary>
public sealed class FleetOptions
{
    public string MessagingRailAdaptersUrl { get; set; } = "http://messagingrail-adapters.korenet.svc.cluster.local";
    public string KoreIso20022Url { get; set; } = "http://koreiso20022.korenet.svc.cluster.local:8080";
    public string KoreSwiftNetUrl { get; set; } = "http://koreswiftnet.korenet.svc.cluster.local:8080";
    public string KoreChainSettlementUrl { get; set; } = "http://korechain-settlement.korenet.svc.cluster.local";
    public string KoreBankLedgerUrl { get; set; } = "http://korenet-ledger.korenet.svc.cluster.local";
    public string KoreIdUrl { get; set; } = "http://korenet-akskoreneet-koreid.korenet.svc.cluster.local:8080";
    /// <summary>Ledger id in korebank-ledger that holds Kore house/funding accounts.</summary>
    public string LedgerId { get; set; } = "kore";
    /// <summary>Settlement-in-transit suspense account used for double-entry earmarks.</summary>
    public string SettlementInTransitAccountId { get; set; } = "settlement-in-transit";
    /// <summary>ISO20022 upstream rail key inside the messaging-rail gateway (schema-built pacs.008 egress).</summary>
    public string Iso20022RailKey { get; set; } = "SEPA";
    /// <summary>EFT upstream rail key (PASA — South African EFT clearing).</summary>
    public string EftRailKey { get; set; } = "PASA";
    /// <summary>SAMOS RTGS upstream rail key.</summary>
    public string SamosRailKey { get; set; } = "RTGS";
    public int HttpTimeoutSeconds { get; set; } = 30;
}

internal static class FleetJson
{
    public static readonly JsonSerializerOptions Opts = new()
    {
        PropertyNameCaseInsensitive = true,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };
}

/// <summary>
/// Shared HTTP plumbing for fleet calls. Transport failure NEVER fabricates
/// a business outcome — the caller maps it to Unknown (RECONCILING) or a
/// fail-closed validation failure, exactly per spec.
/// </summary>
public sealed class FleetHttp
{
    private readonly IHttpClientFactory _factory;

    public FleetHttp(IHttpClientFactory factory) => _factory = factory;

    public HttpClient Create() => _factory.CreateClient("fleet");

    public static void AddCorrelationHeaders(HttpRequestMessage req, CanonicalTransfer t, string? idempotencyKey = null)
    {
        req.Headers.TryAddWithoutValidation("x-correlation-id", t.CorrelationId);
        req.Headers.TryAddWithoutValidation("x-idempotency-key", idempotencyKey ?? t.IdempotencyKey);
    }
}

// ═══════════════════════════════════════════════════════════════════════════
// HOST INTEGRATIONS — real services, fail-closed
// ═══════════════════════════════════════════════════════════════════════════

/// <summary>
/// Beneficiary registry backed by the real KoreID platform. A beneficiary is
/// verified only when the identity resolves in koreid. Destination approval:
/// bank accounts must pass the real ISO20022 IBAN/BIC validators on the ledger
/// service; DLT wallets must be allowlisted on the real KoreChain asset.
/// Nothing is assumed — unverifiable means unapproved.
/// </summary>
public sealed class FleetBeneficiaryRegistry : IBeneficiaryRegistry
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetBeneficiaryRegistry> _log;

    public FleetBeneficiaryRegistry(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetBeneficiaryRegistry> log)
    { _http = http; _opt = opt.Value; _log = log; }

    public async Task<LegalBeneficiary?> ResolveVerifiedAsync(string koreId, string beneficiaryId, CancellationToken ct)
    {
        try
        {
            var client = _http.Create();
            // The beneficiary identity aggregate in koreid is keyed by beneficiary id.
            var resp = await client.GetAsync($"{_opt.KoreIdUrl}/api/v1/identities/{Uri.EscapeDataString(beneficiaryId)}", ct);
            if (resp.StatusCode == System.Net.HttpStatusCode.NotFound) return null;
            if (!resp.IsSuccessStatusCode)
            {
                _log.LogWarning("koreid identity resolution HTTP {Status} for {Beneficiary}", (int)resp.StatusCode, beneficiaryId);
                return null; // fail-closed: cannot verify → unresolvable
            }
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            var name = doc.TryGetProperty("displayName", out var dn) ? dn.GetString()
                     : doc.TryGetProperty("display_name", out var dn2) ? dn2.GetString() : null;
            var kyc = doc.TryGetProperty("kycStatus", out var ks) ? ks.GetString()
                    : doc.TryGetProperty("kyc_status", out var ks2) ? ks2.GetString() : null;
            if (string.IsNullOrWhiteSpace(name)) return null;
            // Identity must be real and KYC-verified (when the platform reports a status).
            if (!string.IsNullOrWhiteSpace(kyc) && !kyc.Equals("verified", StringComparison.OrdinalIgnoreCase))
                return null;
            return new LegalBeneficiary
            {
                BeneficiaryId = beneficiaryId,
                LegalName = name,
                KoreId = doc.TryGetProperty("koreId", out var kid) ? kid.GetString() : koreId
            };
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            _log.LogWarning(ex, "koreid unreachable — beneficiary unresolvable (fail-closed)");
            return null;
        }
    }

    public async Task<bool> IsApprovedDestinationAsync(string beneficiaryId, ApprovedDestination destination, CancellationToken ct)
    {
        try
        {
            if (destination.Kind == ApprovedDestination.Kinds.DltWallet)
            {
                // Real DLT destination control: the wallet must be allowlisted on the
                // KoreChain settlement asset — the same control the chain enforces at transfer time.
                var client = _http.Create();
                var asset = string.IsNullOrWhiteSpace(destination.DltAsset) ? "KORE" : destination.DltAsset!;
                var resp = await client.GetAsync($"{_opt.KoreChainSettlementUrl}/api/v1/assets/{Uri.EscapeDataString(asset)}", ct);
                if (!resp.IsSuccessStatusCode) return false;
                var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
                var assetDoc = doc.TryGetProperty("asset", out var a) ? a : doc;
                if (assetDoc.TryGetProperty("allowlist", out var list) && list.ValueKind == JsonValueKind.Object)
                {
                    foreach (var prop in list.EnumerateObject())
                        if (prop.Name.Equals(destination.Address, StringComparison.OrdinalIgnoreCase)
                            && prop.Value.ValueKind == JsonValueKind.True)
                            return true;
                }
                return false;
            }

            // Bank destination: real ISO20022 format validation of account + bank identifiers.
            var ledger = _http.Create();
            var account = destination.Address;
            var ibanCheck = await ledger.PostAsJsonAsync(
                $"{_opt.KoreBankLedgerUrl}/api/v1/iso20022/validate-iban", new { iban = account }, ct);
            if (!ibanCheck.IsSuccessStatusCode) return false;
            var ibanDoc = await ibanCheck.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            var ibanValid = ibanDoc.TryGetProperty("valid", out var v) && v.GetBoolean();
            if (!ibanValid) return false;

            if (destination.BankIdentifiers.TryGetValue("bic", out var bic) && !string.IsNullOrWhiteSpace(bic))
            {
                var bicCheck = await ledger.PostAsJsonAsync(
                    $"{_opt.KoreBankLedgerUrl}/api/v1/iso20022/validate-bic", new { bic }, ct);
                if (!bicCheck.IsSuccessStatusCode) return false;
                var bicDoc = await bicCheck.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
                if (!(bicDoc.TryGetProperty("valid", out var bv) && bv.GetBoolean())) return false;
            }
            return true;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            _log.LogWarning(ex, "destination validation services unreachable — unapproved (fail-closed)");
            return false;
        }
    }
}

/// <summary>
/// Funds service backed by the real korebank-ledger. Availability is read from
/// the funding account balance. Earmarking is a REAL double-entry journal on
/// the ledger: debit the funding account, credit settlement-in-transit,
/// journal id = STP-{paymentId} so retries are idempotent server-side.
/// </summary>
public sealed class LedgerFundsService : IFundsService
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<LedgerFundsService> _log;

    public LedgerFundsService(FleetHttp http, IOptions<FleetOptions> opt, ILogger<LedgerFundsService> log)
    { _http = http; _opt = opt.Value; _log = log; }

    private async Task<decimal?> BalanceAsync(FundingSource source, CancellationToken ct)
    {
        try
        {
            var client = _http.Create();
            var url = $"{_opt.KoreBankLedgerUrl}/api/v1/ledgers/{Uri.EscapeDataString(_opt.LedgerId)}/accounts/{Uri.EscapeDataString(source.SourceAccountId)}/balance";
            var resp = await client.GetAsync(url, ct);
            if (!resp.IsSuccessStatusCode) return null;
            var doc = await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            if (doc.TryGetProperty("balance", out var bal))
            {
                if (bal.TryGetProperty("amount", out var a) && a.TryGetDecimal(out var d)) return d;
                if (bal.TryGetProperty("value", out var v) && v.TryGetDecimal(out var d2)) return d2;
            }
            return null;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            _log.LogWarning(ex, "ledger balance unreachable (fail-closed)");
            return null;
        }
    }

    public async Task<decimal> GetAvailableAsync(FundingSource source, string currency, CancellationToken ct)
        => await BalanceAsync(source, ct) ?? 0m; // unknown balance means zero availability — never assumed funded

    public async Task<bool> TryEarmarkAsync(string paymentId, FundingSource source, decimal amount, string currency, CancellationToken ct)
    {
        // Balance gate first — insufficient funds is a deterministic business rejection.
        var available = await BalanceAsync(source, ct);
        if (available is null || available < amount) return false;
        try
        {
            var client = _http.Create();
            var req = new
            {
                ledger_id = _opt.LedgerId,
                journal_id = $"STP-{paymentId}",   // server-side idempotency key
                currency,
                narrative = $"STP earmark for payment {paymentId}",
                legs = new[]
                {
                    new { account_id = source.SourceAccountId, direction = "debit", amount },
                    new { account_id = _opt.SettlementInTransitAccountId, direction = "credit", amount }
                }
            };
            var msg = new HttpRequestMessage(HttpMethod.Post, $"{_opt.KoreBankLedgerUrl}/api/v1/ledgers/journals")
            { Content = JsonContent.Create(req) };
            msg.Headers.TryAddWithoutValidation("x-correlation-id", paymentId);
            var resp = await client.SendAsync(msg, ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            _log.LogWarning(ex, "ledger earmark unreachable (fail-closed)");
            return false;
        }
    }
}

/// <summary>
/// Compliance screener backed by the real KoreID watchlist screening platform
/// (sanctions/PEP fuzzy screening). A suspend or review disposition is a
/// deterministic compliance exception — never a manual hold. Screening service
/// unreachable means the transfer cannot be cleared — fail-closed refusal.
/// </summary>
public sealed class FleetComplianceScreener : IComplianceScreener
{
    private readonly FleetHttp _http;
    private readonly FleetOptions _opt;
    private readonly ILogger<FleetComplianceScreener> _log;

    public FleetComplianceScreener(FleetHttp http, IOptions<FleetOptions> opt, ILogger<FleetComplianceScreener> log)
    { _http = http; _opt = opt.Value; _log = log; }

    public async Task<ComplianceDecision> ScreenAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        try
        {
            var client = _http.Create();
            async Task<JsonElement?> ScreenAsync(string name)
            {
                var resp = await client.PostAsJsonAsync($"{_opt.KoreIdUrl}/api/v1/screening/watchlist", new { name }, ct);
                if (!resp.IsSuccessStatusCode) return null;
                return await resp.Content.ReadFromJsonAsync<JsonElement>(FleetJson.Opts, ct);
            }

            var ben = await ScreenAsync(transfer.Beneficiary.LegalName);
            if (ben is null) return ComplianceDecision.Refuse("compliance screening unavailable — screening is mandatory (fail-closed)");
            var disposition = ben.Value.TryGetProperty("disposition", out var d) ? d.GetString() : "suspend";
            if (disposition is "suspend" or "review")
            {
                var matches = ben.Value.TryGetProperty("matches", out var m) ? m.ToString() : "";
                return ComplianceDecision.Refuse($"watchlist {disposition}: beneficiary '{transfer.Beneficiary.LegalName}' {matches}");
            }
            return ComplianceDecision.Allow;
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            _log.LogWarning(ex, "watchlist screening unreachable — refusing (fail-closed)");
            return ComplianceDecision.Refuse("compliance screening unreachable — screening is mandatory (fail-closed)");
        }
    }
}
