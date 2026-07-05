namespace KoreNet.Persistence.Postgres.Abstractions;

public interface IAppendOnlyEntity
{
    Guid Id { get; }
    DateTime CreatedAt { get; }
}
