using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Advanced.AI;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class AnomalyDetectionController : ControllerBase
{
    private readonly IAnomalyDetectionService _anomalyDetectionService;

    public AnomalyDetectionController(IAnomalyDetectionService anomalyDetectionService)
    {
        _anomalyDetectionService = anomalyDetectionService;
    }

    /// <summary>Detect anomalies in time series data.</summary>
    [HttpPost("detect")]
    public async Task<IActionResult> DetectAnomalies([FromBody] TimeSeriesData data, CancellationToken ct)
    {
        if (data == null || data.Points == null || data.Points.Count == 0)
            return BadRequest(new { error = "TimeSeriesData with at least one point is required" });
        try
        {
            var result = await _anomalyDetectionService.DetectAnomaliesAsync(data, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Predict trend for time series data.</summary>
    [HttpPost("predict/trend")]
    public async Task<IActionResult> PredictTrend([FromBody] TrendPredictionRequest request, CancellationToken ct)
    {
        if (request?.Data == null || request.Data.Points == null || request.Data.Points.Count == 0)
            return BadRequest(new { error = "Data with at least one point is required" });
        if (request.ForecastPeriods <= 0)
            return BadRequest(new { error = "ForecastPeriods must be positive" });
        try
        {
            var result = await _anomalyDetectionService.PredictTrendAsync(request.Data, request.ForecastPeriods, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Train anomaly detection model.</summary>
    [HttpPost("train")]
    public async Task<IActionResult> TrainModel([FromBody] List<TimeSeriesData> trainingData, CancellationToken ct)
    {
        if (trainingData == null || trainingData.Count == 0)
            return BadRequest(new { error = "At least one TimeSeriesData record is required for training" });
        try
        {
            await _anomalyDetectionService.TrainModelAsync(trainingData, ct);
            return Ok(new { message = "Model training initiated", recordCount = trainingData.Count });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Detect fraud in a transaction.</summary>
    [HttpPost("fraud/detect")]
    public async Task<IActionResult> DetectFraud([FromBody] TransactionData transaction, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(transaction?.TransactionId))
            return BadRequest(new { error = "TransactionId is required" });
        if (transaction.Amount <= 0)
            return BadRequest(new { error = "Amount must be positive" });
        try
        {
            var result = await _anomalyDetectionService.DetectFraudAsync(transaction, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Analyze behavior patterns for a user.</summary>
    [HttpPost("behavior/analyze")]
    public async Task<IActionResult> AnalyzeBehavior([FromBody] BehaviorAnalysisRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.UserId))
            return BadRequest(new { error = "UserId is required" });
        if (request.Activities == null || request.Activities.Count == 0)
            return BadRequest(new { error = "At least one activity log entry is required" });
        try
        {
            var result = await _anomalyDetectionService.AnalyzeBehaviorPatternsAsync(request.UserId, request.Activities, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class TrendPredictionRequest
{
    public TimeSeriesData Data { get; set; } = new();
    public int ForecastPeriods { get; set; }
}

public class BehaviorAnalysisRequest
{
    public string UserId { get; set; } = string.Empty;
    public List<ActivityLog> Activities { get; set; } = new();
}
