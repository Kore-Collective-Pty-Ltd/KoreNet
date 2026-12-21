using System.Xml;
using System.Xml.Schema;
using System.Text.RegularExpressions;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Kore.ISO20022.Validation;

public interface IMessageValidator
{
    Task<ValidationResult> ValidateAsync(string xmlContent, string messageType);
}

public class IsoMessageValidator : IMessageValidator
{
    private readonly ISchemaValidator _schemaValidator;
    private readonly ILogger<IsoMessageValidator> _logger;

    public IsoMessageValidator(ISchemaValidator schemaValidator, ILogger<IsoMessageValidator> logger)
    {
        _schemaValidator = schemaValidator;
        _logger = logger;
    }

    public async Task<ValidationResult> ValidateAsync(string xmlContent, string messageType)
    {
        var errors = new List<string>();

        try
        {
            var schemaErrors = await _schemaValidator.ValidateAsync(xmlContent, messageType);
            errors.AddRange(schemaErrors);
        }
        catch (Exception)
        {
            _logger.LogError("ISO validation failed; source=iso-message-validator severity=HIGH correlationId={CorrelationId} timestampUtc={TimestampUtc}",
                System.Diagnostics.Activity.Current?.TraceId.ToString() ?? "unavailable", DateTimeOffset.UtcNow);
            errors.Add("Schema validation could not be completed.");
        }

        return new ValidationResult(!errors.Any(), errors);
    }
}

public interface ISchemaValidator
{
    Task<List<string>> ValidateAsync(string xmlContent, string messageType);
}

public class XmlSchemaValidator : ISchemaValidator
{
    public const int MaxDocumentCharacters = 2 * 1024 * 1024;
    private readonly string _schemaDirectory;
    private readonly bool _enabled;
    private readonly Dictionary<string, string> _schemaVersions;
    private static readonly Regex VersionFormat = new(@"\A[a-z]{4}\.[0-9]{3}\.[0-9]{3}\.[0-9]{2}\z", RegexOptions.CultureInvariant);
    private const string NamespacePrefix = "urn:iso:std:iso:20022:tech:xsd:";

    public XmlSchemaValidator() : this(Options.Create(new Iso20022Options())) { }

    public XmlSchemaValidator(IOptions<Iso20022Options> options)
    {
        ArgumentNullException.ThrowIfNull(options);
        _enabled = options.Value.SchemaValidationEnabled;
        _schemaDirectory = options.Value.SchemaDirectory;
        _schemaVersions = new Dictionary<string, string>(options.Value.SchemaVersions, StringComparer.Ordinal);
    }

    public Task<List<string>> ValidateAsync(string xmlContent, string messageType)
    {
        var errors = Validate(xmlContent, messageType);
        return Task.FromResult(errors);
    }

    private List<string> Validate(string xmlContent, string messageType)
    {
        if (!_enabled) return ["Schema validation is disabled; message acceptance is refused."];
        if (string.IsNullOrWhiteSpace(messageType) || !_schemaVersions.TryGetValue(messageType, out var version) ||
            version is null || !VersionFormat.IsMatch(version) ||
            (messageType != version && messageType != version[..8]))
            return ["Message type has no approved schema version."];
        if (string.IsNullOrWhiteSpace(xmlContent) || xmlContent.Length > MaxDocumentCharacters)
            return ["XML input is empty or exceeds the validation limit."];
        if (string.IsNullOrWhiteSpace(_schemaDirectory)) return ["Schema directory is not configured."];

        var phase = "schema";
        try
        {
            var schemaPath = Path.Combine(Path.GetFullPath(_schemaDirectory, AppContext.BaseDirectory), version + ".xsd");
            if (!File.Exists(schemaPath)) return ["Approved local schema is unavailable."];
            if (new FileInfo(schemaPath).Length > MaxDocumentCharacters)
                return ["Approved local schema exceeds the validation limit."];

            var errors = new List<string>();
            using var schemaReader = XmlReader.Create(schemaPath, ReaderSettings());
            var schema = XmlSchema.Read(schemaReader, (_, _) => AddError(errors, "Approved local schema is invalid."));
            if (schema is null || schema.TargetNamespace != NamespacePrefix + version)
                return ["Approved schema namespace does not match the pinned message version."];
            if (schema.Includes.Count != 0)
                return ["Schema imports, includes and redefinitions are not supported; supply an approved self-contained schema."];
            if (errors.Count != 0) return errors;

            var schemas = new XmlSchemaSet { XmlResolver = null };
            schemas.ValidationEventHandler += (_, _) => AddError(errors, "Approved local schema failed compilation.");
            schemas.Add(schema);
            schemas.Compile();
            if (errors.Count != 0) return errors;
            if (!schemas.GlobalElements.Contains(new XmlQualifiedName("Document", NamespacePrefix + version)))
                return ["Approved schema does not declare the message Document element."];

            phase = "document";
            var settings = ReaderSettings();
            settings.ValidationType = ValidationType.Schema;
            settings.Schemas = schemas;
            settings.ValidationFlags = XmlSchemaValidationFlags.ProcessIdentityConstraints | XmlSchemaValidationFlags.ReportValidationWarnings;
            settings.ValidationEventHandler += (_, _) => AddError(errors, "XML does not conform to the approved schema.");
            using var reader = XmlReader.Create(new StringReader(xmlContent), settings);
            if (reader.MoveToContent() != XmlNodeType.Element || reader.LocalName != "Document" || reader.NamespaceURI != NamespacePrefix + version)
                return ["XML Document namespace does not match the pinned message version."];
            while (reader.Read()) { }
            return errors;
        }
        catch (XmlSchemaException)
        {
            return [phase == "schema" ? "Approved local schema is invalid." : "XML does not conform to the approved schema."];
        }
        catch (XmlException)
        {
            return [phase == "schema" ? "Approved local schema is not valid XML." : "XML is malformed or contains prohibited constructs."];
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        {
            return ["Approved local schema could not be loaded."];
        }
    }

    private static XmlReaderSettings ReaderSettings() => new()
    {
        DtdProcessing = DtdProcessing.Prohibit,
        XmlResolver = null,
        MaxCharactersInDocument = MaxDocumentCharacters,
        MaxCharactersFromEntities = 1024,
    };

    private static void AddError(List<string> errors, string message)
    {
        if (!errors.Contains(message)) errors.Add(message);
    }
}

public record ValidationResult(bool IsValid, List<string> Errors)
{
    public ValidationResult() : this(true, new List<string>()) { }
}
