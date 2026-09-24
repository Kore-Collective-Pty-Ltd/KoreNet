namespace Kore.ISO20022.Repositories;

public interface IMessageLogRepository
{
    Task LogMessageAsync(string messageType, string messageXml, string status);
    Task<List<MessageLog>> GetMessageLogsAsync(DateTime from, DateTime to);
}

public class MessageLogRepository : IMessageLogRepository
{
    public Task LogMessageAsync(string messageType, string messageXml, string status)
    {
        return Task.CompletedTask;
    }
    
    public Task<List<MessageLog>> GetMessageLogsAsync(DateTime from, DateTime to)
    {
        return Task.FromResult(new List<MessageLog>());
    }
}

public class MessageLog
{
    public string MessageType { get; set; } = string.Empty;
    public string MessageXml { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
}
