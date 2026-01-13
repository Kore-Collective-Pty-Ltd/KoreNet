using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Sentinel.ForceClear.Domain.Models;

namespace Sentinel.ForceClear.Infrastructure.Adapters;

/// <summary>
/// Bank adapter interface for executing clearance actions
/// </summary>
public interface IBankAdapter
{
    string BankName { get; }
    Task<ActionResult> ExecuteActionAsync(ClearanceCommand command, ClearanceAction action);
    Task<bool> HealthCheckAsync();
}

/// <summary>
/// Bank adapter factory interface
/// </summary>
public interface IBankAdapterFactory
{
    IBankAdapter GetAdapter(string bankName);
    void RegisterAdapter(IBankAdapter adapter);
}

/// <summary>
/// Bank adapter factory implementation
/// </summary>
public class BankAdapterFactory : IBankAdapterFactory
{
    private readonly Dictionary<string, IBankAdapter> _adapters = new(StringComparer.OrdinalIgnoreCase);
    private readonly ILogger<BankAdapterFactory> _logger;
    private readonly IBankAdapter _mockAdapter;

    public BankAdapterFactory(ILogger<BankAdapterFactory> logger, MockBankAdapter mockAdapter)
    {
        _logger = logger;
        _mockAdapter = mockAdapter;
    }

    public IBankAdapter GetAdapter(string bankName)
    {
        if (_adapters.TryGetValue(bankName, out var adapter))
        {
            return adapter;
        }

        _logger.LogWarning("No adapter registered for bank {BankName}, using mock adapter", bankName);
        return _mockAdapter;
    }

    public void RegisterAdapter(IBankAdapter adapter)
    {
        _adapters[adapter.BankName] = adapter;
        _logger.LogInformation("Registered adapter for bank {BankName}", adapter.BankName);
    }
}

/// <summary>
/// Mock bank adapter for development and testing
/// Simulates: success, blocked-with-refusal, delayed
/// </summary>
public class MockBankAdapter : IBankAdapter
{
    private readonly ILogger<MockBankAdapter> _logger;
    private readonly Random _random = new();

    public string BankName => "mock";

    // Simulation mode: "success", "blocked", "delayed", "random"
    public string SimulationMode { get; set; } = "success";

    // Delay in milliseconds for "delayed" mode
    public int DelayMs { get; set; } = 5000;

    public MockBankAdapter(ILogger<MockBankAdapter> logger)
    {
        _logger = logger;
    }

    public async Task<ActionResult> ExecuteActionAsync(ClearanceCommand command, ClearanceAction action)
    {
        _logger.LogInformation("Mock adapter executing action {Action} for command {CommandId}, mode={Mode}",
            action, command.CommandId, SimulationMode);

        var mode = SimulationMode;
        if (mode == "random")
        {
            var modes = new[] { "success", "blocked", "delayed" };
            mode = modes[_random.Next(modes.Length)];
        }

        switch (mode)
        {
            case "success":
                return new ActionResult
                {
                    Action = action,
                    Success = true,
                    AdapterAck = $"MOCK-ACK-{Guid.NewGuid():N}"
                };

            case "blocked":
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = "Mock adapter simulating blocked clearance - bank refused action"
                };

            case "delayed":
                await Task.Delay(DelayMs);
                return new ActionResult
                {
                    Action = action,
                    Success = true,
                    AdapterAck = $"MOCK-DELAYED-ACK-{Guid.NewGuid():N}"
                };

            default:
                return new ActionResult
                {
                    Action = action,
                    Success = true,
                    AdapterAck = $"MOCK-ACK-{Guid.NewGuid():N}"
                };
        }
    }

    public Task<bool> HealthCheckAsync()
    {
        return Task.FromResult(true);
    }
}

/// <summary>
/// Base class for real bank adapters
/// </summary>
public abstract class BaseBankAdapter : IBankAdapter
{
    protected readonly ILogger _logger;
    protected readonly HttpClient _httpClient;

    public abstract string BankName { get; }

    protected BaseBankAdapter(ILogger logger, HttpClient httpClient)
    {
        _logger = logger;
        _httpClient = httpClient;
    }

