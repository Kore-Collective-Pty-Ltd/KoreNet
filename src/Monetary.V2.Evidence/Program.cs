using KoreNet.Common.Eventing;
using KoreNet.Monetary.V2.Evidence.Models;
using KoreNet.Monetary.V2.Evidence.Services;
using OpenTelemetry.Metrics;
using OpenTelemetry.Resources;
using OpenTelemetry.Trace;
using Serilog;

var builder = WebApplication.CreateBuilder(args);

Log.Logger = new LoggerConfiguration()
    .ReadFrom.Configuration(builder.Configuration)
    .Enrich.WithProperty("Service", "Monetary.V2.Evidence")
    .WriteTo.Console()
    .CreateLogger();
builder.Host.UseSerilog();

builder.Services.AddOpenTelemetry()
    .WithTracing(t => t
        .SetResourceBuilder(ResourceBuilder.CreateDefault().AddService("Monetary.V2.Evidence"))
        .AddAspNetCoreInstrumentation()
        .AddOtlpExporter())
    .WithMetrics(m => m
        .AddRuntimeInstrumentation()
        .AddOtlpExporter());

var sbConn = builder.Configuration["ServiceBus:ConnectionString"];
if (!string.IsNullOrEmpty(sbConn))
{
    builder.Services.AddKoreNetEventing(sbConn);
    builder.Services.AddTeamsNotifier(o => builder.Configuration.GetSection("TeamsNotifier").Bind(o));
}
else
{
    // Local/dev fallback: evidence service still serves reads; events are dropped with a warning.
    builder.Services.AddSingleton<IEventPublisher, NoOpEventPublisher>();
    Log.Warning("ServiceBus:ConnectionString not configured — event publishing disabled (read-only evidence mode)");
}
builder.Services.AddSingleton<EvidenceService>();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddOpenApi();

var app = builder.Build();

app.Use(async (ctx, next) =>
{
    var pub = ctx.RequestServices.GetRequiredService<IEventPublisher>();
    var log = ctx.RequestServices.GetRequiredService<ILogger<Program>>();
    var mw = new ErrorEventMiddleware(next, pub, log, "Monetary.V2.Evidence", ServiceBusTopics.InfrastructureErrors);
    await mw.InvokeAsync(ctx);
});

app.MapOpenApi();

// Liveness: the host is up and its critical object graph still resolves. The
// EvidenceService parameter IS the check — minimal-API injection means this
// handler only executes when DI can construct the service; a host whose object
// graph is broken fails the probe instead of answering LIVE.
static IResult LivenessProbe(EvidenceService svc)
{
    _ = svc;
    return Results.Ok(new { status = "LIVE" });
}

// Readiness: the service exists to aggregate chain evidence, so ready means
// the snapshot pipeline actually runs and at least one configured chain is
// reachable (snapshot is TTL-cached, so the probe cost is bounded). When every
// chain errors out the service can only serve degradation theatre — report
// not-ready instead. Chain-by-chain detail stays on /monetary/v2/health.
static async Task<IResult> ReadinessProbe(EvidenceService svc, CancellationToken ct)
{
    try
    {
        var snap = await svc.GetSnapshotAsync(ct: ct);
        var reachable = snap.Count(c => c.Status != EvidenceStatus.Error);
        if (snap.Count == 0 || reachable > 0)
        {
            return Results.Ok(new { status = "READY", chainsTotal = snap.Count, chainsReachable = reachable });
        }
        return Results.Json(new { status = "NOT_READY", chainsTotal = snap.Count, chainsReachable = 0 }, statusCode: 503);
    }
    catch (Exception)
    {
        return Results.Json(new { status = "NOT_READY" }, statusCode: 503);
    }
}

app.MapGet("/health/live", LivenessProbe);
app.MapGet("/health/ready", ReadinessProbe);
app.MapGet("/health", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    var unreachable = snap.Count(c => c.Status == EvidenceStatus.Error);
    return Results.Ok(Envelope(new
    {
        status = unreachable == 0 ? "HEALTHY" : "DEGRADED",
        chainsTotal = snap.Count,
        chainsUnreachable = unreachable
    }, ctx));
});

// Prometheus scrape endpoint (OTel metrics exported via OTLP; /metrics returns
// a minimal self-describing payload for ServiceMonitor compatibility).
app.MapGet("/metrics", () => Results.Text("# HELP korenet_monetary_v2_evidence_up Service is up\n# TYPE korenet_monetary_v2_evidence_up gauge\nkorenet_monetary_v2_evidence_up 1\n", "text/plain"));

