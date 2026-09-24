using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Expert.AIOptimization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class ExpertAIController : ControllerBase
{
    private readonly IExpertAIService _expertAI;
    private readonly IDeepLearningAnalyticsService _deepLearning;

    public ExpertAIController(IExpertAIService expertAI, IDeepLearningAnalyticsService deepLearning)
    {
        _expertAI = expertAI;
        _deepLearning = deepLearning;
    }

    /// <summary>Optimize payment routing using AI.</summary>
    [HttpPost("routing/optimize")]
    public async Task<IActionResult> OptimizePaymentRouting([FromBody] PaymentRoutingRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.PaymentId))
            return BadRequest(new { error = "PaymentId is required" });
        if (string.IsNullOrEmpty(request.Currency))
            return BadRequest(new { error = "Currency is required" });
        if (request.Amount <= 0)
            return BadRequest(new { error = "Amount must be positive" });
        try
        {
            var result = await _expertAI.OptimizePaymentRoutingAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Optimize liquidity position.</summary>
    [HttpPost("liquidity/optimize")]
    public async Task<IActionResult> OptimizeLiquidity([FromBody] LiquidityRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.AccountId))
            return BadRequest(new { error = "AccountId is required" });
        try
        {
            var result = await _expertAI.OptimizeLiquidityAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Perform advanced AI risk assessment.</summary>
    [HttpPost("risk/assess")]
    public async Task<IActionResult> AssessRisk([FromBody] RiskAssessmentRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.EntityId))
            return BadRequest(new { error = "EntityId is required" });
        if (string.IsNullOrEmpty(request.AssessmentType))
            return BadRequest(new { error = "AssessmentType is required" });
        try
        {
            var result = await _expertAI.PerformAdvancedRiskAssessmentAsync(request, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Predict system maintenance needs.</summary>
    [HttpGet("maintenance/predict/{systemId}")]
    public async Task<IActionResult> PredictMaintenance(string systemId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(systemId))
            return BadRequest(new { error = "systemId is required" });
        try
        {
            var result = await _expertAI.PredictSystemMaintenanceAsync(systemId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Make an intelligent AI decision.</summary>
    [HttpPost("decision")]
    public async Task<IActionResult> MakeDecision([FromBody] DecisionContext context, CancellationToken ct)
    {
        if (context == null)
            return BadRequest(new { error = "DecisionContext is required" });
        try
        {
            var result = await _expertAI.MakeIntelligentDecisionAsync(context, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Deep Learning Analytics ════════

    /// <summary>Recognize patterns in binary data.</summary>
    [HttpPost("patterns/recognize")]
    public async Task<IActionResult> RecognizePatterns([FromBody] PatternRecognitionRequest request, CancellationToken ct)
    {
        if (request?.Data == null || request.Data.Length == 0)
            return BadRequest(new { error = "Data is required" });
        if (string.IsNullOrEmpty(request.PatternType))
            return BadRequest(new { error = "PatternType is required" });
        try
        {
            var result = await _deepLearning.RecognizePatternsAsync(request.Data, request.PatternType, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Analyze market sentiment from sources.</summary>
    [HttpPost("sentiment/analyze")]
    public async Task<IActionResult> AnalyzeSentiment([FromBody] List<string> sources, CancellationToken ct)
    {
        if (sources == null || sources.Count == 0)
            return BadRequest(new { error = "At least one source is required" });
        try
        {
            var result = await _deepLearning.AnalyzeMarketSentimentAsync(sources, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Forecast time series using deep learning.</summary>
    [HttpPost("timeseries/forecast")]
    public async Task<IActionResult> ForecastTimeSeries([FromBody] TimeSeriesForecastRequest request, CancellationToken ct)
    {
        if (request?.HistoricalData == null || request.HistoricalData.Count == 0)
            return BadRequest(new { error = "HistoricalData is required" });
        if (request.ForecastPeriods <= 0)
            return BadRequest(new { error = "ForecastPeriods must be positive" });
        try
        {
            var result = await _deepLearning.ForecastTimeSeriesAsync(request.HistoricalData, request.ForecastPeriods, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Process natural language text.</summary>
    [HttpPost("nlp/process")]
    public async Task<IActionResult> ProcessNLP([FromBody] NLPRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.Text))
            return BadRequest(new { error = "Text is required" });
        if (string.IsNullOrEmpty(request.Task))
            return BadRequest(new { error = "Task is required" });
        try
        {
            var result = await _deepLearning.ProcessNaturalLanguageAsync(request.Text, request.Task, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class PatternRecognitionRequest { public byte[] Data { get; set; } = Array.Empty<byte>(); public string PatternType { get; set; } = string.Empty; }
public class TimeSeriesForecastRequest { public List<double> HistoricalData { get; set; } = new(); public int ForecastPeriods { get; set; } }
public class NLPRequest { public string Text { get; set; } = string.Empty; public string Task { get; set; } = string.Empty; }