    public abstract Task<ActionResult> ExecuteActionAsync(ClearanceCommand command, ClearanceAction action);

    public virtual async Task<bool> HealthCheckAsync()
    {
        try
        {
            var response = await _httpClient.GetAsync("/health");
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }
}

/// <summary>
/// FNB bank adapter
/// </summary>
public class FnbBankAdapter : BaseBankAdapter
{
    public override string BankName => "fnb";

    public FnbBankAdapter(ILogger<FnbBankAdapter> logger, HttpClient httpClient)
        : base(logger, httpClient)
    {
    }

    public override async Task<ActionResult> ExecuteActionAsync(ClearanceCommand command, ClearanceAction action)
    {
        _logger.LogInformation("FNB adapter executing action {Action} for command {CommandId}", action, command.CommandId);

        try
        {
            // Real implementation would call FNB API
            // For now, simulate success
            await Task.Delay(100); // Simulate API call

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = $"FNB-ACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FNB adapter error executing action {Action}", action);
            return new ActionResult
            {
                Action = action,
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }
}

/// <summary>
/// ABSA bank adapter
/// </summary>
public class AbsaBankAdapter : BaseBankAdapter
{
    public override string BankName => "absa";

    public AbsaBankAdapter(ILogger<AbsaBankAdapter> logger, HttpClient httpClient)
        : base(logger, httpClient)
    {
    }

    public override async Task<ActionResult> ExecuteActionAsync(ClearanceCommand command, ClearanceAction action)
    {
        _logger.LogInformation("ABSA adapter executing action {Action} for command {CommandId}", action, command.CommandId);

        try
        {
            // Real implementation would call ABSA API
            await Task.Delay(100); // Simulate API call

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = $"ABSA-ACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ABSA adapter error executing action {Action}", action);
            return new ActionResult
            {
                Action = action,
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }
}

/// <summary>
/// Capitec bank adapter
/// </summary>
public class CapitecBankAdapter : BaseBankAdapter
{
    public override string BankName => "capitec";

    public CapitecBankAdapter(ILogger<CapitecBankAdapter> logger, HttpClient httpClient)
        : base(logger, httpClient)
    {
    }

    public override async Task<ActionResult> ExecuteActionAsync(ClearanceCommand command, ClearanceAction action)
    {
        _logger.LogInformation("Capitec adapter executing action {Action} for command {CommandId}", action, command.CommandId);

        try
        {
            // Real implementation would call Capitec API
            await Task.Delay(100); // Simulate API call

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = $"CAPITEC-ACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Capitec adapter error executing action {Action}", action);
            return new ActionResult
            {
                Action = action,
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }
}

/// <summary>
/// Nedbank adapter
/// </summary>
public class NedbankBankAdapter : BaseBankAdapter
{
    public override string BankName => "nedbank";

    public NedbankBankAdapter(ILogger<NedbankBankAdapter> logger, HttpClient httpClient)
        : base(logger, httpClient)
    {
    }

    public override async Task<ActionResult> ExecuteActionAsync(ClearanceCommand command, ClearanceAction action)
    {
        _logger.LogInformation("Nedbank adapter executing action {Action} for command {CommandId}", action, command.CommandId);

        try
        {
            // Real implementation would call Nedbank API
            await Task.Delay(100); // Simulate API call

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = $"NEDBANK-ACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Nedbank adapter error executing action {Action}", action);
            return new ActionResult
            {
                Action = action,
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }
}

/// <summary>
/// Investec bank adapter
/// </summary>
public class InvestecBankAdapter : BaseBankAdapter
{
    public override string BankName => "investec";

    public InvestecBankAdapter(ILogger<InvestecBankAdapter> logger, HttpClient httpClient)
        : base(logger, httpClient)
    {
    }

    public override async Task<ActionResult> ExecuteActionAsync(ClearanceCommand command, ClearanceAction action)
    {
        _logger.LogInformation("Investec adapter executing action {Action} for command {CommandId}", action, command.CommandId);

        try
        {
            // Real implementation would call Investec API
            await Task.Delay(100); // Simulate API call

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = $"INVESTEC-ACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Investec adapter error executing action {Action}", action);
            return new ActionResult
            {
                Action = action,
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }
}
