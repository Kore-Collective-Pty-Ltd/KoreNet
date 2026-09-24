namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Interface for the SLA engine.
/// Computes deadlines and detects breaches per Section B of the specification.
/// </summary>
public interface ISlaEngine
{
    /// <summary>
    /// Computes SLA deadlines based on bank profile and state entry time.
    /// </summary>
    /// <param name="bankCode">Bank code for profile lookup.</param>
    /// <param name="stateEnteredAt">Time when the current state was entered.</param>
    /// <returns>SLA deadlines for all breach types.</returns>
    Task<SlaDeadlines> ComputeDeadlinesAsync(string bankCode, DateTime stateEnteredAt);

    /// <summary>
    /// Checks if any SLA deadline has been breached.
    /// </summary>
    /// <param name="deadlines">SLA deadlines to check.</param>
    /// <param name="currentState">Current transaction state.</param>
    /// <returns>Breach information if breached, null otherwise.</returns>
    SlaBreachInfo? CheckForBreach(SlaDeadlines deadlines, string currentState);

    /// <summary>
    /// Gets the applicable SLA type for a given state.
    /// </summary>
    /// <param name="state">Transaction state.</param>
    /// <returns>SLA type that applies to this state.</returns>
    string? GetApplicableSlaType(string state);
}

/// <summary>
/// SLA deadline information.
/// </summary>
public class SlaDeadlines
{
    public DateTime? ProviderAckDeadline { get; set; }
    public DateTime? BankCreditDeadline { get; set; }
    public DateTime? StatementDeadline { get; set; }
    public DateTime? ResolutionDeadline { get; set; }
}

/// <summary>
/// SLA breach information.
/// </summary>
public class SlaBreachInfo
{
    public string BreachType { get; set; } = string.Empty;
    public DateTime Deadline { get; set; }
    public DateTime BreachedAt { get; set; }
    public TimeSpan BreachDuration { get; set; }
}

/// <summary>
/// Implementation of the SLA engine.
/// </summary>
public class SlaEngine : ISlaEngine
{
    private readonly IOpsControlPlaneClient _opsClient;
    private readonly ILogger<SlaEngine> _logger;

    public static class SlaTypes
    {
        public const string PROVIDER_ACK = "PROVIDER_ACK";
        public const string BANK_CREDIT = "BANK_CREDIT";
        public const string STATEMENT = "STATEMENT";
        public const string RESOLUTION = "RESOLUTION";
    }

    public SlaEngine(IOpsControlPlaneClient opsClient, ILogger<SlaEngine> logger)
    {
        _opsClient = opsClient;
        _logger = logger;
    }

    public async Task<SlaDeadlines> ComputeDeadlinesAsync(string bankCode, DateTime stateEnteredAt)
    {
        try
        {
            var response = await _opsClient.ComputeSlaDeadlinesAsync(bankCode, stateEnteredAt);
            
            return new SlaDeadlines
            {
                ProviderAckDeadline = ParseDateTime(response.ProviderAckDeadline),
                BankCreditDeadline = ParseDateTime(response.BankCreditDeadline),
                StatementDeadline = ParseDateTime(response.StatementDeadline),
                ResolutionDeadline = ParseDateTime(response.ResolutionDeadline)
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to compute SLA deadlines for bank {BankCode}", bankCode);
            
            // Return default deadlines based on standard SLAs
            return new SlaDeadlines
            {
                ProviderAckDeadline = stateEnteredAt.AddMinutes(15),
                BankCreditDeadline = stateEnteredAt.AddHours(4),
                StatementDeadline = stateEnteredAt.AddHours(24),
                ResolutionDeadline = stateEnteredAt.AddHours(72)
            };
        }
    }

    public SlaBreachInfo? CheckForBreach(SlaDeadlines deadlines, string currentState)
    {
        var now = DateTime.UtcNow;
        var applicableSlaType = GetApplicableSlaType(currentState);

        if (applicableSlaType == null)
        {
            return null;
        }

        DateTime? deadline = applicableSlaType switch
        {
            SlaTypes.PROVIDER_ACK => deadlines.ProviderAckDeadline,
            SlaTypes.BANK_CREDIT => deadlines.BankCreditDeadline,
            SlaTypes.STATEMENT => deadlines.StatementDeadline,
            SlaTypes.RESOLUTION => deadlines.ResolutionDeadline,
            _ => null
        };

        if (deadline.HasValue && now > deadline.Value)
        {
            return new SlaBreachInfo
            {
                BreachType = applicableSlaType,
                Deadline = deadline.Value,
                BreachedAt = now,
                BreachDuration = now - deadline.Value
            };
        }

        return null;
    }

    public string? GetApplicableSlaType(string state)
    {
        return state switch
        {
            StateMachine.States.SENT => SlaTypes.PROVIDER_ACK,
            StateMachine.States.PROVIDER_ACKED => SlaTypes.BANK_CREDIT,
            StateMachine.States.BANK_CREDIT_OBSERVED or 
            StateMachine.States.BANK_DEBIT_OBSERVED => SlaTypes.STATEMENT,
            StateMachine.States.STATEMENT_CONFIRMED or 
            StateMachine.States.INTERNAL_POSTED => SlaTypes.STATEMENT,
            StateMachine.States.ESCALATED or 
            StateMachine.States.MISMATCH or 
            StateMachine.States.FROZEN => SlaTypes.RESOLUTION,
            _ => null
        };
    }

    private static DateTime? ParseDateTime(string? value)
    {
        if (string.IsNullOrEmpty(value))
        {
            return null;
        }

        if (DateTime.TryParse(value, out var result))
        {
            return result;
        }

        return null;
    }
}
