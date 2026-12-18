namespace KoreNet.Ops.Domain.Exceptions;

public sealed class ConnectorNotCertifiedException : DomainException
{
    public string ConnectorId { get; }

    public ConnectorNotCertifiedException(string connectorId)
        : base($"Connector '{connectorId}' is not certified for execution.")
    {
        ConnectorId = connectorId;
    }
}
