using Common.Fabric;
using Common.Fabric.Crypto;
using Common.Fabric.Security;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Rtn.Module.Crypto;
using Rtn.Module.Services;

// RTN fleet agent host. Registers Common.Fabric services (message bus,
// audit trail, encryption, LICK Key Vault service) the same way other
// KoreNet modules do, then runs the RtnAgentService background worker.
// Envelope signing: RS256 in Key Vault HSM + real FIPS 204 ML-DSA-65
// + Lamport (cross-stack with the Python rtn.pqcrypto layer).

// --pqc-selftest <vector.json>: verify a Python-produced signature vector
// (digest_hex, mldsa_sig, mldsa_pub, lamport_sig) against the real
// providers — proves Python(liboqs/pqcrypto) <-> .NET(BouncyCastle) parity.
if (args.Length >= 1 && args[0] == "--crypto-selftest")
{
    // In-process provider exercise: ML-DSA sign/verify, ML-KEM roundtrip,
    // Lamport sign/verify — no external vector required.
    var d = System.Security.Cryptography.SHA256.HashData(
        "rtn-selftest"u8.ToArray());
    var mldsa = new MlDsaProvider();
    var mldsaSig = await mldsa.SignAsync(d, Array.Empty<byte>());
    var mldsaOk = await mldsa.VerifyAsync(d, mldsaSig, Array.Empty<byte>());
    var kem = new MlKemProvider();
    var plain = "kem-roundtrip"u8.ToArray();
    var kemCt = await kem.EncryptAsync(plain, Array.Empty<byte>());
    var kemOk = (await kem.DecryptAsync(kemCt, Array.Empty<byte>()))
        .SequenceEqual(plain);
    var hbs = new LamportPqProvider();
    var hbsSig = await hbs.SignAsync(d, Array.Empty<byte>());
    var hbsOk = await hbs.VerifyAsync(d, hbsSig, Array.Empty<byte>());
    Console.WriteLine($"mldsa={mldsaOk} mlkem={kemOk} lamport={hbsOk}");
    return mldsaOk && kemOk && hbsOk ? 0 : 1;
}

if (args.Length == 2 && args[0] == "--pqc-selftest")
{
    var vec = Newtonsoft.Json.Linq.JObject.Parse(
        await File.ReadAllTextAsync(args[1]));
    var digest = Convert.FromHexString(vec["digest_hex"]!.ToObject<string>()!);
    var mldsaSig = Convert.FromBase64String(vec["mldsa_sig"]!.ToObject<string>()!);
    var mldsaPub = Convert.FromBase64String(vec["mldsa_pub"]!.ToObject<string>()!);
    var mldsaOk = Rtn.Module.Crypto.MlDsaProvider.VerifyExternal(
        digest, mldsaSig, mldsaPub);
    var lamportOk = true;
    var lamportField = vec["lamport_sig"]?.ToObject<string>();
    if (!string.IsNullOrEmpty(lamportField))
    {
        var hbs = new Common.Fabric.Crypto.LamportPqProvider();
        lamportOk = await hbs.VerifyAsync(digest,
            Convert.FromBase64String(lamportField), Array.Empty<byte>());
    }
    Console.WriteLine($"mldsa={mldsaOk} lamport={lamportOk}");
    return mldsaOk && lamportOk ? 0 : 1;
}

// --bridge-selftest: exercise the bridge registry + topology offline.
// Validates every registered pair round-trips through Route() inside its
// own limits, and that registry endpoints all sit on provider rails.
if (args.Length >= 1 && args[0] == "--bridge-selftest")
{
    var topo = new Rtn.Module.Topology.RailTopology();
    Rtn.Module.Bridges.BridgeRegistry.RegisterIntoTopology(topo);
    var failures = 0;
    foreach (var spec in Rtn.Module.Bridges.BridgeRegistry.All.Values)
    {
        try
        {
            var (picked, fee) = Rtn.Module.Bridges.BridgeRegistry.Route(
                spec.SourceChain, spec.TargetChain,
                spec.Assets.First(), spec.MinAmount);
            topo.ValidateHops(
                new[] { spec.SourceTerminal, spec.TargetTerminal },
                spec.Assets.First());
            if (fee < 0) failures++;
        }
        catch (Exception ex)
        {
            Console.WriteLine($"FAIL {spec.Name}: {ex.Message}");
            failures++;
        }
    }
    Console.WriteLine(
        $"bridges={Rtn.Module.Bridges.BridgeRegistry.All.Count} failures={failures}");
    return failures == 0 ? 0 : 1;
}

