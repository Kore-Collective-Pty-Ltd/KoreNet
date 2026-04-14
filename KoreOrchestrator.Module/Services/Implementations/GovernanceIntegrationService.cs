using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class GovernanceIntegrationService : FabricIntegrationBase, IGovernanceIntegrationService
{
    public GovernanceIntegrationService(
        IConfiguration configuration,
        ILogger<GovernanceIntegrationService> logger)
        : base(
            "Governance",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<GovernanceResponse> ValidateGovernanceAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                proposal_id = request.ProposalId,
                proposal_type = request.ProposalType,
                proposal_data = request.ProposalData,
                operation = "validate_governance",
                service_type = "GOVERNANCE"
            };

            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            
            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{fabricEndpoint}/governance/validate", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("Governance validation completed for ProposalId {ProposalId}", request.ProposalId);
                return new GovernanceResponse
                {
                    ProposalId = request.ProposalId,
                    Status = "VALIDATED",
                    VotesFor = 0,
                    VotesAgainst = 0
                };
            }
            
            _logger.LogWarning("Governance validation returned {StatusCode} for ProposalId {ProposalId}", response.StatusCode, request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "FAILED" };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Governance validation failed for ProposalId {ProposalId}", request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "ERROR" };
        }
    }

    public async Task<GovernanceResponse> RequestApprovalAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                proposal_id = request.ProposalId,
                proposal_type = request.ProposalType,
                proposal_data = request.ProposalData,
                operation = "request_approval",
                service_type = "GOVERNANCE"
            };

            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            
            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{fabricEndpoint}/governance/approval/request", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("Governance approval requested for ProposalId {ProposalId}", request.ProposalId);
                return new GovernanceResponse
                {
                    ProposalId = request.ProposalId,
                    Status = "PENDING_APPROVAL",
                    VotesFor = 0,
                    VotesAgainst = 0
                };
            }
            
            _logger.LogWarning("Governance approval request returned {StatusCode} for ProposalId {ProposalId}", response.StatusCode, request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "FAILED" };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Governance approval request failed for ProposalId {ProposalId}", request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "ERROR" };
        }
    }

    public async Task<GovernanceResponse> SubmitProposalAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                proposal_id = request.ProposalId,
                proposal_type = request.ProposalType,
                proposal_data = request.ProposalData,
                operation = "submit_proposal",
                service_type = "GOVERNANCE"
            };

            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;

            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{fabricEndpoint}/governance/proposals/submit", content, ct);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Governance proposal submitted for ProposalId {ProposalId}", request.ProposalId);
                return new GovernanceResponse { ProposalId = request.ProposalId, Status = "SUBMITTED", VotesFor = 0, VotesAgainst = 0 };
            }

            _logger.LogWarning("Governance proposal submission returned {StatusCode} for ProposalId {ProposalId}", response.StatusCode, request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "FAILED" };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Governance proposal submission failed for ProposalId {ProposalId}", request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "ERROR" };
        }
    }

    public async Task<GovernanceResponse> VoteOnProposalAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                proposal_id = request.ProposalId,
                proposal_type = request.ProposalType,
                proposal_data = request.ProposalData,
                operation = "vote_on_proposal",
                service_type = "GOVERNANCE"
            };

            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;

            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{fabricEndpoint}/governance/proposals/{request.ProposalId}/vote", content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                _logger.LogInformation("Governance vote recorded for ProposalId {ProposalId}", request.ProposalId);
                return new GovernanceResponse { ProposalId = request.ProposalId, Status = "VOTED", VotesFor = 0, VotesAgainst = 0 };
            }

            _logger.LogWarning("Governance vote returned {StatusCode} for ProposalId {ProposalId}", response.StatusCode, request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "FAILED" };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Governance vote failed for ProposalId {ProposalId}", request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "ERROR" };
        }
    }

    public async Task<GovernanceResponse> ExecuteProposalAsync(GovernanceRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                proposal_id = request.ProposalId,
                proposal_type = request.ProposalType,
                proposal_data = request.ProposalData,
                operation = "execute_proposal",
                service_type = "GOVERNANCE"
            };

            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;

            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{fabricEndpoint}/governance/proposals/{request.ProposalId}/execute", content, ct);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Governance proposal executed for ProposalId {ProposalId}", request.ProposalId);
                return new GovernanceResponse { ProposalId = request.ProposalId, Status = "EXECUTED", VotesFor = 0, VotesAgainst = 0 };
            }

            _logger.LogWarning("Governance proposal execution returned {StatusCode} for ProposalId {ProposalId}", response.StatusCode, request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "FAILED" };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Governance proposal execution failed for ProposalId {ProposalId}", request.ProposalId);
            return new GovernanceResponse { ProposalId = request.ProposalId, Status = "ERROR" };
        }
    }
}
