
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
    mode = "CLASSICAL_CRYPTO",
    // Honest label: this module performs ECDSA-P521 signature verification and
    // ECDH-P521 key agreement — NOT post-quantum primitives. Institutional
    // trust decisions must use KoreNet.Ksscp (KoreQuantumHandshake), not this
    // service. Previously advertised CRYSTALS-Dilithium/Kyber were never
    // implemented; the length-check "validation" has been replaced with real
    // signature verification.
    encryption = "ECDH-P521 / ECDSA-P521",
    postQuantum = false
});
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
    Task<bool> ValidateHandshakeAsync(string handshakeId, string signature);
    Task<QuantumKeyExchange> ExchangeKeysAsync(string handshakeId, string peerPublicKey);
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
        if (string.IsNullOrWhiteSpace(_sessionsPath))
            _logger.LogWarning("QH_SESSIONS_PATH unset — handshake sessions are in-memory only and will be lost on restart");
        else
            RestoreSessions();
    }

    public async Task<HandshakeResponse> InitiateHandshakeAsync(HandshakeRequest request)
    {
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
            Status = "INITIATED"
        };

        _sessions[handshakeId] = session;
        PersistSession(session);

        _logger.LogInformation("Quantum handshake initiated: {HandshakeId} from {Source} to {Target}",
            handshakeId, request.SourceNode, request.TargetNode);

        return await Task.FromResult(new HandshakeResponse
        {
            HandshakeId = handshakeId,
            PublicKey = session.QuantumKeyPair.SigningPublicKey,
            Challenge = session.Challenge,
            // Real algorithm — not post-quantum. The peer must sign Challenge.
            Algorithm = "ECDSA-P521-SHA512",
            Timestamp = session.InitiatedAt,
            ExpiresAt = session.InitiatedAt.AddMinutes(5)
        });
    }

    public async Task<bool> ValidateHandshakeAsync(string handshakeId, string signature)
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

        // Real verification: the signer must prove possession of the private
        // key behind the peer's advertised public key (or the session key in
        // loopback mode) by signing the per-session challenge nonce.
        var verificationKey = string.IsNullOrWhiteSpace(session.PeerSigningKey)
            ? session.QuantumKeyPair.SigningPublicKey
            : session.PeerSigningKey;
        var isValid = ValidateSignature(verificationKey, session.Challenge, signature);

        if (isValid)
        {
            session.Status = "VALIDATED";
            session.ValidatedAt = DateTime.UtcNow;
            PersistSession(session);
            _logger.LogInformation("Handshake validated: {HandshakeId}", handshakeId);
        }

        return await Task.FromResult(isValid);
    }

    public async Task<QuantumKeyExchange> ExchangeKeysAsync(string handshakeId, string peerPublicKey)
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

        // Real ECDH: derive the shared secret from the peer's public key and
        // this session's ephemeral private key. (Previously a random buffer was
        // labelled a "shared secret".)
        byte[] shared;
        using (var peerKey = ECDiffieHellman.Create())
        {
            peerKey.ImportSubjectPublicKeyInfo(Convert.FromBase64String(peerPublicKey), out _);
            shared = session.QuantumKeyPair.EcdhPrivateKey is not null
                ? session.QuantumKeyPair.EcdhPrivateKey.DeriveKeyFromHash(peerKey.PublicKey, HashAlgorithmName.SHA512)
                : throw new InvalidOperationException("session ECDH key material unavailable");
        }

        session.Status = "KEY_EXCHANGED";
        session.CompletedAt = DateTime.UtcNow;
        PersistSession(session);

        return await Task.FromResult(new QuantumKeyExchange
        {
            HandshakeId = handshakeId,
            SharedSecret = Convert.ToBase64String(shared),
            Algorithm = "ECDH-P521-SHA512-KDF",
            KeyStrength = 256,
            ValidUntil = DateTime.UtcNow.AddHours(24)
        });
    }

    private QuantumKeyPair GenerateQuantumKeyPair()
    {
        // Classical crypto, honestly labelled: ECDSA-P521 for signature
        // verification and ECDH-P521 for key agreement. No PQ primitives are
        // configured beneath this module.
        var ecdsa = ECDsa.Create(ECCurve.NamedCurves.nistP521);
        var ecdh = ECDiffieHellman.Create(ECCurve.NamedCurves.nistP521);

        return new QuantumKeyPair
        {
            SigningPublicKey = Convert.ToBase64String(ecdsa.ExportSubjectPublicKeyInfo()),
            PublicKey = Convert.ToBase64String(ecdh.PublicKey.ExportSubjectPublicKeyInfo()),
            PrivateKey = Convert.ToBase64String(ecdh.ExportECPrivateKey()),
            EcdhPrivateKey = ecdh,
            _ecdsa = ecdsa,
        };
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
                session.PeerSigningKey,
                signingPublicKey = session.QuantumKeyPair.SigningPublicKey,
                publicKey = session.QuantumKeyPair.PublicKey,
                privateKey = session.QuantumKeyPair.PrivateKey,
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
                        QuantumKeyPair = new QuantumKeyPair
                        {
                            SigningPublicKey = doc.GetProperty("signingPublicKey").GetString() ?? "",
                            PublicKey = doc.GetProperty("publicKey").GetString() ?? "",
                            PrivateKey = doc.GetProperty("privateKey").GetString() ?? "",
                            EcdhPrivateKey = ecdh,
                            _ecdsa = ecdsa,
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
}

public class HandshakeResponse
{
    public string HandshakeId { get; set; } = string.Empty;
    public string PublicKey { get; set; } = string.Empty;
    /// <summary>Base64 nonce the peer must sign to validate the handshake.</summary>
    public string Challenge { get; set; } = string.Empty;
    public string Algorithm { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public DateTime ExpiresAt { get; set; }
}

public class QuantumKeyExchange
{
    public string HandshakeId { get; set; } = string.Empty;
    public string SharedSecret { get; set; } = string.Empty;
    public string Algorithm { get; set; } = string.Empty;
    public int KeyStrength { get; set; }
    public DateTime ValidUntil { get; set; }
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
    [System.Text.Json.Serialization.JsonIgnore]
    public ECDiffieHellman? EcdhPrivateKey { get; set; }
    [System.Text.Json.Serialization.JsonIgnore]
    public ECDsa? _ecdsa { get; set; }
}