static string CorrelationId(HttpContext ctx) =>
    ctx.Request.Headers["X-Correlation-Id"].FirstOrDefault()
    ?? ctx.TraceIdentifier;

static EvidenceEnvelope<T> Envelope<T>(T data, HttpContext ctx) => new()
{
    CorrelationId = CorrelationId(ctx),
    Data = data
};

// GET /monetary/v2/status — rollup of all chains
app.MapGet("/monetary/v2/status", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    var data = new
    {
        generatedAt = DateTimeOffset.UtcNow,
        chains = snap.Select(c => new
        {
            c.ChainKey, c.ChainName, c.ConfiguredChainId, c.ChainIdText, c.ObservedChainId,
            c.BlockNumber, c.AsOfTimestamp, c.Status, c.Error,
            tokens = c.Tokens.Count(t => t.InScope),
            pools = c.Pools.Count,
            tradingPools = c.Pools.Count(p => p.Status == EvidenceStatus.Trading),
            unfundedPools = c.Pools.Count(p => p.Status == EvidenceStatus.Unfunded),
            monetaryPaused = c.Monetary?.Paused
        }).ToList(),
        policyBands = svc.Policy
    };
    return Results.Ok(Envelope(data, ctx));
});

// GET /monetary/v2/supply — global cross-chain supply ledger
app.MapGet("/monetary/v2/supply", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    return Results.Ok(Envelope(svc.BuildSupplyLedger(snap), ctx));
});

// GET /monetary/v2/backing — MonetaryLayerV2 reserve/backing evidence
app.MapGet("/monetary/v2/backing", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    return Results.Ok(Envelope(svc.BuildBacking(snap), ctx));
});

// GET /monetary/v2/liquidity — all in-scope pools across chains
app.MapGet("/monetary/v2/liquidity", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    var data = snap.Select(c => new
    {
        chain = c.ChainKey,
        chainId = c.ConfiguredChainId,
        chainIdText = c.ChainIdText,
        blockNumber = c.BlockNumber,
        asOf = c.AsOfTimestamp,
        status = c.Status,
        pools = c.Pools
    }).ToList();
    return Results.Ok(Envelope(data, ctx));
});

// GET /monetary/v2/liquidity/{chainId} — pools for one chain (key or numeric chainId)
app.MapGet("/monetary/v2/liquidity/{chainId}", async (string chainId, EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var chain = await svc.GetChainAsync(chainId, ct);
    if (chain is null) return Results.NotFound(Envelope(new { error = $"unknown chain '{chainId}'" }, ctx));
    return Results.Ok(Envelope(new { chain.ChainKey, chain.ChainName, chain.ConfiguredChainId, chain.ChainIdText, chain.BlockNumber, chain.AsOfTimestamp, chain.Status, pools = chain.Pools }, ctx));
});

// GET /monetary/v2/contracts — verified contract inventory with live code checks
app.MapGet("/monetary/v2/contracts", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    var data = snap.Select(c => new
    {
        chain = c.ChainKey,
        chainId = c.ConfiguredChainId,
        chainIdText = c.ChainIdText,
        blockNumber = c.BlockNumber,
        contracts = c.ContractCode,
        tokens = c.Tokens.Select(t => new { t.Key, t.Address, t.Symbol, t.Decimals, t.InScope, t.Deployed }),
        monetaryLayer = c.Monetary is null ? null : new { c.Monetary.Address, c.Monetary.Deployed, c.Monetary.Paused },
        lockMintBridge = c.Bridges.Select(b => new { b.BridgeAddress, b.Deployed }).FirstOrDefault(),
        probes = c.Probes.Select(p => new
        {
            p.Key, p.Address, p.Owner, p.Paused,
            p.Eip1967Implementation, p.Eip1967Admin, p.Eip1967Beacon,
            roleMemberCounts = p.RoleMemberCounts,
            roleMembers = p.RoleMembers
        }).ToList()
    }).ToList();
    return Results.Ok(Envelope(data, ctx));
});

// GET /monetary/v2/reconciliation — global supply invariant + bridge lock correlation
app.MapGet("/monetary/v2/reconciliation", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    return Results.Ok(Envelope(svc.BuildReconciliation(snap), ctx));
});

