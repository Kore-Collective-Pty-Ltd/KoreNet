using System.Xml;
using Microsoft.Extensions.Logging;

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
            var xmlDoc = new XmlDocument();
            xmlDoc.LoadXml(xmlContent);

            var schemaErrors = await _schemaValidator.ValidateAsync(xmlContent, messageType);
            errors.AddRange(schemaErrors);

            if (messageType == "pacs.008" && !xmlContent.Contains("GrpHdr"))
            {
                errors.Add("Missing GrpHdr in pacs.008 message");
            }
        }
        catch (XmlException ex)
        {
            errors.Add($"Invalid XML: {ex.Message}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Unexpected error during validation of {MessageType}", messageType);
            errors.Add($"Validation error: {ex.Message}");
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
    public Task<List<string>> ValidateAsync(string xmlContent, string messageType)
    {
        var errors = new List<string>();
        
        
        if (xmlContent.Contains("INVALID_ELEMENT"))
        {
            errors.Add("Invalid element found in XML");
        }
        
        return Task.FromResult(errors); // Production: sync result wrapped
    }
}

public record ValidationResult(bool IsValid, List<string> Errors)
{
    public ValidationResult() : this(true, new List<string>()) { }
}
