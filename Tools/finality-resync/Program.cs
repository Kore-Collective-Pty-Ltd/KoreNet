// finality-resync — governed one-shot resync driver.
//
// Replays anchored RTN two-ACK evidence (fabric.kore_id_anchors) and canonical
// transfer state (fabric.TreasuryTransfers) through the real production
// IRtnFinalityProjectionService against the live database. Fail-closed:
//   * every projected field is read back out of the anchor/transfer rows —
//     nothing is minted;
//   * ACK_POSTING_ACCEPTED and COMPLETED transfers warrant up to
//     INTERBANK_SETTLED; DISPATCHED warrants INSTRUCTION_ACCEPTED; only an
//     ACK_BENEFICIARY_CREDITED anchor can drive the chain past NOSTRO toward
//     ECONOMICALLY_FINAL — and only when the real reconciliation and finality
//     condition checks pass inside the projection service;
//   * missing finality rows are minted at INITIATED from canonical values.
//
// Connection string resolution is the standard KoreDb chain:
// ConnectionStrings:FabricSqlDb / KORENET_SQL_CONNECTION_STRING env vars.
//
// Usage:  dotnet run --project Tools/finality-resync [--kore-id <id>]...
//   --kore-id limits the sweep to specific KoreIds (repeatable).

using Common.Fabric.Audit;
using Common.Fabric.Services;
using Fabric.Data.Data;
using KoreNet.Common.Persistence;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using PaymentFinality.Module.Entities;
using PaymentFinality.Module.Services;
using PaymentFinality.Module.Services.External;
using System.Text.Json;

var koreIdFilter = args.Where((a, i) => a == "--kore-id" && i + 1 < args.Length)
    .Select((a, i) => args[i + 1]).ToHashSet(StringComparer.OrdinalIgnoreCase);

var configuration = new ConfigurationBuilder()
    .AddEnvironmentVariables()
    .Build();

var connectionString = KoreDb.ResolveConnectionString(configuration, "FabricSqlDb")
    ?? throw new InvalidOperationException(
        "No SQL connection string. Set KORENET_SQL_CONNECTION_STRING or ConnectionStrings__FabricSqlDb.");

var services = new ServiceCollection();
services.AddLogging(b => b.AddSimpleConsole().SetMinimumLevel(LogLevel.Warning));
services.AddSingleton<IConfiguration>(configuration);
services.AddDbContext<PaymentFinalityDbContext>(o => o.UseKoreDb(connectionString, configuration));
services.AddDbContext<FabricDbContext>(o => o.UseKoreDb(connectionString, configuration));

// Real production service graph — same registrations as AddPaymentFinalityModule,
// minus Redis/ServiceBus plumbing this runner doesn't need (notification is
// constructed with a null Service Bus connection — sends are skipped).
services.AddScoped<IAuditTrail, AuditTrail>();
services.AddScoped<IEscalationService, EscalationService>();
services.AddScoped<IFinalityNotificationService>(sp =>
    new FinalityNotificationService(
        sp.GetRequiredService<ILogger<FinalityNotificationService>>(), null));
services.AddScoped<INostroBalanceService>(sp => ActivatorUtilities.CreateInstance<NostroBalanceService>(sp));
services.AddScoped<IGLBalanceService>(sp => ActivatorUtilities.CreateInstance<GLBalanceService>(sp));
services.AddScoped<ISubledgerBalanceService>(sp => ActivatorUtilities.CreateInstance<SubledgerBalanceService>(sp));
services.AddScoped<ICustomerPortalService>(sp => ActivatorUtilities.CreateInstance<CustomerPortalService>(sp));
services.AddScoped<ILegalOwnershipService>(sp => ActivatorUtilities.CreateInstance<LegalOwnershipService>(sp));
services.AddScoped<ISettlementArtifactService>(sp => ActivatorUtilities.CreateInstance<SettlementArtifactService>(sp));
services.AddScoped<ISettlementSentinelService, SettlementSentinelService>();
services.AddScoped<IPostingSentinelService, PostingSentinelService>();
services.AddScoped<IBookingClassificationService, BookingClassificationService>();
services.AddScoped<IReconciliationEngineService, ReconciliationEngineService>();
services.AddScoped<IPaymentFinalityService, PaymentFinalityService>();
services.AddScoped<IRtnFinalityProjectionService, RtnFinalityProjectionService>();