// GET /monetary/v2/bridges — lock-mint bridge locked balances per chain
app.MapGet("/monetary/v2/bridges", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    var data = snap.SelectMany(c => c.Bridges.Select(b => new
    {
        chain = b.ChainKey,
        chainId = c.ConfiguredChainId,
        chainIdText = c.ChainIdText,
        bridge = b.BridgeAddress,
        deployed = b.Deployed,
        lockedBalances = b.LockedBalances,
        events = b.Events,
        scanNote = b.ScanNote,
        blockNumber = c.BlockNumber,
        asOf = c.AsOfTimestamp
    })).ToList();
    return Results.Ok(Envelope(data, ctx));
});

// GET /monetary/v2/health — per-chain RPC/readiness
app.MapGet("/monetary/v2/health", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    var data = snap.Select(c => new
    {
        chain = c.ChainKey,
        configuredChainId = c.ConfiguredChainId,
        chainIdText = c.ChainIdText,
        observedChainId = c.ObservedChainId,
        blockNumber = c.BlockNumber,
        asOf = c.AsOfTimestamp,
        reachable = c.Status != EvidenceStatus.Error || c.Error is null,
        status = c.Status,
        error = c.Error
    }).ToList();
    var healthy = data.All(d => d.reachable);
    return Results.Ok(Envelope(new { overall = healthy ? "HEALTHY" : "DEGRADED", chains = data }, ctx));
});

// GET /monetary/v2/policy — configured stabilization bands + live monetary state
app.MapGet("/monetary/v2/policy", async (EvidenceService svc, HttpContext ctx, CancellationToken ct) =>
{
    var snap = await svc.GetSnapshotAsync(ct: ct);
    var data = new
    {
        bands = svc.Policy,
        note = "INITIAL DEV/TEST CONFIG. Production thresholds require governance (multisig + timelock) change control.",
        automaticSupplyExpansion = false,
        chains = snap.Select(c => new
        {
            chain = c.ChainKey,
            reserveRatioBps = c.Monetary?.ReserveRatioBps,
            reserveCoverageBps = c.Monetary?.ReserveCoverageBps,
            paused = c.Monetary?.Paused,
            mintableHeadroom = c.Monetary?.MintableHeadroom
        }).ToList()
    };
    return Results.Ok(Envelope(data, ctx));
});

// GET /monetary/v2/dashboard — live evidence dashboard (public read surface)
app.MapGet("/monetary/v2/dashboard", () => Results.Content(DashboardHtml.Value, "text/html"));

app.Run();

