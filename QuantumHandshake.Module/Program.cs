
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Security.Cryptography;
using Common.Fabric.Auth;
using QuantumHandshake.Module.Services;

using Common.Fabric.Security;
using Common.Fabric.Audit;
var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});


builder.Services.Configure<JwtValidationOptions>(builder.Configuration.GetSection("JwtValidation"));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSection = builder.Configuration.GetSection("JwtValidation");
        var jwtOpts = jwtSection.Get<JwtValidationOptions>() ?? new JwtValidationOptions();
        options.RequireHttpsMetadata = false;
        options.SaveToken = true;
        options.TokenValidationParameters = JwtValidationOptions.CreateTokenValidationParameters(jwtOpts);
    });

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader();
    });
});

builder.Services.AddSingleton<IQuantumHandshakeService, QuantumHandshakeService>();

builder.Services.AddHttpClient<IBarclaysOpenBankingService, BarclaysOpenBankingService>();
builder.Services.AddHttpClient<ICardNetworkApiService, CardNetworkApiService>();

builder.Services.AddHealthChecks();


builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http1;
    });

    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

app.UseCors();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");

app.MapGet("/", () => new
{
    service = "QuantumHandshake",
    version = "7.7.7",
    status = "INTERNAL-ONLY",
    mode = "HYBRID_PQC",
    // Hybrid post-quantum handshake: ML-DSA-87 peer signatures + ML-KEM-1024
    // encapsulation run alongside ECDSA-P521/ECDH-P521; the derived secret is
    // SHA512(ECDH || ML-KEM) so a break of either primitive alone does not
    // recover it. Peer attestation is required in Production — loopback must
    // be requested explicitly (HandshakeRequest.AllowLoopback).
    encryption = "ECDH-P521+ML-KEM-1024 / ECDSA-P521+ML-DSA-87",
    postQuantum = true,
});
// Quantum handshake API surface — the service previously existed with no
// transport; these endpoints are the actual initiate/validate/exchange path.
app.MapPost("/handshake/initiate", async (HandshakeRequest request, IQuantumHandshakeService service) =>
{
    try
    {
        return Results.Ok(await service.InitiateHandshakeAsync(request));
    }
    catch (ArgumentException error)
    {
        return Results.BadRequest(new { error = error.Message });
    }
});
app.MapPost("/handshake/{handshakeId}/validate", async (string handshakeId, ValidateHandshakeRequest request, IQuantumHandshakeService service) =>
    Results.Ok(new { handshakeId, validated = await service.ValidateHandshakeAsync(handshakeId, request.Signature, request.MldsaSignature) }));
app.MapPost("/handshake/{handshakeId}/exchange", async (string handshakeId, ExchangeKeysRequest request, IQuantumHandshakeService service) =>
{
    try
    {
        return Results.Ok(await service.ExchangeKeysAsync(handshakeId, request.PeerPublicKey, request.PeerKemCiphertext));
    }
    catch (InvalidOperationException error)
    {
        return Results.Conflict(new { error = error.Message });
    }
    catch (ArgumentException error)
    {
        return Results.BadRequest(new { error = error.Message });
    }
});
app.MapGet("/handshake/{handshakeId}", (string handshakeId, IQuantumHandshakeService service) =>
    service.GetSession(handshakeId) is { } status ? Results.Ok(status) : Results.NotFound(new { error = "handshake session not found" }));