await using var provider = services.BuildServiceProvider();
await using var scope = provider.CreateAsyncScope();
var fabric = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
var finalityDb = scope.ServiceProvider.GetRequiredService<PaymentFinalityDbContext>();
var projection = scope.ServiceProvider.GetRequiredService<IRtnFinalityProjectionService>();

var ct = CancellationToken.None;
var report = new List<string>();
var transitionsAll = new List<string>();
int walked = 0, blocked = 0, skipped = 0;

Console.WriteLine("=== finality-resync ===");
Console.WriteLine($"filter: {(koreIdFilter.Count == 0 ? "<all>" : string.Join(", ", koreIdFilter))}");

// ── Sweep 1: anchored RTN evidence ──────────────────────────────────────────
var ackTypes = new[] { "ACK_POSTING_ACCEPTED", "ACK_BENEFICIARY_CREDITED" };
var anchors = await fabric.KoreIdAnchors.AsNoTracking()
    .Where(a => a.AnchorStatus == "ACTIVE" && ackTypes.Contains(a.AnchorType))
    .OrderBy(a => a.CreatedAt)
    .ToListAsync(ct);
if (koreIdFilter.Count > 0)
    anchors = anchors.Where(a => koreIdFilter.Contains(a.KoreId)).ToList();

// Strongest evidence per KoreId: credit > posting; earliest wins within a class.
var strongest = new Dictionary<string, (bool credit, string? uetr, string? sref, string? stxn,
    decimal? amt, string? ccy, string? meta, DateTime at)>(StringComparer.OrdinalIgnoreCase);
foreach (var a in anchors)
{
    if (string.IsNullOrWhiteSpace(a.KoreId)) continue;
    var key = a.KoreId.Trim();
    var credit = a.AnchorType == "ACK_BENEFICIARY_CREDITED";
    if (!strongest.TryGetValue(key, out var cur)
        || (credit && !cur.credit)
        || (credit == cur.credit && a.CreatedAt < cur.at))
        strongest[key] = (credit, a.Uetr, a.SettlementReference, a.SourceTransactionId,
            a.Amount, a.Currency, a.Metadata, a.CreatedAt);
}

var anchorKoreIds = strongest.Keys.ToList();
var anchorStates = await finalityDb.PaymentFinalities.AsNoTracking()
    .Where(p => anchorKoreIds.Contains(p.KoreId))
    .Select(p => new { p.KoreId, p.CurrentState }).ToListAsync(ct);
var anchorStateByKoreId = anchorStates.ToDictionary(s => s.KoreId, s => s.CurrentState,
    StringComparer.OrdinalIgnoreCase);

foreach (var (koreId, a) in strongest)
{
    var warranted = a.credit ? 8 : 2; // ECONOMICALLY_FINAL : INTERBANK_SETTLED
    var cur = anchorStateByKoreId.TryGetValue(koreId, out var st) ? st : null;
    if (Rank(cur) >= warranted) { skipped++; continue; }

    var meta = ParseMeta(a.meta);
    var input = new RtnFinalityProjectionInput
    {
        KoreId = koreId,
        Uetr = a.uetr,
        InstructionId = a.stxn,
        TransferId = a.sref,
        ProviderReference = meta.ar ?? meta.br,
        UpstreamDigest = meta.ud,
        BankCode = meta.bank,
        NodeId = meta.node,
        Amount = a.amt,
        Currency = a.ccy,
        RtnClass = a.credit ? "CREDIT_EVIDENCE" : "POSTING_ACCEPTED",
        CorrelationId = $"anchor-resync-{koreId}",
        ObservedAt = a.at
    };

    try
    {
        var r = a.credit
            ? await projection.ProjectBeneficiaryCreditAsync(input, ct)
            : await projection.ProjectPostingAcceptanceAsync(input, ct);
        RecordResult(r, koreId, "anchor:" + a.credit);
    }
    catch (Exception ex)
    {
        blocked++;
        report.Add($"{koreId} [anchor:{a.credit}] ERROR: {ex.Message.Split('\n')[0]}");
    }
}

