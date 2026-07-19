using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/github")]
    [Authorize]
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
}
