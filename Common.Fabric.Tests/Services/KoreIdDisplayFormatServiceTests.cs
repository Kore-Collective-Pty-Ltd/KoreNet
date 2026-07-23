using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Common.Fabric.Tests.Services;

/// <summary>
/// Guard for the .NET "single point" KoreID generator. Every id it emits MUST
/// match the display structure AND pass the S3 XOR checksum — i.e. be
/// lineage-bearing and tamper-evident, per the KoreID Display Number spec.
/// Previously this generator emitted checksum-invalid, lineage-empty
/// {ddMMyy}{hex}/{uuid} ids, which is how off-spec KoreIDs leaked.
/// </summary>
public sealed class KoreIdDisplayFormatServiceTests
{
    private static readonly System.Text.RegularExpressions.Regex DisplayRegex =
        new(@"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$");

    private sealed class NullAuditTrail : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }

    private static KoreIdDisplayFormatService NewService() =>
        new(NullLogger<KoreIdDisplayFormatService>.Instance, new NullAuditTrail());

    [Fact]
    public async Task GeneratedIdMatchesStructureAndPassesChecksum()
    {
        var svc = NewService();
        for (int i = 0; i < 50; i++)
        {
            var pair = await svc.GenerateKoreIdAsync("guard");
            Assert.True(pair.IsValid, $"pair reported invalid: {pair.DisplayFormat}");
            Assert.Matches(DisplayRegex, pair.DisplayFormat);
            Assert.True(VerifyChecksum(pair.DisplayFormat),
                $"{pair.DisplayFormat} fails XOR checksum");
            Assert.Equal(pair.DisplayFormat, pair.IdFormat);
        }
    }

    [Fact]
    public async Task GeneratedIdIsLineageBearing()
    {
        var svc = NewService();
        var pair = await svc.GenerateKoreIdAsync("guard");
        var rest = pair.DisplayFormat.Split('/')[1].Split('-');
        // S4 + S5 reconstruct the current network (KoreChain Mainnet 0a1b03e8).
        Assert.Equal("0a1b03e8", rest[2] + rest[3]);
    }

    [Fact]
    public void LegacyUuidAndKoreTxnFormsAreRejected()
    {
        Assert.DoesNotMatch(DisplayRegex, "220726ab/b231f4e5-3487-0a1b-03e8-decafbad"); // uuid-shaped, wrong lengths
        Assert.DoesNotMatch(DisplayRegex, "KORE-TXN-20251129-6206E034");
    }

    // Mirror of the service's private VerifyChecksum for an independent check.
    private static bool VerifyChecksum(string display)
    {
        var parts = display.Split('/');
        var head = parts[0];
        var rest = parts[1].Split('-');
        string s2 = rest[0], s3 = rest[1], s4 = rest[2], s5 = rest[3], s6 = rest[4];
        string ccc = s3.Substring(0, 3);
        int acc = 0;
        foreach (char ch in (head + s2 + ccc + s4 + s5 + s6).ToLowerInvariant())
            acc ^= Convert.ToInt32(ch.ToString(), 16);
        return s3.Substring(3, 1) == (acc & 0xF).ToString("x");
    }

    // ---- KoreIdService PDF-specification generation path ----

    [Fact]
    public void KoreIdServicePdfSpecPathIsStructurallyValidAndChecksumCorrect()
    {
        var svc = new KoreIdService();
        foreach (var (idType, currency) in new[]
                 {
                     ("transaction", "USD"), ("vault", "EUR"),
                     ("message", "ZAR"), ("entity", "GBP"),
                 })
        {
            var id = svc.GeneratePdfSpecificationKoreId(idType, currency);
            Assert.Matches(DisplayRegex, id);
            Assert.True(VerifyChecksum(id), $"{id} fails XOR checksum");
            Assert.True(svc.ValidatePdfSpecificationFormat(id));
            Assert.True(svc.ValidateKoreId(id));
        }
    }

    [Fact]
    public void KoreIdServiceCurrencyDecodesToIsoNumeric()
    {
        var svc = new KoreIdService();
        // USD ISO numeric 840 -> hex 0x348. CCC = first 3 hex of S3.
        var id = svc.GeneratePdfSpecificationKoreId("transaction", "USD");
        var ccc = id.Split('/')[1].Split('-')[1].Substring(0, 3);
        Assert.Equal(840, Convert.ToInt32(ccc, 16));
    }

    [Fact]
    public void KoreIdServiceGenerateKoreIdIsNowCanonicalAndTypeRoundTrips()
    {
        var svc = new KoreIdService();
        foreach (var type in new[]
                 {
                     KoreIdType.Transaction, KoreIdType.Vault,
                     KoreIdType.Message, KoreIdType.Entity,
                 })
        {
            var id = svc.GenerateKoreId(type);
            Assert.Matches(DisplayRegex, id);
            Assert.True(VerifyChecksum(id), $"{id} fails XOR checksum");
            // CT id-type byte decodes back to the requested type.
            Assert.Equal(type, svc.GetKoreIdType(id));
        }
    }

    [Fact]
    public void KoreIdServiceStillAcceptsLegacyFormsDuringTransition()
    {
        var svc = new KoreIdService();
        // Dual-accept: hand-written legacy typed ids (persisted records) still validate.
        const string legacy = "KORE-TXN-ABCDEF01-2345";
        Assert.True(svc.ValidateKoreId(legacy));
        Assert.Equal(KoreIdType.Transaction, svc.GetKoreIdType(legacy));
    }

    [Theory]
    [InlineData("GFR", KoreIdType.Settle)]
    [InlineData("GOAA", KoreIdType.Settle)]
    [InlineData("PASA-CROSS", KoreIdType.Payment)]
    [InlineData("PAYMENT-BATCH-P15", KoreIdType.Payment)]
    [InlineData("STB", KoreIdType.Payment)]
    [InlineData("TD", KoreIdType.Payment)]
    [InlineData("SWIFT-SETTLE", KoreIdType.Settle)]
    [InlineData("KORECHAIN-XFER", KoreIdType.Mint)]
    [InlineData("GENESIS-P15", KoreIdType.GenesisOrchestration)]
    [InlineData("AUDIT-P15", KoreIdType.Audit)]
    [InlineData("KIP-RESYNC", KoreIdType.AnchorConfirm)]
    [InlineData("RECALL", KoreIdType.Withdrawal)]
    [InlineData("NOTR", KoreIdType.AnchorConfirm)]
    [InlineData("HEALTH", KoreIdType.HealthCheck)]
    public void OperationalKoreIdIsCanonicalAndOperationClassRoundTrips(
        string prefix, KoreIdType expected)
    {
        var svc = new KoreIdService();
        var id = svc.GenerateOperationalKoreId(prefix);
        Assert.Matches(DisplayRegex, id);
        Assert.True(VerifyChecksum(id), $"{id} fails XOR checksum");
        // Operation class is recoverable from the canonical id via CT (Option 1).
        Assert.Equal(expected, svc.GetKoreIdType(id));
    }

    [Theory]
    [InlineData("KORE-STB-C0DA407176EA")]
    [InlineData("KORE-TD-252426FED0F3")]
    public void LegacyBankPaymentKoreIdGeneratesPaymentDisplayId(string legacy)
    {
        var svc = new KoreIdService();

        Assert.True(svc.ValidateKoreId(legacy));
        Assert.Equal(KoreIdType.Payment, svc.GetKoreIdType(legacy));

        var displayId = svc.GenerateDisplayId(legacy);
        Assert.Matches(DisplayRegex, displayId);
        Assert.Equal("22", displayId.Substring(6, 2));
        Assert.True(VerifyChecksum(displayId));
    }
}
