namespace KoreNet.Persistence.SqlServer.Abstractions;

public interface IAppendOnlyEntity
{
    Guid Id { get; }
    DateTime CreatedAt { get; }
}
