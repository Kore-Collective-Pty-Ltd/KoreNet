using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Advanced.DataProcessing;

public interface IRealTimeStreamingService
{
    Task<StreamProcessingResult> ProcessStreamAsync(string streamId, byte[] data, CancellationToken cancellationToken = default);
    Task<StreamAnalyticsResult> AnalyzeStreamAsync(string streamId, TimeSpan window, CancellationToken cancellationToken = default);
    Task<StreamAggregation> AggregateStreamDataAsync(string streamId, AggregationConfig config, CancellationToken cancellationToken = default);
    Task CreateStreamPipelineAsync(StreamPipeline pipeline, CancellationToken cancellationToken = default);
}

public interface IDataLakeService
{
    Task<DataIngestionResult> IngestDataAsync(string datasetId, byte[] data, DataFormat format, CancellationToken cancellationToken = default);
    Task<QueryResult> QueryDataAsync(string query, CancellationToken cancellationToken = default);
    Task<DataCatalog> GetDataCatalogAsync(CancellationToken cancellationToken = default);
    Task<DataQualityReport> AssessDataQualityAsync(string datasetId, CancellationToken cancellationToken = default);
}

public class StreamProcessingResult
{
    public string StreamId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public byte[] ProcessedData { get; set; } = Array.Empty<byte>();
    public TimeSpan ProcessingTime { get; set; }
}

public class StreamAnalyticsResult
{
    public string StreamId { get; set; } = string.Empty;
    public Dictionary<string, double> Metrics { get; set; } = new();
    public List<StreamEvent> Events { get; set; } = new();
}

public class StreamEvent
{
    public string EventId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public Dictionary<string, object> Data { get; set; } = new();
}

public class StreamAggregation
{
    public string StreamId { get; set; } = string.Empty;
    public Dictionary<string, double> AggregatedValues { get; set; } = new();
    public DateTime WindowStart { get; set; }
    public DateTime WindowEnd { get; set; }
}

public class AggregationConfig
{
    public TimeSpan WindowSize { get; set; }
    public List<string> AggregationFunctions { get; set; } = new();
    public List<string> GroupByFields { get; set; } = new();
}

public class StreamPipeline
{
    public string PipelineId { get; set; } = string.Empty;
    public string SourceStreamId { get; set; } = string.Empty;
    public List<ProcessingStep> Steps { get; set; } = new();
    public string OutputStreamId { get; set; } = string.Empty;
}

public class ProcessingStep
{
    public string StepId { get; set; } = string.Empty;
    public string StepType { get; set; } = string.Empty;
    public Dictionary<string, object> Configuration { get; set; } = new();
}

public class DataIngestionResult
{
    public string DatasetId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public long BytesIngested { get; set; }
    public DateTime IngestedAt { get; set; }
}

public enum DataFormat
{
    JSON,
    CSV,
    Parquet,
    Avro,
    Binary
}

public class QueryResult
{
    public List<Dictionary<string, object>> Rows { get; set; } = new();
    public long TotalRows { get; set; }
    public TimeSpan ExecutionTime { get; set; }
}

public class DataCatalog
{
    public List<DatasetMetadata> Datasets { get; set; } = new();
    public DateTime LastUpdated { get; set; }
}

public class DatasetMetadata
{
    public string DatasetId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public long SizeInBytes { get; set; }
    public DateTime CreatedAt { get; set; }
    public Dictionary<string, string> Schema { get; set; } = new();
}

public class DataQualityReport
{
    public string DatasetId { get; set; } = string.Empty;
    public double QualityScore { get; set; }
    public List<DataQualityIssue> Issues { get; set; } = new();
}

public class DataQualityIssue
{
    public string IssueType { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public int AffectedRecords { get; set; }
}