// ── Sweep 2: canonical transfer state outrunning finality rows ──────────────
var transfers = await fabric.TreasuryTransfers.AsNoTracking()
    .Where(t => t.Status == "COMPLETED" || t.Status == "DISPATCHED" || t.Status == "PENDING")
    .OrderBy(t => t.CreatedAt)
    .ToListAsync(ct);
if (koreIdFilter.Count > 0)
    transfers = transfers
        .Where(t => koreIdFilter.Contains(TransferKoreId(t)) || koreIdFilter.Contains(t.TransferId))
        .ToList();

var tKoreIds = transfers.Select(TransferKoreId).ToList();
var tUetrs = transfers.Select(t => ParseGuid(t.Uetr)).Where(g => g.HasValue)
    .Select(g => (Guid?)g!.Value).ToList();
var tStates = await finalityDb.PaymentFinalities.AsNoTracking()
    .Where(p => tKoreIds.Contains(p.KoreId) || tUetrs.Contains(p.UETR))
    .Select(p => new { p.KoreId, p.UETR, p.CurrentState }).ToListAsync(ct);
var byUetr = tStates.Where(s => s.UETR.HasValue)
    .GroupBy(s => s.UETR!.Value).ToDictionary(g => g.Key, g => g.First().CurrentState);
var byKore = tStates.GroupBy(s => s.KoreId).ToDictionary(g => g.Key, g => g.First().CurrentState);

foreach (var t in transfers)
{
    var warranted = t.Status == "COMPLETED" ? 2
        : t.Status == "DISPATCHED" ? 1 : 0; // PENDING: mint-only
    var uetr = ParseGuid(t.Uetr);
    var koreId = TransferKoreId(t);
    string? cur = null;
    if (uetr.HasValue && byUetr.TryGetValue(uetr.Value, out var bu)) cur = bu;
    else if (byKore.TryGetValue(koreId, out var bk)) cur = bk;
    if (Rank(cur) >= warranted && cur is not null) { skipped++; continue; }

    var dest = ParseDestination(t.DestinationDetails);
    var input = new RtnFinalityProjectionInput
    {
        KoreId = koreId,
        Uetr = t.Uetr,
        InstructionId = t.TransferId,
        TransferId = t.TransferId,
        ProviderReference = t.ProviderReference,
        BankCode = t.Provider,
        NodeId = "provider-status",
        Amount = t.Amount,
        Currency = t.Currency,
        RtnClass = t.Status == "COMPLETED" ? "PROVIDER_STATUS_COMPLETED" : "PROVIDER_STATUS_DISPATCHED",
        CorrelationId = $"transfer-resync-{t.TransferId}",
        ObservedAt = t.CompletedAt ?? t.CreatedAt,
        Rail = ReadJson(t.Metadata, "rail"),
        SourceVaultId = t.FromVaultId,
        SenderInstitution = "KORENET",
        ReceiverInstitution = dest.bic ?? t.Provider,
        BeneficiaryName = dest.name,
        BeneficiaryAccount = dest.account
    };

    try
    {
        var r = t.Status == "COMPLETED"
            ? await projection.ProjectPostingAcceptanceAsync(input, ct)
            : t.Status == "DISPATCHED"
                ? await projection.ProjectInstructionAcceptedAsync(input, ct)
                : await projection.EnsureTrackedAsync(input, ct);
        RecordResult(r, koreId, "transfer:" + t.Status);
    }
    catch (Exception ex)
    {
        blocked++;
        report.Add($"{koreId} [transfer:{t.Status}] ERROR: {ex.Message.Split('\n')[0]}");
    }
}

