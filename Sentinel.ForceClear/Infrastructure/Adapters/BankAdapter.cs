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

    public BankAdapterFactory(ILogger<BankAdapterFactory> logger)
    {
        _logger = logger;
    }

    public IBankAdapter GetAdapter(string bankName)
    {
        if (_adapters.TryGetValue(bankName, out var adapter))
        {
            return adapter;
        }

        _logger.LogError("PRODUCTION ERROR: No adapter registered for bank {BankName}. All bank adapters must be explicitly registered.", bankName);
        throw new InvalidOperationException($"No adapter registered for bank {bankName}. Production mode requires explicit adapter registration.");
    }

    public void RegisterAdapter(IBankAdapter adapter)
    {
        _adapters[adapter.BankName] = adapter;
        _logger.LogInformation("Registered adapter for bank {BankName}", adapter.BankName);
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
            var requestBody = new
            {
                commandId = command.CommandId,
                action = action.ToString(),
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var content = new StringContent(
                System.Text.Json.JsonSerializer.Serialize(requestBody),
                System.Text.Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync("/api/v1/clearance/execute", content);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("FNB API returned {StatusCode}: {Error}", response.StatusCode, errorContent);
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = $"FNB API error {response.StatusCode}: {errorContent}"
                };
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(responseContent);
            
            var ackId = result.TryGetProperty("ackId", out var ackElement) 
                ? ackElement.GetString() 
                : result.TryGetProperty("acknowledgementId", out var ackIdElement) 
                    ? ackIdElement.GetString() 
                    : null;

            if (string.IsNullOrEmpty(ackId))
            {
                _logger.LogError("FNB API response missing acknowledgement ID");
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = "FNB API response missing acknowledgement ID"
                };
            }

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = ackId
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
            var requestBody = new
            {
                commandId = command.CommandId,
                action = action.ToString(),
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var content = new StringContent(
                System.Text.Json.JsonSerializer.Serialize(requestBody),
                System.Text.Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync("/api/v1/clearance/execute", content);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("ABSA API returned {StatusCode}: {Error}", response.StatusCode, errorContent);
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = $"ABSA API error {response.StatusCode}: {errorContent}"
                };
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(responseContent);
            
            var ackId = result.TryGetProperty("ackId", out var ackElement) 
                ? ackElement.GetString() 
                : result.TryGetProperty("acknowledgementId", out var ackIdElement) 
                    ? ackIdElement.GetString() 
                    : null;

            if (string.IsNullOrEmpty(ackId))
            {
                _logger.LogError("ABSA API response missing acknowledgement ID");
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = "ABSA API response missing acknowledgement ID"
                };
            }

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = ackId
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
            var requestBody = new
            {
                commandId = command.CommandId,
                action = action.ToString(),
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var content = new StringContent(
                System.Text.Json.JsonSerializer.Serialize(requestBody),
                System.Text.Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync("/api/v1/clearance/execute", content);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Capitec API returned {StatusCode}: {Error}", response.StatusCode, errorContent);
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = $"Capitec API error {response.StatusCode}: {errorContent}"
                };
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(responseContent);
            
            var ackId = result.TryGetProperty("ackId", out var ackElement) 
                ? ackElement.GetString() 
                : result.TryGetProperty("acknowledgementId", out var ackIdElement) 
                    ? ackIdElement.GetString() 
                    : null;

            if (string.IsNullOrEmpty(ackId))
            {
                _logger.LogError("Capitec API response missing acknowledgement ID");
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = "Capitec API response missing acknowledgement ID"
                };
            }

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = ackId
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
            var requestBody = new
            {
                commandId = command.CommandId,
                action = action.ToString(),
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var content = new StringContent(
                System.Text.Json.JsonSerializer.Serialize(requestBody),
                System.Text.Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync("/api/v1/clearance/execute", content);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Nedbank API returned {StatusCode}: {Error}", response.StatusCode, errorContent);
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = $"Nedbank API error {response.StatusCode}: {errorContent}"
                };
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(responseContent);
            
            var ackId = result.TryGetProperty("ackId", out var ackElement) 
                ? ackElement.GetString() 
                : result.TryGetProperty("acknowledgementId", out var ackIdElement) 
                    ? ackIdElement.GetString() 
                    : null;

            if (string.IsNullOrEmpty(ackId))
            {
                _logger.LogError("Nedbank API response missing acknowledgement ID");
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = "Nedbank API response missing acknowledgement ID"
                };
            }

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = ackId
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
            var requestBody = new
            {
                commandId = command.CommandId,
                action = action.ToString(),
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var content = new StringContent(
                System.Text.Json.JsonSerializer.Serialize(requestBody),
                System.Text.Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync("/api/v1/clearance/execute", content);
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Investec API returned {StatusCode}: {Error}", response.StatusCode, errorContent);
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = $"Investec API error {response.StatusCode}: {errorContent}"
                };
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(responseContent);
            
            var ackId = result.TryGetProperty("ackId", out var ackElement) 
                ? ackElement.GetString() 
                : result.TryGetProperty("acknowledgementId", out var ackIdElement) 
                    ? ackIdElement.GetString() 
                    : null;

            if (string.IsNullOrEmpty(ackId))
            {
                _logger.LogError("Investec API response missing acknowledgement ID");
                return new ActionResult
                {
                    Action = action,
                    Success = false,
                    ErrorMessage = "Investec API response missing acknowledgement ID"
                };
            }

            return new ActionResult
            {
                Action = action,
                Success = true,
                AdapterAck = ackId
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
