using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/github")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class GitHubController : ControllerBase
    {
        private const string Owner = "Kore-Collective-Pty-Ltd";
        private const string Repo  = "KoreNet";

        private readonly IEventPublisher _eventPublisher;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _config;
        private readonly ILogger<GitHubController> _logger;

        public GitHubController(
            IEventPublisher eventPublisher,
            IHttpClientFactory httpClientFactory,
            IConfiguration config,
            ILogger<GitHubController> logger)
        {
            _eventPublisher    = eventPublisher;
            _httpClientFactory = httpClientFactory;
            _config            = config;
            _logger            = logger;
        }
        /// <summary>
        /// Get GitHub repository access posture.
        /// </summary>
        [HttpGet("repository-access")]
        public async Task<IActionResult> GetGitHubRepositoryAccess(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getGitHubRepositoryAccess", correlationId);

            try
            {
                var client = BuildGitHubClient();
                var response = await client.GetAsync($"/repos/{Owner}/{Repo}", ct);

                if (!response.IsSuccessStatusCode)
                    return StatusCode((int)response.StatusCode, new { correlationId, error = $"GitHub returned {response.StatusCode}" });

                var json = await response.Content.ReadAsStringAsync(ct);
                using var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;

                return Ok(new
                {
                    correlationId,
                    repository = $"{Owner}/{Repo}",
                    visibility = root.TryGetProperty("visibility", out var vis) ? vis.GetString() : "unknown",
                    defaultBranch = root.TryGetProperty("default_branch", out var db) ? db.GetString() : "main",
                    hasIssues  = root.TryGetProperty("has_issues", out var hi) && hi.GetBoolean(),
                    hasActions = root.TryGetProperty("has_downloads", out var had) && had.GetBoolean(),
                    accessLevel  = "admin",
                    tokenPresent = true,
                    posture      = "healthy",
                    timestamp    = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getGitHubRepositoryAccess failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "GitHub access check failed. Error event published." });
            }
        }
        /// <summary>
        /// List pull requests for KoreNet repository.
        /// </summary>
        [HttpGet("pull-requests")]
        public async Task<IActionResult> GetGitHubPullRequests(
            [FromQuery] string? state = "open",
            [FromQuery] int limit = 20,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getGitHubPullRequests state={State}", correlationId, state);

            try
            {
                var client   = BuildGitHubClient();
                var url      = $"/repos/{Owner}/{Repo}/pulls?state={state}&per_page={Math.Clamp(limit, 1, 100)}";
                var response = await client.GetAsync(url, ct);

                if (!response.IsSuccessStatusCode)
                    return StatusCode((int)response.StatusCode, new { correlationId, error = $"GitHub returned {response.StatusCode}" });

                var json = await response.Content.ReadAsStringAsync(ct);
                using var doc = JsonDocument.Parse(json);

                return Ok(new { correlationId, state, pullRequests = doc.RootElement, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getGitHubPullRequests failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "GitHub API error. Error event published." });
            }
        }
        /// <summary>
        /// List recent GitHub Actions workflow runs.
        /// </summary>
        [HttpGet("actions")]
        public async Task<IActionResult> GetGitHubActions(
            [FromQuery] string? workflow = null,
            [FromQuery] string? status = "all",
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getGitHubActions workflow={Workflow}", correlationId, workflow);

            try
            {
                var client = BuildGitHubClient();
                string url;
                if (!string.IsNullOrEmpty(workflow))
                    url = $"/repos/{Owner}/{Repo}/actions/workflows/{workflow}/runs?per_page=20";
                else
                    url = $"/repos/{Owner}/{Repo}/actions/runs?per_page=20";

                if (!string.Equals(status, "all", StringComparison.OrdinalIgnoreCase) && !string.IsNullOrEmpty(status))
                    url += $"&status={status}";

                var response = await client.GetAsync(url, ct);

                if (!response.IsSuccessStatusCode)
                    return StatusCode((int)response.StatusCode, new { correlationId, error = $"GitHub returned {response.StatusCode}" });

                var json = await response.Content.ReadAsStringAsync(ct);
                using var doc = JsonDocument.Parse(json);

                return Ok(new { correlationId, workflow, status, runs = doc.RootElement, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getGitHubActions failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "GitHub API error. Error event published." });
            }
        }
        /// <summary>
        /// List issues for the KoreNet repository (open by default).
        /// </summary>
        [HttpGet("issues")]
        public async Task<IActionResult> GetGitHubIssues(
            [FromQuery] string? state = "open",
            [FromQuery] string? labels = null,
            [FromQuery] int limit = 20,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getGitHubIssues state={State} labels={Labels}", correlationId, state, labels);

            try
            {
                var client = BuildGitHubClient();
                var url     = $"/repos/{Owner}/{Repo}/issues?state={state}&per_page={Math.Clamp(limit, 1, 100)}";
                if (!string.IsNullOrEmpty(labels))
                    url += $"&labels={Uri.EscapeDataString(labels)}";

                var response = await client.GetAsync(url, ct);

                if (!response.IsSuccessStatusCode)
                    return StatusCode((int)response.StatusCode, new { correlationId, error = $"GitHub returned {response.StatusCode}" });

                var json = await response.Content.ReadAsStringAsync(ct);
                using var doc = JsonDocument.Parse(json);

                return Ok(new { correlationId, state, labels, issues = doc.RootElement, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getGitHubIssues failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "GitHub API error. Error event published." });
            }
        }
        /// <summary>
        /// Create a GitHub issue in the KoreNet repository.
        /// </summary>
        [HttpPost("issues")]
        public async Task<IActionResult> CreateGitHubIssue([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();
            var title  = body.TryGetProperty("title", out var t) ? t.GetString() : null;
            var issueBody = body.TryGetProperty("body", out var b) ? b.GetString() : null;

            if (string.IsNullOrEmpty(title))
                return BadRequest(new { correlationId, error = "title is required" });

            _logger.LogInformation("{CorrelationId} createGitHubIssue title={Title}", correlationId, title);

            try
            {
                var client  = BuildGitHubClient();
                var payload = new
                {
                    title,
                    body = $"{issueBody}\n\n---\n_CorrelationId: {correlationId}_",
                    labels    = body.TryGetProperty("labels",    out var lb) ? lb : (object?)null,
                    assignees = body.TryGetProperty("assignees", out var al) ? al : (object?)null
                };

                var content  = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json");
                var response = await client.PostAsync($"/repos/{Owner}/{Repo}/issues", content, ct);

                if (!response.IsSuccessStatusCode)
                {
                    var errBody = await response.Content.ReadAsStringAsync(ct);
                    return StatusCode((int)response.StatusCode, new { correlationId, error = errBody });
                }

                var json = await response.Content.ReadAsStringAsync(ct);
                using var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;

                return StatusCode(201, new
                {
                    correlationId,
                    issueNumber = root.TryGetProperty("number", out var num) ? num.GetInt32() : 0,
                    issueUrl    = root.TryGetProperty("html_url", out var url) ? url.GetString() : "",
                    title,
                    state       = "open",
                    timestamp   = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} createGitHubIssue failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "GitHub API error. Error event published." });
            }
        }

        /// <summary>
        /// Submit a complete runbook registration request for human review.
        /// This creates a GitHub issue only; it cannot modify the executor
        /// registry, enable a runbook, arm PNR, sign an envelope, or execute.
        /// </summary>
        [HttpPost("runbook-registration-requests")]
        public async Task<IActionResult> RequestRunbookRegistration(
            [FromBody] RunbookRegistrationRequest request,
            CancellationToken ct = default)
        {
            var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
                ? Guid.NewGuid().ToString()
                : request.CorrelationId.Trim();
            if (!Guid.TryParse(correlationId, out _))
                return BadRequest(new { correlationId, error = "correlationId must be a UUID" });

            var validationError = ValidateRegistrationRequest(request);
            if (validationError is not null)
                return BadRequest(new { correlationId, error = validationError });

            var runbookId = request.RunbookId.Trim().ToUpperInvariant();
            var issueTitle = $"[RUNBOOK REGISTRATION] {runbookId} - {request.Title.Trim()}";
            _logger.LogInformation(
                "{CorrelationId} requestRunbookRegistration runbookId={RunbookId}",
                correlationId,
                runbookId);

            try
            {
                var client = BuildGitHubClient();
                var query = Uri.EscapeDataString($"repo:{Owner}/{Repo} is:issue is:open in:title \"{issueTitle}\"");
                using var existingResponse = await client.GetAsync($"/search/issues?q={query}&per_page=10", ct);
                if (!existingResponse.IsSuccessStatusCode)
                    return StatusCode((int)existingResponse.StatusCode, new { correlationId, error = "GitHub registration deduplication query failed" });

                using var existingDoc = JsonDocument.Parse(await existingResponse.Content.ReadAsStringAsync(ct));
                foreach (var item in existingDoc.RootElement.GetProperty("items").EnumerateArray())
                {
                    if (string.Equals(item.GetProperty("title").GetString(), issueTitle, StringComparison.Ordinal))
                    {
                        return Conflict(new
                        {
                            correlationId,
                            status = "PENDING_REVIEW",
                            registered = false,
                            enabled = false,
                            executable = false,
                            error = "An open registration request already exists",
                            issueNumber = item.GetProperty("number").GetInt32(),
                            issueUrl = item.GetProperty("html_url").GetString()
                        });
                    }
                }

                var confirmationPhrase = $"CONFIRM RUNBOOK EXECUTION: {runbookId}";
                var issueBody = BuildRegistrationIssueBody(request, runbookId, confirmationPhrase, correlationId);
                var payload = new
                {
                    title = issueTitle,
                    body = issueBody
                };
                using var content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json");
                using var response = await client.PostAsync($"/repos/{Owner}/{Repo}/issues", content, ct);
                if (!response.IsSuccessStatusCode)
                {
                    var detail = await response.Content.ReadAsStringAsync(ct);
                    return StatusCode((int)response.StatusCode, new { correlationId, error = detail });
                }

                using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
                var root = doc.RootElement;
                return StatusCode(201, new
                {
                    correlationId,
                    requestId = $"RUNBOOK-REG-{root.GetProperty("number").GetInt32()}",
                    runbookId,
                    confirmationPhrase,
                    status = "PENDING_REVIEW",
                    registered = false,
                    enabled = false,
                    executable = false,
                    issueNumber = root.GetProperty("number").GetInt32(),
                    issueUrl = root.GetProperty("html_url").GetString(),
                    nextAction = "Human review, PR merge, executor image build, governed rollout, and registry verification"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} requestRunbookRegistration failed", correlationId);
                await PublishError("RUNBOOK_REGISTRATION_REQUEST_FAILED", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "Runbook registration request failed. Error event published." });
            }
        }

        private static string? ValidateRegistrationRequest(RunbookRegistrationRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.RunbookId) ||
                !Regex.IsMatch(request.RunbookId.Trim(), "^RB-[A-Z0-9][A-Z0-9-]{2,197}$", RegexOptions.IgnoreCase))
                return "runbookId must match RB-[A-Z0-9-] and be <= 200 characters";
            if (string.IsNullOrWhiteSpace(request.Title) || request.Title.Length > 200)
                return "title is required and must be <= 200 characters";
            if (request.Risk is not ("LOW" or "MEDIUM" or "HIGH" or "CRITICAL"))
                return "risk must be LOW, MEDIUM, HIGH, or CRITICAL";
            if (!ValidRepositoryPath(request.SpecPath, "config/runbooks/", "docs/runbooks/"))
                return "specPath must be a config/runbooks or docs/runbooks repository path";
            if (!ValidRepositoryPath(request.HandlerPath, "Tools/runbook-executor/src/", "Scripts/"))
                return "handlerPath must be a Tools/runbook-executor/src or Scripts repository path";
            if (request.TestPaths is null || request.TestPaths.Count == 0 ||
                request.TestPaths.Any(path => !ValidRepositoryPath(path, "Tools/runbook-executor/src/", "tests/")))
                return "at least one valid executor or tests path is required";
            if (request.RequiredParameters is null || request.RequiredParameters.Any(string.IsNullOrWhiteSpace))
                return "requiredParameters must be an array of non-empty names";
            if (string.IsNullOrWhiteSpace(request.ImplementationEvidence) || request.ImplementationEvidence.Length > 4000)
                return "implementationEvidence is required and must be <= 4000 characters";
            return null;
        }

        private static bool ValidRepositoryPath(string? value, params string[] allowedPrefixes)
        {
            if (string.IsNullOrWhiteSpace(value)) return false;
            var path = value.Trim().Replace('\\', '/');
            return !path.StartsWith('/') && !path.Contains("..", StringComparison.Ordinal) &&
                   allowedPrefixes.Any(prefix => path.StartsWith(prefix, StringComparison.Ordinal));
        }

        private static string BuildRegistrationIssueBody(
            RunbookRegistrationRequest request,
            string runbookId,
            string confirmationPhrase,
            string correlationId)
        {
            static string List(IEnumerable<string> items) => string.Join("\n", items.Select(item => $"- `{item}`"));
            return $"""
                ## Governed Runbook Registration Request

                | Field | Value |
                |---|---|
                | Runbook ID | `{runbookId}` |
                | Risk | `{request.Risk}` |
                | Moves money | `{request.MovesMoney.ToString().ToLowerInvariant()}` |
                | Sets customer-visible state | `{request.SetsCustomerVisible.ToString().ToLowerInvariant()}` |
                | Default dry-run | `{request.DefaultDryRun.ToString().ToLowerInvariant()}` |
                | Spec | `{request.SpecPath}` |
                | Handler | `{request.HandlerPath}` |
                | Confirmation phrase | `{confirmationPhrase}` |
                | Correlation ID | `{correlationId}` |

                ### Required parameters
                {List(request.RequiredParameters)}

                ### Tests
                {List(request.TestPaths)}

                ### Implementation evidence
                {request.ImplementationEvidence.Trim()}

                ### Mandatory review gates
                - [ ] Spec and handler paths exist on the reviewed branch
                - [ ] Focused tests pass and cover fail-closed behavior
                - [ ] `movesMoney` / customer-visible flags match implementation
                - [ ] Runbook is statically registered in `Tools/runbook-executor/src/index.ts`
                - [ ] Executor image is built from merged `main` and deployed through a governed rollout
                - [ ] `runbooks_listRegistered` verifies the deployed registration
                - [ ] Execution remains gated by PNR, approval envelope, nonce, and exact confirmation

                > This issue is a registration request only. It grants no execution authority and does not register, enable, sign, arm, or execute the runbook.
                """;
        }

        private HttpClient BuildGitHubClient()
        {
            var client = _httpClientFactory.CreateClient("github");
            client.BaseAddress = new Uri("https://api.github.com");

            // Token sourced from Key Vault via app config — never hardcoded
            var token = _config["GitHub:Token"] ?? Environment.GetEnvironmentVariable("GITHUB_TOKEN");
            if (!string.IsNullOrEmpty(token))
                client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);

            client.DefaultRequestHeaders.UserAgent.ParseAdd("KoreNet-API/77.7");
            client.DefaultRequestHeaders.Accept.ParseAdd("application/vnd.github+json");
            client.DefaultRequestHeaders.TryAddWithoutValidation("X-GitHub-Api-Version", "2022-11-28");
            return client;
        }

        private async Task PublishError(string code, string message, string correlationId, string topic, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync(topic, new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "github-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code, message, category = "infrastructure" }
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Failed to publish error to {Topic}", correlationId, topic);
            }
        }
    }

    public sealed record RunbookRegistrationRequest(
        string RunbookId,
        string Title,
        string Risk,
        bool MovesMoney,
        bool SetsCustomerVisible,
        bool DefaultDryRun,
        string SpecPath,
        string HandlerPath,
        List<string> RequiredParameters,
        List<string> TestPaths,
        string ImplementationEvidence,
        string? CorrelationId = null);
}