// ── Sweep 3: internal settlement-ledger rows outrunning finality ─────────────
// settlement_transactions is the Universal Settlement canonical record — a
// SETTLED row is internal settlement truth, warranted to INTERBANK_SETTLED and
// labeled INTERNAL_SETTLEMENT_RECORD. Scoped to material amounts (>=50M) and
// the named Ibutho legs so the granular escrow-settle swarm doesn't flood the
// state machine.
// Owner directive 2026-10-13: ACE Global payments are held back for round 2 —
// exclude ACE-identified rows (prefix/dash-delimited match to avoid hex-GUID
// false positives like 'fbface82…').
var settles = await fabric.SettlementTransactions.AsNoTracking()
    .Where(s => s.Status == "SETTLED"
        && !s.PaymentId.StartsWith("ACE") && !s.PaymentId.Contains("-ACE-")
        && (s.SettlementReference == null || !s.SettlementReference.StartsWith("ACE"))
        && (s.CustomerName == null || !s.CustomerName.Contains("ACE Global"))
        && (s.Amount >= 50000000m
            || s.PaymentId.Contains("IBUTHO")
            || (s.SettlementReference != null && s.SettlementReference.Contains("IBUTHO"))
            || (s.CustomerName != null && s.CustomerName.Contains("butho"))))
    .OrderBy(s => s.CreatedAt)
    .ToListAsync(ct);
if (koreIdFilter.Count > 0)
    settles = settles.Where(s => koreIdFilter.Contains(s.PaymentId)).ToList();

var sKoreIds = settles.Select(s => s.PaymentId).ToList();
var sUetrs = settles.Select(s => ParseGuid(s.Uetr)).Where(g => g.HasValue)
    .Select(g => (Guid?)g!.Value).ToList();
var sStates = await finalityDb.PaymentFinalities.AsNoTracking()
    .Where(p => sKoreIds.Contains(p.KoreId) || sUetrs.Contains(p.UETR))
    .Select(p => new { p.KoreId, p.UETR, p.CurrentState }).ToListAsync(ct);
var sByUetr = sStates.Where(s => s.UETR.HasValue)
    .GroupBy(s => s.UETR!.Value).ToDictionary(g => g.Key, g => g.First().CurrentState);
var sByKore = sStates.GroupBy(s => s.KoreId).ToDictionary(g => g.Key, g => g.First().CurrentState);

foreach (var s in settles)
{
    var uetr = ParseGuid(s.Uetr);
    string? cur = null;
    if (uetr.HasValue && sByUetr.TryGetValue(uetr.Value, out var bu)) cur = bu;
    else if (sByKore.TryGetValue(s.PaymentId, out var bk)) cur = bk;
    if (Rank(cur) >= 2) { skipped++; continue; } // already INTERBANK_SETTLED+

    var input = new RtnFinalityProjectionInput
    {
        KoreId = s.PaymentId,
        // When uetr is NULL the real UETR often sits in settlement_reference
        // (e.g. TT-TT-EMIRATES-9B: real UETR 5e00e5e7, not a synthetic mint).
        Uetr = !string.IsNullOrWhiteSpace(s.Uetr) ? s.Uetr
            : ParseGuid(s.SettlementReference).HasValue ? s.SettlementReference : null,
        InstructionId = s.PaymentId,
        ProviderReference = s.SettlementReference,
        BankCode = s.BankSwift,
        NodeId = "settlement-ledger",
        Amount = s.Amount,
        Currency = s.Currency,
        RtnClass = "INTERNAL_SETTLEMENT_RECORD",
        CorrelationId = $"settlement-resync-{s.PaymentId}",
        ObservedAt = s.CreatedAt,
        SourceVaultId = s.VaultId,
        SenderInstitution = "KORENET",
        ReceiverInstitution = s.BankSwift,
        BeneficiaryName = s.CustomerName,
        BeneficiaryAccount = s.AccountNumber
    };

    try
    {
        var r = await projection.ProjectPostingAcceptanceAsync(input, ct);
        RecordResult(r, s.PaymentId, "settlement:SETTLED");
    }
    catch (Exception ex)
    {
        blocked++;
        report.Add($"{s.PaymentId} [settlement:SETTLED] ERROR: {ex.Message.Split('\n')[0]}");
    }
}

