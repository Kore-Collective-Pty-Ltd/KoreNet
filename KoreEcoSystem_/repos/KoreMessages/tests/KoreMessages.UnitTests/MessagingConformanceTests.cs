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
        var payload = "{\"Amount\":1000,\"BeneficiaryCustomer\":\"CUST1\",\"SenderReference\":\"REF001\",\"b\":2,\"a\":1}";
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

    [Fact]
    public void Ingest_MissingRequiredField_FailsClosed()
    {
        Assert.Throws<InvalidOperationException>(() =>
            _pipeline.Process("{\"SenderReference\":\"REF001\",\"BeneficiaryCustomer\":\"CUST1\"}", "SWIFT.MT103"));
    }

    [Fact]
    public void Ingest_WrongFieldType_FailsClosed()
    {
        Assert.Throws<InvalidOperationException>(() =>
            _pipeline.Process("{\"SenderReference\":\"REF001\",\"BeneficiaryCustomer\":\"CUST1\",\"Amount\":\"1000\"}", "SWIFT.MT103"));
    }

    [Fact]
    public void Ingest_MissingNestedRequiredPath_FailsClosed()
    {
        Assert.Throws<InvalidOperationException>(() =>
            _pipeline.Process("{\"GrpHdr\":{},\"CdtTrfTxInf\":{}}", "ISO20022.pacs.008"));
    }

    [Fact]
    public void Registry_RemovingRequiredField_IsRejected()
    {
        var incompatible = KnownSchemas.Mt103 with
        {
            Version = "1.1",
            PreviousVersion = "1.0",
            RequiredFields = new[] { "SenderReference", "BeneficiaryCustomer" }
        };

        Assert.Throws<InvalidOperationException>(() =>
            new CanonicalSchemaRegistry([KnownSchemas.Mt103, incompatible]));
    }

    [Fact]
    public void Registry_CompatibleVersionHasDeterministicDigestAndOwner()
    {
        var compatible = KnownSchemas.Mt103 with
        {
            Version = "1.1",
            PreviousVersion = "1.0",
            FieldConstraints = [.. KnownSchemas.Mt103.FieldConstraints,
                new SchemaFieldConstraint("UETR", System.Text.Json.JsonValueKind.String, Required: false)]
        };
        var reordered = compatible with
        {
            RequiredFields = compatible.RequiredFields.Reverse().ToArray()
        };

        var registry = new CanonicalSchemaRegistry([KnownSchemas.Mt103, compatible]);

        Assert.Equal("1.1", registry.Resolve("SWIFT.MT103").Version);
        Assert.Equal("payments", registry.Resolve("SWIFT.MT103").DomainOwner);
        Assert.Equal(compatible.SchemaSha256, reordered.SchemaSha256);
    }

    [Fact]
    public void Registry_AddingRequiredField_IsRejected()
    {
        var incompatible = KnownSchemas.Mt103 with
        {
            Version = "1.1",
            PreviousVersion = "1.0",
            RequiredFields = [.. KnownSchemas.Mt103.RequiredFields, "UETR"],
            FieldConstraints = [.. KnownSchemas.Mt103.FieldConstraints,
                new SchemaFieldConstraint("UETR", System.Text.Json.JsonValueKind.String)]
        };

        Assert.Throws<InvalidOperationException>(() =>
            new CanonicalSchemaRegistry([KnownSchemas.Mt103, incompatible]));
    }

    [Fact]
    public void Registry_UnlinkedHigherVersion_IsRejected()
    {
        var unlinked = KnownSchemas.Mt103 with { Version = "2.0", PreviousVersion = null };

        Assert.Throws<InvalidOperationException>(() =>
            new CanonicalSchemaRegistry([KnownSchemas.Mt103, unlinked]));
    }

    [Fact]
    public void Registry_ChangingExistingFieldType_IsRejected()
    {
        var incompatible = KnownSchemas.Mt103 with
        {
            Version = "1.1",
            PreviousVersion = "1.0",
            FieldConstraints = KnownSchemas.Mt103.FieldConstraints
                .Select(constraint => constraint.JsonPath == "Amount"
                    ? constraint with { ExpectedKind = System.Text.Json.JsonValueKind.String }
                    : constraint)
                .ToArray()
        };

        Assert.Throws<InvalidOperationException>(() =>
            new CanonicalSchemaRegistry([KnownSchemas.Mt103, incompatible]));
    }
}
