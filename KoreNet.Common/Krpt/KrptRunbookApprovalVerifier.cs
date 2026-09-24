using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

public sealed class KrptRunbookApprovalVerifier : IKrptApprovalVerifier
{
    private static readonly string[] WireFields =
    [
        "algorithm", "authorityId", "authorityRole", "correlationId", "expiresAt",
        "issuedAt", "nonce", "parametersSha256", "runbookId", "signature", "sourceChannel", "version",
    ];
    private readonly byte[] _payload;
    private readonly byte[] _signature;

    public KrptRunbookApprovalVerifier(string signedEnvelopeJson)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(signedEnvelopeJson);
        using var document = JsonDocument.Parse(signedEnvelopeJson);
        var root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Object ||
            !root.EnumerateObject().Select(property => property.Name).Order(StringComparer.Ordinal)
                .SequenceEqual(WireFields, StringComparer.Ordinal))
        {
            throw new ArgumentException("Expected exactly the runbook approval v1 fields, without duplicates.", nameof(signedEnvelopeJson));
        }

        string Read(string name) => root.GetProperty(name).GetString()
            ?? throw new ArgumentException($"Approval field '{name}' must be a string.", nameof(signedEnvelopeJson));

        Envelope = new KrptApprovalEnvelope
        {
            Version = root.GetProperty("version").GetInt32(),
            Algorithm = Read("algorithm"),
            AuthorityId = Read("authorityId"),
            AuthorityRole = Read("authorityRole"),
            SourceChannel = Read("sourceChannel"),
            TriggerId = Read("runbookId"),
            CorrelationId = Read("correlationId"),
            ParametersSha256 = Read("parametersSha256"),
            Nonce = Read("nonce"),
            IssuedAt = root.GetProperty("issuedAt").GetDateTimeOffset(),
            ExpiresAt = root.GetProperty("expiresAt").GetDateTimeOffset(),
            Signature = Read("signature"),
        };
        _signature = Convert.FromBase64String(Envelope.Signature);
        var fields = WireFields.Where(name => name != "signature").Select(name =>
            JsonString(name) + ":" + (name == "version"
                ? Envelope.Version.ToString(CultureInfo.InvariantCulture)
                : JsonString(Read(name))));
        _payload = Encoding.UTF8.GetBytes("{" + string.Join(",", fields) + "}");
    }

    public KrptApprovalEnvelope Envelope { get; }

    public bool Verify(KrptApprovalEnvelope envelope, KrptTrustedAuthority authority)
    {
        if (envelope != Envelope || authority is null || !authority.Enabled ||
            envelope.Version != KrptApprovalEnvelope.CurrentVersion || envelope.Algorithm != "RS256" ||
            !string.Equals(authority.AuthorityId, envelope.AuthorityId, StringComparison.Ordinal) ||
            !authority.Roles.Contains(envelope.AuthorityRole, StringComparer.Ordinal) ||
            !authority.SourceChannels.Contains(envelope.SourceChannel, StringComparer.Ordinal) ||
            !authority.Algorithms.Contains("RS256", StringComparer.Ordinal) ||
            string.Equals(envelope.SourceChannel, "pandora", StringComparison.OrdinalIgnoreCase) ||
            !Regex.IsMatch(envelope.Nonce, "\\A[A-Za-z0-9_-]{16,128}\\z", RegexOptions.CultureInvariant) ||
            !Regex.IsMatch(envelope.ParametersSha256, "\\A[a-f0-9]{64}\\z", RegexOptions.CultureInvariant))
        {
            return false;
        }

        try
        {
            using var rsa = RSA.Create();
            rsa.ImportFromPem(authority.PublicKeyPem);
            return rsa.VerifyData(_payload, _signature, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        }
        catch (CryptographicException)
        {
            return false;
        }
        catch (ArgumentException)
        {
            return false;
        }
    }

    private static string JsonString(string value)
    {
        var result = new StringBuilder("\"");
        for (var index = 0; index < value.Length; index++)
        {
            var character = value[index];
            switch (character)
            {
                case '"': result.Append("\\\""); break;
                case '\\': result.Append("\\\\"); break;
                case '\b': result.Append("\\b"); break;
                case '\f': result.Append("\\f"); break;
                case '\n': result.Append("\\n"); break;
                case '\r': result.Append("\\r"); break;
                case '\t': result.Append("\\t"); break;
                default:
                    if (char.IsHighSurrogate(character) && index + 1 < value.Length && char.IsLowSurrogate(value[index + 1]))
                    {
                        result.Append(character).Append(value[++index]);
                    }
                    else if (character < 0x20 || char.IsSurrogate(character))
                    {
                        result.Append("\\u").Append(((int)character).ToString("x4", CultureInfo.InvariantCulture));
                    }
                    else
                    {
                        result.Append(character);
                    }
                    break;
            }
        }
        return result.Append('"').ToString();
    }
}