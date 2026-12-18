using Kore.ISO20022;
using Kore.ISO20022.Validation;
using Kore.ISO20022.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class IsoSchemaValidationTests : IDisposable
{
    private const string Version = "pacs.008.001.08";
    private const string Namespace = "urn:iso:std:iso:20022:tech:xsd:" + Version;
    private readonly string _directory = Path.Combine(Path.GetTempPath(), "synthetic-iso-schema-tests-" + Guid.NewGuid().ToString("N"));
    private const string SyntheticSchema = """
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
          targetNamespace="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"
          xmlns:t="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08" elementFormDefault="qualified">
          <xs:element name="Document">
            <xs:complexType><xs:sequence>
              <xs:element name="FIToFICstmrCdtTrf">
                <xs:complexType><xs:sequence>
                  <xs:element name="GrpHdr">
                    <xs:complexType><xs:sequence>
                      <xs:element name="MsgId" type="xs:string" />
                      <xs:element name="NbOfTxs" type="xs:positiveInteger" />
                    </xs:sequence></xs:complexType>
                  </xs:element>
                </xs:sequence></xs:complexType>
              </xs:element>
            </xs:sequence></xs:complexType>
          </xs:element>
        </xs:schema>
        """;

    public IsoSchemaValidationTests() => Directory.CreateDirectory(_directory);
    public void Dispose() => Directory.Delete(_directory, recursive: true);

    private static string Document(string id = "synthetic-message", string count = "1") =>
        $"<Document xmlns=\"{Namespace}\"><FIToFICstmrCdtTrf><GrpHdr><MsgId>{id}</MsgId><NbOfTxs>{count}</NbOfTxs></GrpHdr></FIToFICstmrCdtTrf></Document>";

    private Iso20022Options Settings(bool enabled = true) => new()
    {
        SchemaDirectory = _directory, SchemaValidationEnabled = enabled,
        SchemaVersions = new Dictionary<string, string> { ["pacs.008"] = Version, [Version] = Version },
    };

    private XmlSchemaValidator Validator(string? schema = SyntheticSchema)
    {
        if (schema is not null) File.WriteAllText(Path.Combine(_directory, Version + ".xsd"), schema);
        return new XmlSchemaValidator(Options.Create(Settings()));
    }

    [Theory]
    [InlineData("pacs.008")]
    [InlineData(Version)]
    public async Task Pinned_synthetic_schema_validates_required_structure_and_ignores_keyword_text(string type)
    {
        var result = await Validator().ValidateAsync(Document("INVALID_ELEMENT"), type);
        Assert.Empty(result);
    }

    [Theory]
    [InlineData("0")]
    [InlineData("-1")]
    [InlineData("not-an-integer")]
    public async Task Xsd_data_type_errors_are_rejected_and_redacted(string count)
    {
        var errors = await Validator().ValidateAsync(Document("private-fixture-id", count), "pacs.008");
        Assert.NotEmpty(errors);
        Assert.All(errors, error => Assert.DoesNotContain("private-fixture-id", error));
        Assert.Single(errors);
    }

    [Fact]
    public async Task Comment_cannot_substitute_for_required_group_header()
    {
        var xml = $"<Document xmlns=\"{Namespace}\"><FIToFICstmrCdtTrf><!-- GrpHdr --></FIToFICstmrCdtTrf></Document>";
        var result = await new IsoMessageValidator(Validator(), NullLogger<IsoMessageValidator>.Instance).ValidateAsync(xml, "pacs.008");
        Assert.False(result.IsValid);
    }

    [Fact]
    public async Task Commented_valid_elements_cannot_satisfy_required_synthetic_schema_structure()
    {
        var validator = Validator();
        var xml = Document();
        Assert.Empty(await validator.ValidateAsync(xml, "pacs.008"));

        var commented = xml.Replace("<FIToFICstmrCdtTrf>", "<!-- <FIToFICstmrCdtTrf>")
            .Replace("</FIToFICstmrCdtTrf>", "</FIToFICstmrCdtTrf> -->");
        var errors = await validator.ValidateAsync(commented, "pacs.008");

        Assert.Equal("XML does not conform to the approved schema.", Assert.Single(errors));
    }

    [Fact]
    public async Task Unknown_elements_wrong_roots_and_wrong_namespaces_are_rejected()
    {
        var validator = Validator();
        Assert.NotEmpty(await validator.ValidateAsync(Document().Replace("<GrpHdr>", "<Unknown/><GrpHdr>"), "pacs.008"));
        Assert.NotEmpty(await validator.ValidateAsync(Document().Replace("Document", "NotDocument"), "pacs.008"));
        Assert.NotEmpty(await validator.ValidateAsync(Document().Replace(Namespace, "urn:wrong"), "pacs.008"));
        Assert.NotEmpty(await validator.ValidateAsync(Document().Replace("<GrpHdr>", "<GrpHdr xmlns=\"urn:wrong\">"), "pacs.008"));
    }

    [Fact]
    public async Task Missing_unmapped_and_disabled_schemas_fail_closed()
    {
        Assert.NotEmpty(await Validator(null).ValidateAsync(Document(), "pacs.008"));
        Assert.NotEmpty(await new XmlSchemaValidator().ValidateAsync(Document(), "pacs.008"));
        Assert.NotEmpty(await new XmlSchemaValidator(Options.Create(Settings(false))).ValidateAsync(Document(), "pacs.008"));
        Assert.NotEmpty(await Validator().ValidateAsync(Document(), "pacs.009"));
    }

    [Theory]
    [InlineData("../pacs.008.001.08")]
    [InlineData("pacs.008.001.08/other")]
    [InlineData("pacs.009.001.08")]
    [InlineData("https://example.test/schema")]
    [InlineData("pacs.008.001.08\n")]
    public async Task Invalid_version_mapping_never_selects_a_schema(string version)
    {
        var settings = Settings();
        settings.SchemaVersions["pacs.008"] = version;
        var errors = await new XmlSchemaValidator(Options.Create(settings)).ValidateAsync(Document(), "pacs.008");
        Assert.Equal("Message type has no approved schema version.", Assert.Single(errors));
    }

    [Fact]
    public async Task Dtd_and_external_entities_in_message_or_schema_are_rejected()
    {
        var validator = Validator();
        var dtd = "<!DOCTYPE Document [<!ENTITY secret SYSTEM 'file:///not-allowed-private-fixture'>]>";
        Assert.NotEmpty(await validator.ValidateAsync(dtd + Document("&secret;"), "pacs.008"));
        var schema = "<!DOCTYPE schema [<!ENTITY secret SYSTEM 'https://example.invalid/not-allowed'>]>" + SyntheticSchema;
        var errors = await Validator(schema).ValidateAsync(Document(), "pacs.008");
        Assert.NotEmpty(errors);
        Assert.All(errors, error => Assert.DoesNotContain("not-allowed", error));
    }

    [Fact]
    public async Task Message_schema_location_cannot_override_pinned_schema()
    {
        var validator = Validator();
        var xml = Document().Replace("<Document ", "<Document xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\" xsi:schemaLocation=\"" + Namespace + " https://example.invalid/untrusted.xsd\" ");
        Assert.Empty(await validator.ValidateAsync(xml, "pacs.008"));
        Assert.NotEmpty(await validator.ValidateAsync(xml.Replace("<NbOfTxs>1", "<NbOfTxs>invalid"), "pacs.008"));
    }

    [Theory]
    [InlineData("include", "schemaLocation=\"https://example.invalid/not-allowed.xsd\"")]
    [InlineData("import", "namespace=\"urn:external\" schemaLocation=\"file:///not-allowed.xsd\"")]
    [InlineData("redefine", "schemaLocation=\"not-allowed.xsd\"")]
    public async Task Schema_dependencies_are_explicitly_refused(string element, string attributes)
    {
        var schema = SyntheticSchema.Replace("<xs:element name=\"Document\">", $"<xs:{element} {attributes}/><xs:element name=\"Document\">");
        var errors = await Validator(schema).ValidateAsync(Document(), "pacs.008");
        Assert.Contains(errors, error => error.Contains("not supported", StringComparison.Ordinal));
    }

    [Fact]
    public async Task Malformed_schema_wrong_target_namespace_and_missing_document_are_rejected()
    {
        Assert.NotEmpty(await Validator("<broken").ValidateAsync(Document(), "pacs.008"));
        Assert.NotEmpty(await Validator(SyntheticSchema.Replace(Namespace, "urn:wrong")).ValidateAsync(Document(), "pacs.008"));
        Assert.NotEmpty(await Validator(SyntheticSchema.Replace("name=\"Document\"", "name=\"Other\"")).ValidateAsync(Document(), "pacs.008"));
        Assert.NotEmpty(await Validator(SyntheticSchema.Replace("xs:positiveInteger", "xs:NotARealType")).ValidateAsync(Document(), "pacs.008"));
    }

    [Fact]
    public async Task Empty_malformed_and_oversized_inputs_are_rejected()
    {
        var validator = Validator();
        Assert.NotEmpty(await validator.ValidateAsync("", "pacs.008"));
        Assert.NotEmpty(await validator.ValidateAsync(null!, "pacs.008"));
        Assert.NotEmpty(await validator.ValidateAsync("<broken", "pacs.008"));
        Assert.NotEmpty(await validator.ValidateAsync(new string('x', XmlSchemaValidator.MaxDocumentCharacters + 1), "pacs.008"));
    }

    [Fact]
    public async Task Existing_dependency_injection_uses_configured_validator()
    {
        File.WriteAllText(Path.Combine(_directory, Version + ".xsd"), SyntheticSchema);
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Iso20022:SchemaDirectory"] = _directory,
            ["Iso20022:SchemaVersions:pacs.008"] = Version,
        }).Build();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddIso20022Services(configuration);
        using var provider = services.BuildServiceProvider();
        var validator = provider.GetRequiredService<IMessageValidator>();
        Assert.True((await validator.ValidateAsync(Document(), "pacs.008")).IsValid);
        Assert.False((await validator.ValidateAsync(Document(count: "invalid"), "pacs.008")).IsValid);
    }

    [Fact]
    public async Task Schema_acceptance_does_not_fabricate_processing_or_transaction_ids()
    {
        var validator = new IsoMessageValidator(Validator(), NullLogger<IsoMessageValidator>.Instance);
        var processor = new IsoMessageProcessor(validator, NullLogger<IsoMessageProcessor>.Instance);
        var valid = await processor.ProcessMessageAsync(Document(), "pacs.008");
        Assert.False(valid.IsSuccess);
        Assert.Equal(string.Empty, valid.TransactionId);
        Assert.Contains("No submission was performed", valid.Message);
        var invalid = await processor.ProcessMessageAsync(Document(count: "invalid"), "pacs.008");
        Assert.False(invalid.IsSuccess);
        Assert.Equal(string.Empty, invalid.TransactionId);
        Assert.Contains("Schema validation failed", invalid.Message);
    }

    private sealed class ThrowingSchema : ISchemaValidator
    {
        public Task<List<string>> ValidateAsync(string xmlContent, string messageType) =>
            throw new IOException("private-schema-path private-account-data");
    }

    [Fact]
    public async Task Unexpected_schema_errors_do_not_return_private_details()
    {
        var validator = new IsoMessageValidator(new ThrowingSchema(), NullLogger<IsoMessageValidator>.Instance);
        var result = await validator.ValidateAsync(Document(), "pacs.008");
        Assert.False(result.IsValid);
        Assert.DoesNotContain("private", Assert.Single(result.Errors));
    }
}