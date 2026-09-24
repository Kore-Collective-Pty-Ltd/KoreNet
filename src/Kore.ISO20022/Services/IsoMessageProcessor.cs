using Kore.ISO20022.Validation;
using Microsoft.Extensions.Logging;

namespace Kore.ISO20022.Services;

public interface IIsoMessageProcessor
{
    Task<ProcessingResult> ProcessMessageAsync(string messageXml, string messageType);
}

public class IsoMessageProcessor : IIsoMessageProcessor
{
    private readonly IMessageValidator _validator;
    private readonly ILogger<IsoMessageProcessor> _logger;

    public IsoMessageProcessor(IMessageValidator validator, ILogger<IsoMessageProcessor> logger)
    {
        _validator = validator;
        _logger = logger;
    }

    public async Task<ProcessingResult> ProcessMessageAsync(string messageXml, string messageType)
    {
        try
        {
            var validationResult = await _validator.ValidateAsync(messageXml, messageType);
            if (!validationResult.IsValid)
            {
                return ProcessingResult.Failure($"Schema validation failed: {string.Join(", ", validationResult.Errors)}");
            }

            return ProcessingResult.Failure("Schema validation passed, but no ISO message processing adapter is configured. No submission was performed.");
        }
        catch (Exception)
        {
            _logger.LogError("ISO processing failed; source=iso-message-processor severity=HIGH correlationId={CorrelationId} timestampUtc={TimestampUtc}",
                System.Diagnostics.Activity.Current?.TraceId.ToString() ?? "unavailable", DateTimeOffset.UtcNow);
            return ProcessingResult.Failure("ISO message processing could not be completed.");
        }
    }
}

public record ProcessingResult(bool IsSuccess, string Message, string TransactionId)
{
    public static ProcessingResult Success(string transactionId) => new(true, "Processing completed", transactionId);
    public static ProcessingResult Failure(string error) => new(false, error, string.Empty);
}
