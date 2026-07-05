using Xunit;
using KoreMessages.Core.Pipeline;
using KoreMessages.Core.SchemaRegistry;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreMessages.UnitTests;

public class MessagingConformanceTests
{
    private readonly IngestPipeline _pipeline;

    public MessagingConformanceTests()
    {
        _pipeline = new IngestPipeline(NullLogger<IngestPipeline>.Instance);
    }

    [Fact]
    public void Ingest_ValidMt103_Succeeds()
    {
        var payload = "{\"SenderReference\": \"REF001\", \"BeneficiaryCustomer\": \"CUST1\", \"Amount\": 1000}";
        var envelope = _pipeline.Process(payload, "SWIFT.MT103");
        Assert.Equal("Validated", envelope.Status);
        Assert.NotEmpty(envelope.CanonicalHash);
    }

    [Fact]
    public void Ingest_ValidPacs008_Succeeds()
    {
        var payload = "{\"GrpHdr\": {\"MsgId\": \"MSG001\"}, \"CdtTrfTxInf\": {}}";
        var envelope = _pipeline.Process(payload, "ISO20022.pacs.008");
        Assert.Equal("Validated", envelope.Status);
    }

    [Fact]
    public void Ingest_UnknownSchema_FailsClosed()
    {
        Assert.Throws<InvalidOperationException>(() =>
            _pipeline.Process("{}", "UNKNOWN.SCHEMA"));
    }

    [Fact]
    public void Ingest_DeterministicHash()
    {
        var payload = "{\"b\": 2, \"a\": 1}";
        var e1 = _pipeline.Process(payload, "SWIFT.MT103");
        var e2 = _pipeline.Process(payload, "SWIFT.MT103");
        Assert.Equal(e1.CanonicalHash, e2.CanonicalHash);
    }

    [Fact]
    public void SchemaRegistry_ContainsExpectedSchemas()
    {
        Assert.Contains("SWIFT.MT103", KnownSchemas.All.Keys);
        Assert.Contains("ISO20022.pacs.008", KnownSchemas.All.Keys);
        Assert.Contains("ISO20022.camt.053", KnownSchemas.All.Keys);
        Assert.Contains("FIX.4.4", KnownSchemas.All.Keys);
        Assert.Contains("FpML.5.12", KnownSchemas.All.Keys);
    }
}