// --estate-selftest: every estate component sits on its class rail, and
// every carrying terminal can carry while no control terminal can.
if (args.Length >= 1 && args[0] == "--estate-selftest")
{
    var topo = new Rtn.Module.Topology.RailTopology();
    Rtn.Module.Estate.EstateRegistry.RegisterIntoTopology(topo);
    var failures = 0;
    var fiat = "USD";
    foreach (var c in Rtn.Module.Estate.EstateRegistry.Components)
    {
        var rail = Rtn.Module.Estate.EstateRegistry.RailOf(c);
        var onRail = topo.RailsOf(c.Terminal).Contains(rail);
        if (!onRail)
        {
            Console.WriteLine($"FAIL {c.Name}: {c.Terminal} not on {rail}");
            failures++;
            continue;
        }
        // carrying components must carry; control components must not
        var asset = c.Carries.FirstOrDefault() ?? fiat;
        try
        {
            topo.ValidateHops(new[] { c.Terminal, c.Terminal }, asset);
            if (c.Carries.Count == 0)
            {
                Console.WriteLine($"FAIL {c.Name}: control terminal carried {asset}");
                failures++;
            }
        }
        catch (Rtn.Module.Topology.RtnTopologyException)
        {
            if (c.Carries.Count > 0)
            {
                Console.WriteLine($"FAIL {c.Name}: carrying terminal rejected {asset}");
                failures++;
            }
        }
    }
    Console.WriteLine(
        $"estate={Rtn.Module.Estate.EstateRegistry.Components.Count} failures={failures}");
    return failures == 0 ? 0 : 1;
}

// --estate-sweep: live probe of every registered component's verified
// service endpoint (run from inside the cluster — svc.cluster.local DNS).
if (args.Length >= 1 && args[0] == "--estate-sweep")
{
    using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(4) };
    var httpsOnly = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        { "argocd-server.argocd:443" };
    var paths = new[] { "/health", "/", "/api/health", "/status" };
    var results = await Task.WhenAll(
        Rtn.Module.Estate.EstateRegistry.Components
            .Where(c => c.Evidence.StartsWith("rest:", StringComparison.Ordinal)
                        && c.Namespace != "azure")
            .Select(async c =>
            {
                var hp = Rtn.Module.Estate.EstateRegistry.ServiceFqdn(c);
                var scheme = httpsOnly.Contains(hp) ? "https" : "http";
                // any HTTP response (even 4xx/5xx) proves the service is up;
                // an exception means the socket itself failed — DOWN.
                foreach (var p in paths)
                {
                    try
                    {
                        var r = await http.GetAsync($"{scheme}://{hp}{p}");
                        return (c.Name, hp, Up: true, Detail: $"{(int)r.StatusCode} {p}");
                    }
                    catch (Exception ex)
                    {
                        // socket-level failure — every path would fail the
                        // same way; don't burn timeouts on dead endpoints
                        return (c.Name, hp, Up: false,
                                Detail: $"{ex.GetType().Name}: {ex.Message[..Math.Min(60, ex.Message.Length)]}");
                    }
                }
                return (c.Name, hp, Up: false, Detail: "no answer");
            }));
    var down = results.Where(r => !r.Up).ToList();
    foreach (var r in results.OrderBy(r => r.Up))
        Console.WriteLine($"{(r.Up ? "UP  " : "DOWN")} {r.hp,-62} {r.Name} {r.Detail}");
    Console.WriteLine(
        $"estate-sweep up={results.Length - down.Count} down={down.Count} total={results.Length}");
    return down.Count == 0 ? 0 : 1;
}

var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);

// RTN_ACK_WATCHER_ONLY=1 runs the acknowledgment watcher standalone
// (SQL ack surfaces -> rtn.ack.* topics) without the full agent host —
// used by the dedicated rtn-ack-watcher deployment.
if (!string.Equals(Environment.GetEnvironmentVariable("RTN_ACK_WATCHER_ONLY"), "1",
        StringComparison.Ordinal))
{
    builder.Services.AddSingleton<IPQKeyProvider, MlDsaProvider>();
    builder.Services.AddSingleton<ILICKKeyService, LICKKeyService>();
    builder.Services.AddSingleton<IBridgeEvidenceSource, CompositeBridgeEvidenceSource>();
    builder.Services.AddHostedService<RtnHealthEndpointService>();
    builder.Services.AddHostedService<RtnAgentService>();
}
builder.Services.AddHostedService<RtnAckWatcherService>();
builder.Logging.AddConsole();

await builder.Build().RunAsync();
return 0;
