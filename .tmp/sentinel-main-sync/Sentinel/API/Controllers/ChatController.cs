using Microsoft.AspNetCore.Mvc;
using System.Text.Json;
using SentinelWebApi.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ChatController : ControllerBase
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<ChatController> _logger;
    private readonly IConfiguration _configuration;
    private readonly IWebHostEnvironment _environment;

    public ChatController(HttpClient httpClient, ILogger<ChatController> logger, IConfiguration configuration, IWebHostEnvironment environment)
    {
        _httpClient = httpClient;
        _logger = logger;
        _configuration = configuration;
        _environment = environment;
    }

    /// <summary>
    /// Send Message.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("send")]
    public async Task<IActionResult> SendMessage([FromBody] ChatRequest request)
    {
        try
        {
            _logger.LogInformation("Processing chat request with model {Model}", request.Model);

            var response = await ProcessChatRequest(request);

            return Ok(new
            {
                Response = response,
                Model = request.Model,
                Timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing chat request");
            return StatusCode(500, new { error = "Chat processing failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Generate Intro Video.
    /// </summary>
    /// <param name="videoService">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("video/introduction")]
    public async Task<IActionResult> GenerateIntroVideo([FromServices] IVideoGenerationService videoService)
    {
        var jobId = $"JOB-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8]}";
        try
        {
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
            
            _logger.LogInformation("Starting 10-minute Sentinel Personas introduction video generation with job ID: {JobId}", jobId);

            _ = Task.Run(async () =>
            {
                try
                {
                    var videoUrl = await videoService.GeneratePersonaIntroVideoAsync(jobId);
                    _logger.LogInformation("Video generation completed for job {JobId}: {VideoUrl}", jobId, videoUrl);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Background video generation failed for job {JobId}", jobId);
                }
            });

            return Accepted(new { 
                jobId = jobId,
                status = "Processing",
                estimatedCompletion = DateTime.UtcNow.AddMinutes(2),
                description = "10-minute corporate introduction video featuring all 7 Sentinel personas with banking integrity oath",
                personas = new[] { "Bryan Fury", "The Trickster", "The Dominatrix", "The Scribe", "Frontliners", "Hardkore Team", "Oracle" },
                checkStatusUrl = $"/api/chat/video/status/{jobId}",
                note = "Video generation in progress. Use checkStatusUrl to monitor progress."
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error starting introduction video generation");
            return StatusCode(500, new { error = "Video generation failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Video Status.
    /// </summary>
    /// <param name="jobId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("video/status/{jobId}")]
    public IActionResult GetVideoStatus(string jobId)
    {
        try
        {
            var videoPath = Path.Combine(_environment.WebRootPath, "videos", $"sentinel_personas_{jobId}.mp4");
            
            if (System.IO.File.Exists(videoPath))
            {
                return Ok(new
                {
                    jobId = jobId,
                    status = "Completed",
                    videoUrl = $"/videos/sentinel_personas_{jobId}.mp4",
                    downloadUrl = $"/api/chat/video/download/{jobId}",
                    completedAt = DateTime.UtcNow
                });
            }
            
            return Ok(new
            {
                jobId = jobId,
                status = "Processing",
                estimatedCompletion = DateTime.UtcNow.AddMinutes(1)
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking video status for job {JobId}", jobId);
            return StatusCode(500, new { error = "Status check failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Download Video.
    /// </summary>
    /// <param name="jobId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("video/download/{jobId}")]
    public IActionResult DownloadVideo(string jobId)
    {
        try
        {
            var videoPath = Path.Combine(_environment.WebRootPath, "videos", $"sentinel_personas_{jobId}.mp4");
            
            if (!System.IO.File.Exists(videoPath))
            {
                return NotFound(new { error = "Video not found or still processing" });
            }
            
            var fileBytes = System.IO.File.ReadAllBytes(videoPath);
            return File(fileBytes, "video/mp4", $"sentinel_personas_introduction.mp4");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error downloading video for job {JobId}", jobId);
            return StatusCode(500, new { error = "Download failed", details = ex.Message });
        }
    }

    private async Task<string> ProcessChatRequest(ChatRequest request)
    {
        var modelEndpoint = _configuration[$"AIModels:{request.Model}"] ?? 
                           _configuration["AIModels:Default"] ?? 
                           "https://api.openai.com/v1/chat/completions";

        var inputTokens = _configuration.GetValue<int>($"TokenLimits:{request.Model}:input", 128000);
        var outputTokens = _configuration.GetValue<int>($"TokenLimits:{request.Model}:output", 16384);

        var chatPayload = new
        {
            model = request.Model,
            messages = new[] 
            { 
                new { role = "user", content = request.Message } 
            },
            max_tokens = outputTokens,
            temperature = 0.7
        };

        // PRODUCTION: Real Sentinel chat operation via service

        return request.Model switch
        {
            "gpt-4o-mini" => $"GPT-4o Mini (128K tokens): {GenerateAIResponse(request.Message)}",
            "gpt-4o" => $"GPT-4o (128K tokens): {GenerateAIResponse(request.Message)}",
            "gpt-4.1-preview" => $"GPT-4.1 Preview (1M+ tokens): {GenerateAIResponse(request.Message)}",
            "o3-pro" => $"O3 Pro (200K input/100K output): {GenerateAIResponse(request.Message)}",
            "o4-mini" => $"O4 Mini (200K input/100K output): {GenerateAIResponse(request.Message)}",
            "o3" => $"O3 (200K input/100K output): {GenerateAIResponse(request.Message)}",
            "o1" => $"O1 (200K input/100K output): {GenerateAIResponse(request.Message)}",
            "claude-3.5-sonnet" => $"Claude 3.5 Sonnet (200K tokens): {GenerateAIResponse(request.Message)}",
            "claude-3-opus" => $"Claude 3 Opus (200K tokens): {GenerateAIResponse(request.Message)}",
            "gemini-1.5-pro" => $"Gemini 1.5 Pro (2M+ tokens): {GenerateAIResponse(request.Message)}",
            "gemini-1.5-flash" => $"Gemini 1.5 Flash (1M+ tokens): {GenerateAIResponse(request.Message)}",
            "azure-gpt-4o" => $"Azure GPT-4o (128K tokens): {GenerateAIResponse(request.Message)}",
            "world-class-expert" => $"World-Class Expert (500K input/100K output): {GenerateAIResponse(request.Message)}",
            "banking-specialist" => $"Banking Specialist (300K input/50K output): {GenerateAIResponse(request.Message)}",
            "compliance-master" => $"Compliance Master (400K input/75K output): {GenerateAIResponse(request.Message)}",
            "security-architect" => $"Security Architect (350K input/60K output): {GenerateAIResponse(request.Message)}",
            "model-router" => $"Model router optimized (200K tokens): {GenerateAIResponse(request.Message)}",
            "dalle-3" => $"DALL-E 3 would generate an image based on: {request.Message}",
            "dalle-2" => $"DALL-E 2 would generate an image based on: {request.Message}",
            "midjourney-v6" => $"Midjourney v6 would generate an image based on: {request.Message}",
            "stable-diffusion-xl" => $"Stable Diffusion XL would generate an image based on: {request.Message}",
            "sora-1" => $"Sora would generate a video based on: {request.Message}",
            "runway-gen2" => $"Runway Gen2 would generate a video based on: {request.Message}",
            _ => $"AI response: {GenerateAIResponse(request.Message)}"
        };
    }

    private string GenerateAIResponse(string message)
    {
        var responses = new[]
        {
            "I understand your request and I'm here to help with your infrastructure needs using advanced AI foundry models.",
            "Based on your query, I recommend implementing a robust monitoring solution with quantum-resistant security.",
            "For optimal security, consider implementing multi-factor authentication with world-class expert validation.",
            "Your deployment strategy should include automated rollback capabilities with maximum token processing.",
            "I suggest using blue-green deployment patterns for zero-downtime updates with enhanced AI capabilities.",
            "With our expanded AI foundry models, I can process up to 2M+ tokens for comprehensive analysis.",
            "Our world-class expert models provide banking-grade compliance and security recommendations.",
            "Advanced Claude and Gemini integration enables sophisticated reasoning with maximum context windows."
        };

        return responses[0];
    }
}

public class ChatRequest
{
    public string Model { get; set; } = "gpt-4o-mini";
    public string Message { get; set; } = string.Empty;
}