internal static class DashboardHtml
{
    public const string Value = """
<!doctype html><html><head><meta charset="utf-8"><title>KoreNet Monetary Layer V2</title>
<style>
body{font-family:ui-monospace,Consolas,monospace;background:#0b0f14;color:#d7e0ea;margin:24px}
h1{font-size:20px}h2{font-size:15px;color:#7fb3ff;margin:18px 0 6px}
table{border-collapse:collapse;width:100%;font-size:12px}
td,th{border:1px solid #22303f;padding:4px 8px;text-align:left;white-space:nowrap}
.g{color:#39d98a}.a{color:#f5c542}.r{color:#ff5d5d}.d{color:#8b98a5}
.card{display:inline-block;border:1px solid #22303f;border-radius:6px;padding:10px 14px;margin:4px 8px 4px 0;min-width:180px}
.lab{color:#8b98a5;font-size:11px}.val{font-size:16px;font-weight:600}
</style></head><body>
<h1>KoreNet Sovereign Monetary Layer V2 — Live Evidence</h1>
<div id="top"></div>
<div id="supply"></div><div id="backing"></div><div id="liquidity"></div>
<div id="policy"></div><div id="recon"></div>
<script>
const J=u=>fetch(u).then(r=>r.json());
const esc=s=>String(s??'—').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const cls=s=>s==='TRADING'||s==='RECONCILED'||s==='BACKED'?'g':(s==='STALE'||s==='FUNDED'||s==='DEPLOYED'?'a':(s==='ERROR'||s==='FROZEN'?'r':'d'));
const badge=(s)=>`<span class="${cls(s)}">■ ${esc(s)}</span>`;
const fmt=n=>{try{return BigInt(n).toLocaleString()}catch{return esc(n)}};
async function load(){
 try{
  const [st,su,ba,li,po,re]=await Promise.all(['status','supply','backing','liquidity','policy','reconciliation'].map(e=>J('/monetary/v2/'+e)));
  document.getElementById('top').innerHTML='<div class="card"><div class="lab">as of</div><div class="val">'+new Date().toISOString()+'</div></div>'+
   st.data.chains.map(c=>`<div class="card"><div class="lab">${esc(c.chainName)} (chainId ${c.configuredChainId})</div><div class="val">${badge(c.status)}</div><div class="lab">block ${c.blockNumber??'—'} · pools ${c.tradingPools}/${c.pools} trading</div></div>`).join('');
  document.getElementById('supply').innerHTML='<h2>Supply ledger (canonical vs bridged vs circulating)</h2><table><tr><th>token</th><th>canonical</th><th>circulating</th><th>bridged</th><th>chains</th></tr>'+
   su.data.ledger.map(t=>`<tr><td>${esc(t.token)}</td><td>${fmt(t.globalCanonicalSupply)}</td><td>${t.globalCirculatingSupply?fmt(t.globalCirculatingSupply):'—'}</td><td>${fmt(t.bridgedRepresentationSupply)}</td><td>${t.byChain.map(c=>`${esc(c.chain)}: ${esc(c.totalSupplyFormatted)}${c.circulatingSupplyFormatted?` (circ ${esc(c.circulatingSupplyFormatted)})`:''}`).join('<br>')}</td></tr>`).join('')+'</table>';
  document.getElementById('backing').innerHTML='<h2>MonetaryLayerV2 backing</h2><table><tr><th>chain</th><th>abi</th><th>M0 reserves</th><th>M1 circ</th><th>coverage bps</th><th>seeded</th><th>paused</th></tr>'+
   ba.data.map(b=>`<tr><td>${esc(b.chain)}</td><td>${esc(b.abiVariant)}</td><td>${esc(b.m0SovereignReserves)}</td><td>${esc(b.m1Circulating)}</td><td>${esc(b.reserveCoverageBps)}</td><td>${esc(b.genesisSeedComplete)}</td><td>${esc(b.paused)}</td></tr>`).join('')+'</table>';
  document.getElementById('liquidity').innerHTML='<h2>Liquidity evidence</h2>'+li.data.map(c=>`<h2>${esc(c.chain)} — ${badge(c.status)}</h2><table><tr><th>pool</th><th>dex</th><th>status</th><th>reserve A</th><th>reserve B</th><th>price</th><th>ref</th><th>dev bps</th></tr>`+
   c.pools.map(p=>`<tr><td>${esc(p.key)}</td><td>${esc(p.dex)}</td><td>${badge(p.status)}</td><td>${esc(p.reserve0Formatted)}</td><td>${esc(p.reserve1Formatted)}</td><td>${esc(p.poolPrice)}</td><td>${esc(p.referencePrice)}</td><td>${esc(p.deviationBps)}</td></tr>`).join('')+'</table>').join('');
  document.getElementById('policy').innerHTML='<h2>Policy bands (dev config)</h2><table><tr><th>&lt;'+po.data.bands.observeOnlyMaxBps+'bps</th><th>'+po.data.bands.observeOnlyMaxBps+'-'+po.data.bands.alertMaxBps+'bps</th><th>'+po.data.bands.alertMaxBps+'-'+po.data.bands.rebalanceEligibleMaxBps+'bps</th><th>&gt;'+po.data.bands.circuitBreakerAboveBps+'bps</th></tr><tr><td>observe</td><td>alert</td><td>rebalance-eligible</td><td>circuit breaker</td></tr></table>';
  document.getElementById('recon').innerHTML='<h2>Reconciliation</h2><table><tr><th>token</th><th>status</th><th>canonical</th><th>circulating</th><th>bridged</th><th>locked</th></tr>'+
   re.data.tokenReports.map(t=>`<tr><td>${esc(t.token)}</td><td class="${t.reconciliationStatus.includes('REVIEW')?'r':'g'}">${esc(t.reconciliationStatus)}</td><td>${fmt(t.canonicalSupplyUnits)}</td><td>${t.canonicalCirculatingSupplyUnits?fmt(t.canonicalCirculatingSupplyUnits):'—'}</td><td>${fmt(t.bridgedSupplyUnits)}</td><td>${fmt(t.bridgeLockedUnits)}</td></tr>`).join('')+'</table>';
 }catch(e){document.body.innerHTML+='<pre style="color:red">'+esc(e)+'</pre>'}
}
load();setInterval(load,30000);
</script></body></html>
""";
}