// ── Sweep 4: canonical payment_instructions (payments schema) ───────────────
// Genesis/Universal Settlement instructions are canonical source-of-truth.
// SETTLED instructions warrant INTERBANK_SETTLED (INTERNAL_SETTLEMENT_RECORD);
// scoped to >=50M plus Ibutho-named legs. Read via raw ADO — the payments
// schema isn't mapped on FabricDbContext.
var instructions = new List<(string id, string? uetr, string? koreId, decimal amt,
    string ccy, string? creditor, string? bic, string? xref, string? pref)>();
{
    await using var conn = fabric.Database.GetDbConnection();
    if (conn.State != System.Data.ConnectionState.Open) await conn.OpenAsync(ct);
    await using var cmd = conn.CreateCommand();
    // Owner directive 2026-10-13: ACE Global payments are held back for round 2 —
    // never project ACE rows into finality.
    cmd.CommandText = """
        SELECT instruction_id, uetr, kore_id, amount, currency, creditor_name,
               creditor_bic, external_reference, provider_reference
        FROM payments.payment_instructions
        WHERE status = 'SETTLED'
          AND status NOT LIKE 'ACE%' AND instruction_id NOT LIKE '%ACE%'
          AND creditor_name NOT LIKE '%ACE%'
          AND (amount >= 50000000 OR instruction_id LIKE '%IBUTHO%'
               OR creditor_name LIKE '%butho%')
        ORDER BY instruction_id
        """;
    await using var rd = await cmd.ExecuteReaderAsync(ct);
    while (await rd.ReadAsync(ct))
        instructions.Add((rd.GetString(0), rd.IsDBNull(1) ? null : rd.GetString(1),
            rd.IsDBNull(2) ? null : rd.GetString(2), rd.GetDecimal(3),
            rd.IsDBNull(4) ? null : rd.GetString(4) ?? "", rd.IsDBNull(5) ? null : rd.GetString(5),
            rd.IsDBNull(6) ? null : rd.GetString(6), rd.IsDBNull(7) ? null : rd.GetString(7),
            rd.IsDBNull(8) ? null : rd.GetString(8)));
}
if (koreIdFilter.Count > 0)
    instructions = instructions
        .Where(i => koreIdFilter.Contains(i.koreId ?? i.id) || koreIdFilter.Contains(i.id))
        .ToList();

foreach (var ins in instructions)
{
    var koreId = !string.IsNullOrWhiteSpace(ins.koreId) ? ins.koreId! : ins.id;
    var uetr = ParseGuid(ins.uetr);
    var cur = uetr.HasValue && byUetr.TryGetValue(uetr.Value, out var bu) ? bu
        : sByKore.TryGetValue(koreId, out var bk) ? bk : null;
    if (Rank(cur) >= 2) { skipped++; continue; }

    var input = new RtnFinalityProjectionInput
    {
        KoreId = koreId,
        Uetr = ins.uetr,
        InstructionId = ins.id,
        ProviderReference = ins.pref ?? ins.xref,
        BankCode = ins.bic,
        NodeId = "universal-settlement",
        Amount = ins.amt,
        Currency = ins.ccy,
        RtnClass = "INTERNAL_SETTLEMENT_RECORD",
        CorrelationId = $"instruction-resync-{ins.id}",
        SenderInstitution = "KORENET",
        ReceiverInstitution = ins.bic,
        BeneficiaryName = ins.creditor
    };

    try
    {
        var r = await projection.ProjectPostingAcceptanceAsync(input, ct);
        RecordResult(r, koreId, "instruction:SETTLED");
    }
    catch (Exception ex)
    {
        blocked++;
        report.Add($"{koreId} [instruction:SETTLED] ERROR: {ex.Message.Split('\n')[0]}");
    }
}

