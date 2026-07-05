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

            return await ProcessValidatedMessageAsync(messageXml, messageType);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to process ISO 20022 message of type {MessageType}", messageType);
            return ProcessingResult.Failure($"Processing error: {ex.Message}");
        }
    }

    private Task<ProcessingResult> ProcessValidatedMessageAsync(string messageXml, string messageType)
    {
        return Task.FromResult(ProcessingResult.Success($"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"));
    }
}

public record ProcessingResult(bool IsSuccess, string Message, string TransactionId)
{
    public static ProcessingResult Success(string transactionId) => new(true, "Processing completed", transactionId);
    public static ProcessingResult Failure(string error) => new(false, error, string.Empty);
}
