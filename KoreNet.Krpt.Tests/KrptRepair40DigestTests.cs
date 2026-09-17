using System.Security.Cryptography;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40DigestTests
{
    private const string AbcDigest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
    private const string EmptyDigest = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";

    [Theory]
    [InlineData("YWJj", AbcDigest)]
    [InlineData("", EmptyDigest)]
    public void Independent_known_vectors_match_exact_supplied_bytes(string payload, string digest)
    {
        var result = EvidenceDigestVerifier.VerifyBase64(payload, digest);

        Assert.Equal(EvidenceDigestStatus.Matched, result.Status);
        Assert.Equal(EvidenceDigestRejection.None, result.Rejection);
        Assert.Equal(digest, result.ComputedDigest);
        Assert.Equal("exact-caller-supplied-bytes-only", result.Scope);
        Assert.False(result.SourceAuthenticated);
        Assert.False(result.TrustedProvenanceVerified);
    }

    [Fact]
    public void Well_formed_incorrect_digest_is_mismatch_not_malformed()
    {
        var result = EvidenceDigestVerifier.VerifyBase64("YWJj", EmptyDigest);

        Assert.Equal(EvidenceDigestStatus.Mismatch, result.Status);
        Assert.Equal(EvidenceDigestRejection.None, result.Rejection);
        Assert.Equal(AbcDigest, result.ComputedDigest);
        Assert.False(result.SourceAuthenticated);
        Assert.False(result.TrustedProvenanceVerified);
    }

    [Theory]
    [InlineData("YWJjCg==")]
    [InlineData("YWJjDQo=")]
    [InlineData("YWJjAA==")]
    [InlineData("77u/YWJj")]
    public void Payload_is_not_trimmed_or_text_normalized(string payload)
    {
        var result = EvidenceDigestVerifier.VerifyBase64(payload, AbcDigest);

        Assert.Equal(EvidenceDigestStatus.Mismatch, result.Status);
        Assert.Equal(EvidenceDigestRejection.None, result.Rejection);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("abc")]
    [InlineData("BA7816BF8F01CFEA414140DE5DAE2223B00361A396177A9CB410FF61F20015AD")]
    [InlineData("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ag")]
    [InlineData(AbcDigest + "\n")]
    [InlineData(" " + AbcDigest)]
    [InlineData("sha256:" + AbcDigest)]
    public void Declared_digest_requires_exact_lowercase_ascii_hex(string? digest)
    {
        AssertRejected(EvidenceDigestVerifier.VerifyBase64("YWJj", digest),
            EvidenceDigestRejection.InvalidDeclaredDigest);
    }

    [Theory]
    [InlineData(null)]
    [InlineData(" ")]
    [InlineData("YWJj\n")]
    [InlineData("YW Jj   ")]
    [InlineData("YQ")]
    [InlineData("YQ=")]
    [InlineData("YQ===")]
    [InlineData("====")]
    [InlineData("=AAA")]
    [InlineData("AA=A")]
    [InlineData("YR==")]
    [InlineData("YWJ=")]
    [InlineData("_w==")]
    [InlineData("-w==")]
    [InlineData("YWJj\u00a0\u00a0\u00a0\u00a0")]
    public void Base64_must_be_canonical_including_padding_bits(string? payload)
    {
        AssertRejected(EvidenceDigestVerifier.VerifyBase64(payload, AbcDigest),
            EvidenceDigestRejection.InvalidPayloadBase64);
    }

    [Theory]
    [InlineData("YQ==")]
    [InlineData("YWI=")]
    [InlineData("/w==")]
    [InlineData("+w==")]
    public void Canonical_padded_and_binary_payloads_are_well_formed(string payload)
    {
        var result = EvidenceDigestVerifier.VerifyBase64(payload, AbcDigest);

        Assert.Equal(EvidenceDigestStatus.Mismatch, result.Status);
        Assert.Equal(EvidenceDigestRejection.None, result.Rejection);
    }

    [Fact]
    public void Exactly_one_mib_is_accepted_without_mutating_inputs()
    {
        var bytes = new byte[EvidenceDigestVerifier.MaxPayloadBytes];
        Array.Fill(bytes, (byte)0xa5);
        var originalBytes = (byte[])bytes.Clone();
        var payload = Convert.ToBase64String(bytes);
        var digest = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
        var originalPayload = payload;
        var originalDigest = digest;

        var first = EvidenceDigestVerifier.VerifyBase64(payload, digest);
        var second = EvidenceDigestVerifier.VerifyBase64(payload, digest);

        Assert.Equal(EvidenceDigestStatus.Matched, first.Status);
        Assert.Equal(first.Status, second.Status);
        Assert.Equal(first.ComputedDigest, second.ComputedDigest);
        Assert.Same(originalPayload, payload);
        Assert.Same(originalDigest, digest);
        Assert.Equal(originalBytes, bytes);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    public void Decoded_size_is_bounded_even_when_encoded_length_still_fits(int excessBytes)
    {
        var payload = Convert.ToBase64String(new byte[EvidenceDigestVerifier.MaxPayloadBytes + excessBytes]);

        AssertRejected(EvidenceDigestVerifier.VerifyBase64(payload, EmptyDigest),
            EvidenceDigestRejection.PayloadTooLarge);
    }

    [Fact]
    public void Oversized_encoded_input_is_rejected_before_decoding()
    {
        var payload = new string('A', EvidenceDigestVerifier.MaxPayloadBase64Characters + 4);

        AssertRejected(EvidenceDigestVerifier.VerifyBase64(payload, EmptyDigest),
            EvidenceDigestRejection.PayloadTooLarge);
    }

    [Theory]
    [InlineData(3)]
    [InlineData(4)]
    public void Excess_padding_at_encoded_payload_boundary_is_rejected(int paddingLength)
    {
        var payload = new string('A', EvidenceDigestVerifier.MaxPayloadBase64Characters - paddingLength)
            + new string('=', paddingLength);

        Assert.Equal(EvidenceDigestVerifier.MaxPayloadBase64Characters, payload.Length);
        AssertRejected(EvidenceDigestVerifier.VerifyBase64(payload, EmptyDigest),
            EvidenceDigestRejection.InvalidPayloadBase64);
    }

    private static void AssertRejected(EvidenceDigestResult result, EvidenceDigestRejection reason)
    {
        Assert.Equal(EvidenceDigestStatus.Rejected, result.Status);
        Assert.Equal(reason, result.Rejection);
        Assert.Null(result.ComputedDigest);
        Assert.False(result.SourceAuthenticated);
        Assert.False(result.TrustedProvenanceVerified);
    }
}