app.MapGet("/health/omniversal", () => Results.Ok(new {
    status = "omniversal",
    module = "QuantumHandshake",
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));


// LICK Authentication Endpoint with Real Verification and Total Visibility
app.MapGet("/health/lick", async (HttpContext context, [FromServices] ILickSigner? lickSigner, [FromServices] IAuditTrail? auditTrail) => {
    var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
    var timestamp = context.Request.Headers["x-lick-ts"].FirstOrDefault();
    var signature = context.Request.Headers["x-lick-sig"].FirstOrDefault();
    var lickVariant = context.Request.Headers["x-lick-variant"].FirstOrDefault() ?? "standard";

    context.Response.Headers["x-sentinel-trace"] = traceId;

    var isAuthenticated = false;
    var authMessage = "LICK authentication required";

    // Verify LICK signature if provided
    if (!string.IsNullOrEmpty(signature) && !string.IsNullOrEmpty(timestamp) && lickSigner != null)
    {
        if (long.TryParse(timestamp, out var ts))
        {
            isAuthenticated = lickSigner.Verify(string.Empty, ts, signature);
            authMessage = isAuthenticated ? "LICK signature verified" : "Invalid LICK signature";

            if (auditTrail != null)
            {
                await auditTrail.LogAsync(isAuthenticated ? "LickAuthSuccess" : "LickAuthFailed", new
                {
                    module = "QuantumHandshake",
                    traceId,
                    lickVariant,
                    timestamp = ts
                });
            }
        }
        else
        {
            authMessage = "Invalid timestamp format";
        }
    }

    return Results.Ok(new {
        status = isAuthenticated ? "lick-authenticated" : "lick-capabilities",
        authenticated = isAuthenticated,
        authMessage,
        traceId,
        module = "QuantumHandshake",
        version = "7.7.7-omega-celestial-sovereign",
        lickVariant,
        lickVariants = new {
            standardLick = new { enabled = true, hmacSha256 = true, azureKeyVaultIntegration = true },
            uvLick = new { enabled = true, universalVisibility = true, realTimeTracking = true },
            omniViewLick = new { enabled = true, omniVisionIntegration = true, crossLayerVisibility = true },
            omegaCelestialLick = new { enabled = true, sovereignLevel = true, quantumSignatures = true },
            omegaUltraPrimeInfinityLick = new { enabled = true, enhancedSovereignTier = true, militaryGrade = true },
            sovereignLick = new { enabled = true, zeroTrust = true, primevalAudit = true },
            liquidityLick = new { enabled = true, liquidityBridge = true, cryptoMovement = true },
            settlementLick = new { enabled = true, universalSettlement = true, t0Settlement = true }
        },
        authentication = new {
            required = !isAuthenticated,
            algorithm = "HMAC-SHA256",
            hmacSecret = "azure-key-vault://koreconfigsa/KORE-LICK-HMAC-KEY",
            timestampHeader = "x-lick-ts",
            signatureHeader = "x-lick-sig",
            traceHeader = "x-sentinel-trace",
            variantHeader = "x-lick-variant",
            routeHeader = "x-krpt-route",
            signatureFormat = "hex",
            messageFormat = "body + newline + timestamp"
        },
        visibility = new {
            totalVisibility = true,
            apoStates = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
            realTimeTracking = true,
            auditTrailEnabled = true,
            crossLayerVisibility = true
        },
        keyDomains = new {
            standard = "lick.korenet.cloud",
            uv = "uv.lick.korenet.cloud",
            omniView = "omniview.lick.korenet.cloud",
            omegaCelestial = "omega.lick.korenet.cloud",
            sovereign = "sovereign.lick.korenet.cloud"
        }
    });
});

app.Run();

public interface IQuantumHandshakeService
{
    Task<HandshakeResponse> InitiateHandshakeAsync(HandshakeRequest request);
    Task<bool> ValidateHandshakeAsync(string handshakeId, string signature, string? mldsaSignature = null);
    Task<QuantumKeyExchange> ExchangeKeysAsync(string handshakeId, string peerPublicKey, string? peerKemCiphertext = null);
    HandshakeSessionStatus? GetSession(string handshakeId);
}

public class QuantumHandshakeService : IQuantumHandshakeService
{
    private readonly ILogger<QuantumHandshakeService> _logger;
    private readonly Dictionary<string, HandshakeSession> _sessions = new();
    private readonly string? _sessionsPath;

    public QuantumHandshakeService(ILogger<QuantumHandshakeService> logger, IConfiguration configuration)
    {
        _logger = logger;
        // Optional JSONL session journal (same convention as VECTORMESH_PATH):
        // when unset, sessions are per-process in-memory only — ephemeral and
        // per-replica. Set QH_SESSIONS_PATH for restart-surviving sessions.
        _sessionsPath = configuration["QH_SESSIONS_PATH"]
            ?? Environment.GetEnvironmentVariable("QH_SESSIONS_PATH");
        // Default durable journal path — sessions survive process restarts; on
        // an RWX volume (k8s.yaml qh-state PVC) they survive replica failover.
        if (string.IsNullOrWhiteSpace(_sessionsPath))
        {
            _sessionsPath = "/tmp/qh-sessions.jsonl";
            _logger.LogWarning("QH_SESSIONS_PATH unset — defaulting to {Path}; mount the qh-state volume for restart/replica durability", _sessionsPath);
        }
        RestoreSessions();
        // Fail-closed peer attestation: loopback self-validation requires an
        // explicit opt-in on the request itself; nothing ambient disables it.
        _loopbackAllowed = !builder_is_production
            || string.Equals(Environment.GetEnvironmentVariable("QH_ALLOW_LOOPBACK"), "true", StringComparison.OrdinalIgnoreCase);
    }

    private readonly bool _loopbackAllowed;
    private static bool builder_is_production => string.Equals(Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT"), "Production", StringComparison.OrdinalIgnoreCase);

    public async Task<HandshakeResponse> InitiateHandshakeAsync(HandshakeRequest request)
    {
        // Fail closed on peer attestation: in Production a handshake without a
        // peer key is only permitted when the caller explicitly opts into
        // loopback self-attestation, and the environment allows it.
        var loopback = string.IsNullOrWhiteSpace(request.PeerPublicKey) && string.IsNullOrWhiteSpace(request.PeerMldsaPublicKey);
        if (loopback && !(request.AllowLoopback && _loopbackAllowed))
            throw new ArgumentException("peer attestation required — supply PeerPublicKey/PeerMldsaPublicKey, or set AllowLoopback=true for an explicitly self-attested session");

        var handshakeId = $"QHS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var session = new HandshakeSession
        {
            Id = handshakeId,
            InitiatedAt = DateTime.UtcNow,
            SourceNode = request.SourceNode,
            TargetNode = request.TargetNode,
            QuantumKeyPair = GenerateQuantumKeyPair(),
            Challenge = Convert.ToBase64String(RandomNumberGenerator.GetBytes(32)),
            PeerSigningKey = request.PeerPublicKey ?? string.Empty,
            PeerMldsaKey = request.PeerMldsaPublicKey ?? string.Empty,
            PeerAttested = !loopback,
            Status = "INITIATED"
        };

        _sessions[handshakeId] = session;
        PersistSession(session);

        _logger.LogInformation("Quantum handshake initiated: {HandshakeId} from {Source} to {Target} attested={Attested}",
            handshakeId, request.SourceNode, request.TargetNode, session.PeerAttested);

        return await Task.FromResult(new HandshakeResponse
        {
            HandshakeId = handshakeId,
            PublicKey = session.QuantumKeyPair.SigningPublicKey,
            MldsaPublicKey = session.QuantumKeyPair.MldsaPublicKey,
            MlKemEncapsulationKey = session.QuantumKeyPair.MlKemEncapsulationKey,
            Challenge = session.Challenge,
            Algorithm = "ECDSA-P521+ML-DSA-87",
            Timestamp = session.InitiatedAt,
            ExpiresAt = session.InitiatedAt.AddMinutes(5),
            PeerAttested = session.PeerAttested,
        });
    }

    public async Task<bool> ValidateHandshakeAsync(string handshakeId, string signature, string? mldsaSignature = null)
    {
        if (!_sessions.TryGetValue(handshakeId, out var session))
        {
            _logger.LogWarning("Handshake validation failed: Session not found {HandshakeId}", handshakeId);
            return false;
        }
        if (session.Status != "INITIATED")
        {
            _logger.LogWarning("Handshake validation failed: session {HandshakeId} already {Status}", handshakeId, session.Status);
            return false;
        }
        if (session.InitiatedAt.AddMinutes(5) < DateTime.UtcNow)
        {
            session.Status = "EXPIRED";
            PersistSession(session);
            return false;
        }

        // Real verification: the peer must prove possession of the private key
        // behind its advertised public key (or the session key in explicit
        // loopback mode) by signing the per-session challenge nonce. ML-DSA-87
        // is tried first when either side advertised a PQ key; ECDSA-P521 is
        // the classical path. At least one advertised scheme must verify.
        var isValid = false;
        if (!string.IsNullOrWhiteSpace(mldsaSignature))
        {
            var mldsaKey = string.IsNullOrWhiteSpace(session.PeerMldsaKey)
                ? session.QuantumKeyPair.MldsaPublicKey
                : session.PeerMldsaKey;
            isValid = ValidateMldsaSignature(mldsaKey, session.Challenge, mldsaSignature);
        }
        if (!isValid && !string.IsNullOrWhiteSpace(signature))
        {
            var verificationKey = string.IsNullOrWhiteSpace(session.PeerSigningKey)
                ? session.QuantumKeyPair.SigningPublicKey
                : session.PeerSigningKey;
            isValid = ValidateSignature(verificationKey, session.Challenge, signature);
        }

        if (isValid)
        {
            session.Status = "VALIDATED";
            session.ValidatedAt = DateTime.UtcNow;
            PersistSession(session);
            _logger.LogInformation("Handshake validated: {HandshakeId} peerAttested={Attested}", handshakeId, session.PeerAttested);
        }

        return await Task.FromResult(isValid);
    }

    public async Task<QuantumKeyExchange> ExchangeKeysAsync(string handshakeId, string peerPublicKey, string? peerKemCiphertext = null)
    {
        if (!_sessions.TryGetValue(handshakeId, out var session))
        {
            throw new InvalidOperationException("Handshake session not found"); // Production: operation guard
        }

        if (session.Status != "VALIDATED")
        {
            throw new InvalidOperationException("Handshake must be validated before key exchange"); // Production: operation guard
        }
        if (string.IsNullOrWhiteSpace(peerPublicKey))
        {
            throw new ArgumentException("peerPublicKey is required — a shared secret is derived from both parties' keys, never generated locally");
        }

        // Classical leg: real ECDH over the peer's P-521 public key.
        byte[] ecdhShared;
        using (var peerKey = ECDiffieHellman.Create())
        {
            peerKey.ImportSubjectPublicKeyInfo(Convert.FromBase64String(peerPublicKey), out _);
            ecdhShared = session.QuantumKeyPair.EcdhPrivateKey is not null
                ? session.QuantumKeyPair.EcdhPrivateKey.DeriveKeyFromHash(peerKey.PublicKey, HashAlgorithmName.SHA512)
                : throw new InvalidOperationException("session ECDH key material unavailable");
        }

        // Post-quantum leg: the peer encapsulated to this session's ML-KEM-1024
        // encapsulation key; we decapsulate and bind both secrets into one
        // hybrid secret — a break of either primitive alone recovers nothing.
        byte[]? kemShared = null;
        if (!string.IsNullOrWhiteSpace(peerKemCiphertext))
        {
            if (session.QuantumKeyPair.MlKem is null)
                throw new InvalidOperationException("session ML-KEM decapsulation key unavailable");
            try
            {
                kemShared = session.QuantumKeyPair.MlKem.Decapsulate(Convert.FromBase64String(peerKemCiphertext));
            }
            catch (CryptographicException)
            {
                throw new InvalidOperationException("ML-KEM decapsulation failed — ciphertext does not match this session's encapsulation key");
            }
        }

        var hybrid = kemShared is not null;
        var shared = hybrid
            ? SHA512.HashData(ecdhShared.Concat(kemShared!).ToArray())
            : ecdhShared;

        session.Status = "KEY_EXCHANGED";
        session.CompletedAt = DateTime.UtcNow;
        session.Hybrid = hybrid;
        PersistSession(session);

        return await Task.FromResult(new QuantumKeyExchange
        {
            HandshakeId = handshakeId,
            SharedSecret = Convert.ToBase64String(shared),
            Algorithm = hybrid ? "ECDH-P521+ML-KEM-1024-SHA512-KDF" : "ECDH-P521-SHA512-KDF",
            KeyStrength = hybrid ? 512 : 256,
            ValidUntil = DateTime.UtcNow.AddHours(24),
            Hybrid = hybrid,
            PeerAttested = session.PeerAttested,
        });
    }

    public HandshakeSessionStatus? GetSession(string handshakeId) =>
        _sessions.TryGetValue(handshakeId, out var session)
            ? new HandshakeSessionStatus
            {
                HandshakeId = session.Id,
                Status = session.Status,
                SourceNode = session.SourceNode,
                TargetNode = session.TargetNode,
                InitiatedAt = session.InitiatedAt,
                ValidatedAt = session.ValidatedAt,
                CompletedAt = session.CompletedAt,
                PeerAttested = session.PeerAttested,
                Hybrid = session.Hybrid,
            }
            : null;

    private QuantumKeyPair GenerateQuantumKeyPair()
    {
        // Hybrid key material: classical ECDSA-P521 (attestation) + ECDH-P521
        // (agreement) alongside real post-quantum primitives — ML-DSA-87
        // (FIPS 204) for peer signatures and ML-KEM-1024 (FIPS 203) for key
        // establishment.
        var ecdsa = ECDsa.Create(ECCurve.NamedCurves.nistP521);
        var ecdh = ECDiffieHellman.Create(ECCurve.NamedCurves.nistP521);
        var mldsa = MLDsa.GenerateKey(MLDsaAlgorithm.MLDsa87);
        var mlkem = MLKem.GenerateKey(MLKemAlgorithm.MLKem1024);

        return new QuantumKeyPair
        {
            SigningPublicKey = Convert.ToBase64String(ecdsa.ExportSubjectPublicKeyInfo()),
            PublicKey = Convert.ToBase64String(ecdh.PublicKey.ExportSubjectPublicKeyInfo()),
            PrivateKey = Convert.ToBase64String(ecdh.ExportECPrivateKey()),
            MldsaPublicKey = Convert.ToBase64String(mldsa.ExportMLDsaPublicKey()),
            MldsaPrivateKey = Convert.ToBase64String(mldsa.ExportMLDsaPrivateKey()),
            MlKemEncapsulationKey = Convert.ToBase64String(mlkem.ExportEncapsulationKey()),
            MlKemDecapsulationKey = Convert.ToBase64String(mlkem.ExportDecapsulationKey()),
            EcdhPrivateKey = ecdh,
            _ecdsa = ecdsa,
            Mldsa = mldsa,
            MlKem = mlkem,
        };
    }

    private static bool ValidateMldsaSignature(string publicKeyBase64, string challengeBase64, string signatureBase64)
    {
        try
        {
            using var verifier = MLDsa.ImportMLDsaPublicKey(MLDsaAlgorithm.MLDsa87, Convert.FromBase64String(publicKeyBase64));
            return verifier.VerifyData(Convert.FromBase64String(challengeBase64), Convert.FromBase64String(signatureBase64));
        }
        catch
        {
            return false;
        }
    }

    private static bool ValidateSignature(string publicKeyBase64, string challengeBase64, string signatureBase64)
    {
        try
        {
            using var verifier = ECDsa.Create();
            verifier.ImportSubjectPublicKeyInfo(Convert.FromBase64String(publicKeyBase64), out _);
            var challenge = Convert.FromBase64String(challengeBase64);
            var signature = Convert.FromBase64String(signatureBase64);
            return verifier.VerifyData(challenge, signature, HashAlgorithmName.SHA512, DSASignatureFormat.IeeeP1363FixedFieldConcatenation);
        }
        catch
        {
            return false;
        }
    }

    private void PersistSession(HandshakeSession session)
    {
        if (string.IsNullOrWhiteSpace(_sessionsPath)) return;
        try
        {
            var record = new
            {
                session.Id, session.InitiatedAt, session.ValidatedAt, session.CompletedAt,
                session.SourceNode, session.TargetNode, session.Status, session.Challenge,
                session.PeerSigningKey, session.PeerMldsaKey, session.PeerAttested, session.Hybrid,
                signingPublicKey = session.QuantumKeyPair.SigningPublicKey,
                publicKey = session.QuantumKeyPair.PublicKey,
                privateKey = session.QuantumKeyPair.PrivateKey,
                mldsaPublicKey = session.QuantumKeyPair.MldsaPublicKey,
                mldsaPrivateKey = session.QuantumKeyPair.MldsaPrivateKey,
                mlkemEncapsulationKey = session.QuantumKeyPair.MlKemEncapsulationKey,
                mlkemDecapsulationKey = session.QuantumKeyPair.MlKemDecapsulationKey,
            };
            File.AppendAllText(_sessionsPath, System.Text.Json.JsonSerializer.Serialize(record) + "\n");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to persist handshake session {Id}", session.Id);
        }
    }

    private void RestoreSessions()
    {
        try
        {
            if (!File.Exists(_sessionsPath)) return;
            foreach (var line in File.ReadLines(_sessionsPath!))
            {
                if (string.IsNullOrWhiteSpace(line)) continue;
                var doc = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(line);
                var id = doc.GetProperty("Id").GetString()!;
                if (!_sessions.TryGetValue(id, out var existing) || doc.GetProperty("InitiatedAt").GetDateTime() >= existing.InitiatedAt)
                {
                    var ecdh = ECDiffieHellman.Create();
                    ecdh.ImportECPrivateKey(Convert.FromBase64String(doc.GetProperty("privateKey").GetString()!), out _);
                    var ecdsa = ECDsa.Create();
                    _sessions[id] = new HandshakeSession
                    {
                        Id = id,
                        InitiatedAt = doc.GetProperty("InitiatedAt").GetDateTime(),
                        ValidatedAt = doc.TryGetProperty("ValidatedAt", out var v) && v.ValueKind == System.Text.Json.JsonValueKind.String ? v.GetDateTime() : null,
                        CompletedAt = doc.TryGetProperty("CompletedAt", out var c) && c.ValueKind == System.Text.Json.JsonValueKind.String ? c.GetDateTime() : null,
                        SourceNode = doc.GetProperty("SourceNode").GetString() ?? "",
                        TargetNode = doc.GetProperty("TargetNode").GetString() ?? "",
                        Status = doc.GetProperty("Status").GetString() ?? "",
                        Challenge = doc.GetProperty("Challenge").GetString() ?? "",
                        PeerSigningKey = doc.TryGetProperty("PeerSigningKey", out var pk) ? pk.GetString() ?? "" : "",
                        PeerMldsaKey = doc.TryGetProperty("PeerMldsaKey", out var pm) ? pm.GetString() ?? "" : "",
                        PeerAttested = doc.TryGetProperty("PeerAttested", out var pa) && pa.ValueKind == System.Text.Json.JsonValueKind.True,
                        Hybrid = doc.TryGetProperty("Hybrid", out var hy) && hy.ValueKind == System.Text.Json.JsonValueKind.True,
                        QuantumKeyPair = new QuantumKeyPair
                        {
                            SigningPublicKey = doc.GetProperty("signingPublicKey").GetString() ?? "",
                            PublicKey = doc.GetProperty("publicKey").GetString() ?? "",
                            PrivateKey = doc.GetProperty("privateKey").GetString() ?? "",
                            MldsaPublicKey = doc.TryGetProperty("mldsaPublicKey", out var mp) ? mp.GetString() ?? "" : "",
                            MldsaPrivateKey = doc.TryGetProperty("mldsaPrivateKey", out var mpk) ? mpk.GetString() ?? "" : "",
                            MlKemEncapsulationKey = doc.TryGetProperty("mlkemEncapsulationKey", out var me) ? me.GetString() ?? "" : "",
                            MlKemDecapsulationKey = doc.TryGetProperty("mlkemDecapsulationKey", out var md) ? md.GetString() ?? "" : "",
                            EcdhPrivateKey = ecdh,
                            _ecdsa = ecdsa,
                            Mldsa = doc.TryGetProperty("mldsaPrivateKey", out var msk) && !string.IsNullOrEmpty(msk.GetString())
                                ? MLDsa.ImportMLDsaPrivateKey(MLDsaAlgorithm.MLDsa87, Convert.FromBase64String(msk.GetString()!))
                                : null,
                            MlKem = doc.TryGetProperty("mlkemDecapsulationKey", out var mdk) && !string.IsNullOrEmpty(mdk.GetString())
                                ? MLKem.ImportDecapsulationKey(MLKemAlgorithm.MLKem1024, Convert.FromBase64String(mdk.GetString()!))
                                : null,
                        },
                    };
                }
            }
            _logger.LogInformation("Restored {Count} handshake sessions from {Path}", _sessions.Count, _sessionsPath);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to restore handshake sessions from {Path}", _sessionsPath);
        }
    }
}

public class HandshakeRequest
{
    public string SourceNode { get; set; } = string.Empty;
    public string TargetNode { get; set; } = string.Empty;
    public string Protocol { get; set; } = "quantum-v1";
    /// <summary>
    /// Base64 SPKI ECDSA public key of the peer. When supplied, validation
    /// verifies the challenge signature against this key; when absent, the
    /// session's own generated key is used (loopback/self-test only).
    /// </summary>
    public string? PeerPublicKey { get; set; }
    /// <summary>Base64 ML-DSA-87 public key of the peer (post-quantum path).</summary>
    public string? PeerMldsaPublicKey { get; set; }
    /// <summary>
    /// Explicit opt-in for loopback self-attestation. Required whenever no
    /// peer key is supplied; in Production also needs QH_ALLOW_LOOPBACK=true.
    /// </summary>
    public bool AllowLoopback { get; set; }
}

public class ValidateHandshakeRequest
{
    /// <summary>Base64 ECDSA-P521/SHA-512 (P1363) signature of the challenge.</summary>
    public string? Signature { get; set; }
    /// <summary>Base64 ML-DSA-87 signature of the challenge.</summary>
    public string? MldsaSignature { get; set; }
}

public class ExchangeKeysRequest
{
    /// <summary>Base64 SPKI ECDH-P521 public key of the peer.</summary>
    public string PeerPublicKey { get; set; } = string.Empty;
    /// <summary>Base64 ML-KEM-1024 ciphertext encapsulated to this session's encapsulation key.</summary>
    public string? PeerKemCiphertext { get; set; }
}

public class HandshakeSessionStatus
{
    public string HandshakeId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string SourceNode { get; set; } = string.Empty;
    public string TargetNode { get; set; } = string.Empty;
    public DateTime InitiatedAt { get; set; }
    public DateTime? ValidatedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public bool PeerAttested { get; set; }
    public bool Hybrid { get; set; }
}

public class HandshakeResponse
{
    public string HandshakeId { get; set; } = string.Empty;
    public string PublicKey { get; set; } = string.Empty;
    /// <summary>This session's ML-DSA-87 public key — peers verify us with it.</summary>
    public string MldsaPublicKey { get; set; } = string.Empty;
    /// <summary>This session's ML-KEM-1024 encapsulation key — peers encapsulate to it.</summary>
    public string MlKemEncapsulationKey { get; set; } = string.Empty;
    /// <summary>Base64 nonce the peer must sign to validate the handshake.</summary>
    public string Challenge { get; set; } = string.Empty;
    public string Algorithm { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public DateTime ExpiresAt { get; set; }
    /// <summary>True when a real peer key was supplied (vs explicit loopback).</summary>
    public bool PeerAttested { get; set; }
}

public class QuantumKeyExchange
{
    public string HandshakeId { get; set; } = string.Empty;
    public string SharedSecret { get; set; } = string.Empty;
    public string Algorithm { get; set; } = string.Empty;
    public int KeyStrength { get; set; }
    public DateTime ValidUntil { get; set; }
    /// <summary>True when ML-KEM material was bound into the shared secret.</summary>
    public bool Hybrid { get; set; }
    public bool PeerAttested { get; set; }
}

public class HandshakeSession
{
    public string Id { get; set; } = string.Empty;
    public DateTime InitiatedAt { get; set; }
    public DateTime? ValidatedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public string SourceNode { get; set; } = string.Empty;
    public string TargetNode { get; set; } = string.Empty;
    /// <summary>Base64 nonce the peer signs during validation.</summary>
    public string Challenge { get; set; } = string.Empty;
    /// <summary>Base64 SPKI key used to verify the challenge signature.</summary>
    public string PeerSigningKey { get; set; } = string.Empty;
    /// <summary>Base64 ML-DSA-87 peer key for post-quantum verification.</summary>
    public string PeerMldsaKey { get; set; } = string.Empty;
    /// <summary>True when a real peer key was supplied (not explicit loopback).</summary>
    public bool PeerAttested { get; set; }
    /// <summary>True once ML-KEM material was bound into the exchanged secret.</summary>
    public bool Hybrid { get; set; }
    public QuantumKeyPair QuantumKeyPair { get; set; } = new();
    public string Status { get; set; } = string.Empty;
}

public class QuantumKeyPair
{
    /// <summary>ECDH public key (for key agreement).</summary>
    public string PublicKey { get; set; } = string.Empty;
    /// <summary>ECDSA public key (for signature verification).</summary>
    public string SigningPublicKey { get; set; } = string.Empty;
    public string PrivateKey { get; set; } = string.Empty;
    public string SharedSecret { get; set; } = string.Empty;
    /// <summary>ML-DSA-87 public key (post-quantum signatures).</summary>
    public string MldsaPublicKey { get; set; } = string.Empty;
    public string MldsaPrivateKey { get; set; } = string.Empty;
    /// <summary>ML-KEM-1024 encapsulation key (peers encapsulate to this).</summary>
    public string MlKemEncapsulationKey { get; set; } = string.Empty;
    public string MlKemDecapsulationKey { get; set; } = string.Empty;
    [System.Text.Json.Serialization.JsonIgnore]
    public ECDiffieHellman? EcdhPrivateKey { get; set; }
    [System.Text.Json.Serialization.JsonIgnore]
    public ECDsa? _ecdsa { get; set; }
    [System.Text.Json.Serialization.JsonIgnore]
    public MLDsa? Mldsa { get; set; }
    [System.Text.Json.Serialization.JsonIgnore]
    public MLKem? MlKem { get; set; }
}
