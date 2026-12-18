using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptCryptoVerificationEvidence(
    string TriggerId, string KrptId, string CorrelationId, string? CausationId,
    string OrganizationId, string EntityId, string EvidenceReference,
    string Algorithm, string PayloadBase64, string SubjectPublicKeyInfoBase64, string SignatureBase64);

public sealed record KrptCryptoVerifyAudit(
    string EventType, string CorrelationId, string? CausationId,
    DateTimeOffset TimestampUtc, string TriggerId, string KrptId, string Status, string Severity);

public interface IKrptCryptoVerifyAuditSink
{
    Task PublishAsync(KrptCryptoVerifyAudit audit, CancellationToken ct);
}

public sealed class KrptCryptoVerifyHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.CRYPTO.VERIFY";
    public const string SupportedAlgorithm = "RS256";
    public const int MaxPayloadBytes = 65536;
    public const int MaxPublicKeyBytes = 1024;
    public const int MaxSignatureBytes = 512;
    public const int MaxContextLength = 256;
    private readonly KrptCryptoVerificationEvidence _evidence;
    private readonly IKrptCryptoVerifyAuditSink _auditSink;
    private readonly ILogger<KrptCryptoVerifyHandler> _logger;

    public KrptCryptoVerifyHandler(
        KrptCryptoVerificationEvidence evidence,
        IKrptCryptoVerifyAuditSink auditSink,
        ILogger<KrptCryptoVerifyHandler> logger)
    {
        ArgumentNullException.ThrowIfNull(evidence);
        ArgumentNullException.ThrowIfNull(auditSink);
        ArgumentNullException.ThrowIfNull(logger);
        _evidence = evidence;
        _auditSink = auditSink;
        _logger = logger;
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        try
        {
            return await VerifyAsync(envelope, ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, "krpt.crypto.verify.failed", "CANCELLED", "High", auditTimeout.Token)
                    .WaitAsync(auditTimeout.Token);
            }
            catch (OperationCanceledException) when (auditTimeout.IsCancellationRequested)
            {
                throw new OperationCanceledException("Crypto verification cancelled; terminal audit timed out.", ct);
            }
            catch (Exception)
            {
                throw new InvalidOperationException("Crypto cancellation audit delivery failed.");
            }
            throw new OperationCanceledException(ct);
        }
    }

    private async Task<KrptDispatchResult> VerifyAsync(KrptEnvelope envelope, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (!ValidContextValue(envelope.CorrelationId) || !ValidContextValue(envelope.KrptId) ||
            (envelope.CausationId is not null && !ValidContextValue(envelope.CausationId)))
            throw new ArgumentException("Bounded KRPT correlation metadata is required.", nameof(envelope));

        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return await RefuseAsync(envelope, "UNSUPPORTED_MODE",
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

        if (!ContextMatches(envelope))
            return await RefuseAsync(envelope, "CONTEXT_MISMATCH", KrptRefusalReason.EvidenceMismatch, ct);

        if (_evidence.Algorithm != SupportedAlgorithm)
            return await RefuseAsync(envelope, "UNSUPPORTED_ALGORITHM", KrptRefusalReason.EvidenceMismatch, ct);

        if (!Decode(_evidence.PayloadBase64, MaxPayloadBytes, true, out var payload) ||
            !Decode(_evidence.SubjectPublicKeyInfoBase64, MaxPublicKeyBytes, false, out var publicKey) ||
            !Decode(_evidence.SignatureBase64, MaxSignatureBytes, false, out var signature))
            return await RefuseAsync(envelope, "INVALID_INPUT", KrptRefusalReason.EvidenceMismatch, ct);

        await EmitAsync(envelope, "krpt.crypto.verify.started", "VERIFYING_SUPPLIED_BYTES", "Info", ct);
        var verified = false;
        string? failure = null;
        try
        {
            using var rsa = RSA.Create();
            rsa.ImportSubjectPublicKeyInfo(publicKey, out var bytesRead);
            if (bytesRead != publicKey.Length || rsa.KeySize < 2048 || rsa.KeySize > 4096 ||
                signature.Length != rsa.KeySize / 8)
                failure = "INVALID_KEY_OR_SIGNATURE_SIZE";
            else
            {
                ct.ThrowIfCancellationRequested();
                verified = rsa.VerifyData(payload, signature, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
            }
        }
        catch (CryptographicException)
        {
            failure = "INVALID_CRYPTOGRAPHIC_INPUT";
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception)
        {
            await EmitAsync(envelope, "krpt.crypto.verify.failed", "VERIFICATION_ERROR", "High", ct);
            throw new InvalidOperationException("Crypto verification failed.");
        }

        ct.ThrowIfCancellationRequested();
        if (!verified)
            return await RefuseAsync(envelope, failure ?? "INVALID_SIGNATURE", KrptRefusalReason.EvidenceMismatch, ct);

        await EmitAsync(envelope, "krpt.crypto.verify.completed", "SIGNATURE_VALID_FOR_SUPPLIED_BYTES", "Info", ct);
        ct.ThrowIfCancellationRequested();
        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = Detail("SIGNATURE_VALID_FOR_SUPPLIED_BYTES", true),
        };
    }

    private bool ContextMatches(KrptEnvelope envelope) =>
        envelope.TriggerId == Id && envelope.Domain == "CRYPTO" &&
        envelope.Kind == KrptKind.Event && envelope.Risk == KrptRisk.Critical &&
        envelope.Authorization == KrptAuthorization.Service &&
        envelope.Boundary == KrptBoundary.InternalTruth &&
        ValidContextValue(envelope.OrganizationId) && ValidContextValue(envelope.EntityId) &&
        ValidContextValue(_evidence.EvidenceReference) &&
        envelope.EvidenceReferences is { Count: 1 } &&
        envelope.EvidenceReferences[0] == _evidence.EvidenceReference &&
        _evidence.TriggerId == Id && _evidence.KrptId == envelope.KrptId &&
        _evidence.CorrelationId == envelope.CorrelationId && _evidence.CausationId == envelope.CausationId &&
        _evidence.OrganizationId == envelope.OrganizationId && _evidence.EntityId == envelope.EntityId;

    private static bool ValidContextValue(string? value) =>
        !string.IsNullOrWhiteSpace(value) && value.Length <= MaxContextLength;

    private static bool Decode(string? encoded, int maxBytes, bool allowEmpty, out byte[] bytes)
    {
        bytes = [];
        if (encoded is null || encoded.Length > 4 * ((maxBytes + 2) / 3) || (!allowEmpty && encoded.Length == 0))
            return false;
        var buffer = new byte[maxBytes];
        if (!Convert.TryFromBase64String(encoded, buffer, out var written) ||
            (!allowEmpty && written == 0) || Convert.ToBase64String(buffer, 0, written) != encoded)
            return false;
        bytes = buffer[..written];
        return true;
    }

    private async Task<KrptDispatchResult> RefuseAsync(
        KrptEnvelope envelope, string status, KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "krpt.crypto.verify.failed", status, "High", ct);
        return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, reason, Detail(status, false));
    }

    private static string Detail(string status, bool signatureValid) => JsonSerializer.Serialize(new
    {
        scope = "supplied-bytes-and-public-key-only",
        status,
        signatureValid,
        algorithm = SupportedAlgorithm,
        publicKeyFormat = "DER SubjectPublicKeyInfo; RSA 2048 through 4096 bits",
        byteContract = "Strict base64; exact decoded payload bytes; SHA-256 with PKCS#1 v1.5 padding; no canonicalization or fallback.",
        contextBinding = "Request metadata equality only; context is not authenticated by this signature check.",
        contextAuthenticated = false,
        identityVerified = false,
        keyTrusted = false,
        provenance = "caller-supplied-unverified",
    });

    private async Task EmitAsync(KrptEnvelope envelope, string eventType, string status, string severity, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var audit = new KrptCryptoVerifyAudit(eventType, envelope.CorrelationId, envelope.CausationId,
            DateTimeOffset.UtcNow, Id, envelope.KrptId, status, severity);
        var loggingFailed = false;
        try
        {
            if (severity == "High")
                _logger.LogWarning("{KrptCryptoVerifyAudit}", JsonSerializer.Serialize(audit));
            else
                _logger.LogInformation("{KrptCryptoVerifyAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with { EventType = "krpt.crypto.verify.failed", Status = "LOGGING_FAILED", Severity = "High" };
        }
        try
        {
            await _auditSink.PublishAsync(audit, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException)
        {
            throw new OperationCanceledException("Crypto audit publication was cancelled.", ct);
        }
        catch (IOException)
        {
            throw new IOException("Crypto audit delivery failed.");
        }
        catch (CryptographicException)
        {
            throw new CryptographicException("Crypto audit transport cryptography failed.");
        }
        catch (TimeoutException)
        {
            throw new TimeoutException("Crypto audit delivery timed out.");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Crypto audit delivery failed.");
        }
        if (loggingFailed)
            throw new InvalidOperationException("Crypto audit logging failed.");
    }
}