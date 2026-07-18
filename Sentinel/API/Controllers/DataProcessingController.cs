using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services.Advanced.DataProcessing;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class DataProcessingController : ControllerBase
{
    private readonly IRealTimeStreamingService _streaming;
    private readonly IDataLakeService _dataLake;

    public DataProcessingController(IRealTimeStreamingService streaming, IDataLakeService dataLake)
    {
        _streaming = streaming;
        _dataLake = dataLake;
    }

    // ════════ Real-Time Streaming ════════

    /// <summary>Process data from a stream.</summary>
    [HttpPost("stream/{streamId}/process")]
    public async Task<IActionResult> ProcessStream(string streamId, [FromBody] byte[] data, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(streamId))
            return BadRequest(new { error = "streamId is required" });
        if (data == null || data.Length == 0)
            return BadRequest(new { error = "data payload is required" });
        try
        {
            var result = await _streaming.ProcessStreamAsync(streamId, data, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Analyze a stream over a time window.</summary>
    [HttpPost("stream/{streamId}/analyze")]
    public async Task<IActionResult> AnalyzeStream(string streamId, [FromBody] StreamAnalyzeRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(streamId))
            return BadRequest(new { error = "streamId is required" });
        if (request?.WindowSeconds <= 0)
            return BadRequest(new { error = "WindowSeconds must be positive" });
        try
        {
            var result = await _streaming.AnalyzeStreamAsync(streamId, TimeSpan.FromSeconds(request!.WindowSeconds), ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Aggregate data from a stream.</summary>
    [HttpPost("stream/{streamId}/aggregate")]
    public async Task<IActionResult> AggregateStreamData(string streamId, [FromBody] AggregationConfig config, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(streamId))
            return BadRequest(new { error = "streamId is required" });
        if (config == null)
            return BadRequest(new { error = "AggregationConfig is required" });
        try
        {
            var result = await _streaming.AggregateStreamDataAsync(streamId, config, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Create a stream processing pipeline.</summary>
    [HttpPost("stream/pipeline")]
    public async Task<IActionResult> CreateStreamPipeline([FromBody] StreamPipeline pipeline, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(pipeline?.PipelineId))
            return BadRequest(new { error = "PipelineId is required" });
        if (string.IsNullOrEmpty(pipeline.SourceStreamId))
            return BadRequest(new { error = "SourceStreamId is required" });
        try
        {
            await _streaming.CreateStreamPipelineAsync(pipeline, ct);
            return Ok(new { message = "Pipeline created", pipelineId = pipeline.PipelineId });
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    // ════════ Data Lake ════════

    /// <summary>Ingest data into a dataset.</summary>
    [HttpPost("lake/{datasetId}/ingest")]
    public async Task<IActionResult> IngestData(string datasetId, [FromBody] DataIngestRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(datasetId))
            return BadRequest(new { error = "datasetId is required" });
        if (request?.Data == null || request.Data.Length == 0)
            return BadRequest(new { error = "data payload is required" });
        try
        {
            var result = await _dataLake.IngestDataAsync(datasetId, request.Data, request.Format, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Query data from the data lake.</summary>
    [HttpPost("lake/query")]
    public async Task<IActionResult> QueryData([FromBody] DataLakeQueryRequest request, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(request?.Query))
            return BadRequest(new { error = "Query is required" });
        try
        {
            var result = await _dataLake.QueryDataAsync(request.Query, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get data catalog.</summary>
    [HttpGet("lake/catalog")]
    public async Task<IActionResult> GetDataCatalog(CancellationToken ct)
    {
        try
        {
            var result = await _dataLake.GetDataCatalogAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Assess data quality for a dataset.</summary>
    [HttpGet("lake/{datasetId}/quality")]
    public async Task<IActionResult> AssessDataQuality(string datasetId, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(datasetId))
            return BadRequest(new { error = "datasetId is required" });
        try
        {
            var result = await _dataLake.AssessDataQualityAsync(datasetId, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class StreamAnalyzeRequest { public double WindowSeconds { get; set; } }
public class DataIngestRequest { public byte[] Data { get; set; } = Array.Empty<byte>(); public DataFormat Format { get; set; } }
public class DataLakeQueryRequest { public string Query { get; set; } = string.Empty; }