Console.WriteLine();
Console.WriteLine("=== SUMMARY ===");
Console.WriteLine($"minted/projected rows: {transitionsAll.Count} transitions across sweep");
Console.WriteLine($"already satisfied: {skipped} | blocked/no-entity: {blocked}");
foreach (var line in report) Console.WriteLine("  " + line);

void RecordResult(RtnFinalityProjectionResult r, string key, string src)
{
    if (r.Projected)
    {
        walked++;
        transitionsAll.AddRange(r.Transitions);
        report.Add($"{key} [{src}] -> {r.FinalState} ({string.Join(", ", r.Transitions)})");
    }
    else if (r.EntityFound && string.IsNullOrEmpty(r.BlockReason))
    {
        skipped++; // row already at/past the warranted state — nothing to do
    }
    else
    {
        blocked++;
        report.Add($"{key} [{src}] BLOCKED: {r.BlockReason ?? "no transition"} (state={r.FinalState ?? "none"})");
    }
}

static int Rank(string? state) => state switch
{
    "INITIATED" => 0, "INSTRUCTION_ACCEPTED" => 1, "INTERBANK_SETTLED" => 2,
    "NOSTRO_CONFIRMED" => 3, "TREASURY_BOOKED" => 4, "GL_POSTED" => 5,
    "SUBLEDGER_POSTED" => 6, "RECONCILED" => 7, "ECONOMICALLY_FINAL" => 8,
    _ => -1
};

static string TransferKoreId(Fabric.Data.Data.Models.TreasuryTransfer t) =>
    ReadJson(t.Metadata, "koreId") ?? $"KORE-US-{t.TransferId}";

static Guid? ParseGuid(string? raw)
{
    if (string.IsNullOrWhiteSpace(raw)) return null;
    var v = raw.Trim();
    if (v.StartsWith("urn:uuid:", StringComparison.OrdinalIgnoreCase)) v = v[9..];
    var hex = v.Replace("-", "");
    if (hex.Length == 32 && Guid.TryParse(hex, out var g)) return g;
    return Guid.TryParse(v, out var g2) ? g2 : null;
}

static (string? ar, string? br, string? ud, string? bank, string? node) ParseMeta(string? json)
{
    if (string.IsNullOrWhiteSpace(json)) return (null, null, null, null, null);
    try
    {
        using var d = JsonDocument.Parse(json);
        var r = d.RootElement;
        return (Get(r, "acceptanceReference"), Get(r, "bankReference"),
            Get(r, "upstreamDigest"), Get(r, "bankId"), Get(r, "nodeId"));
    }
    catch (JsonException) { return (null, null, null, null, null); }
}

static (string? name, string? account, string? bic) ParseDestination(string? json)
{
    if (string.IsNullOrWhiteSpace(json)) return (null, null, null);
    try
    {
        using var d = JsonDocument.Parse(json);
        var r = d.RootElement;
        return (Get(r, "name") ?? Get(r, "beneficiaryName"),
            Get(r, "account") ?? Get(r, "accountNumber") ?? Get(r, "iban"),
            Get(r, "bic") ?? Get(r, "swift"));
    }
    catch (JsonException) { return (null, null, null); }
}

static string? ReadJson(string? json, string name)
{
    if (string.IsNullOrWhiteSpace(json)) return null;
    try { using var d = JsonDocument.Parse(json); return Get(d.RootElement, name); }
    catch (JsonException) { return null; }
}

static string? Get(JsonElement root, string name) =>
    root.ValueKind == JsonValueKind.Object
    && root.TryGetProperty(name, out var el) && el.ValueKind == JsonValueKind.String
        ? el.GetString() : null;
