namespace KoreReconcile.Services.Connectors
{
    public sealed class BankConnectorRegistry
    {
        private readonly IReadOnlyDictionary<string, GenericHttpBankConnector> _connectors;

        internal BankConnectorRegistry(IEnumerable<GenericHttpBankConnector> connectors)
        {
            _connectors = connectors.ToDictionary(connector => connector.BankCode, StringComparer.Ordinal);
        }

        public IReadOnlyCollection<string> BankCodes => _connectors.Keys.ToArray();

        public GenericHttpBankConnector Resolve(string bankCode)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(bankCode);
            if (!_connectors.TryGetValue(bankCode, out var connector))
                throw new KeyNotFoundException("No enabled connector is registered for the exact bank code.");
            return connector;
        }

        public TProvider GetProvider<TProvider>(string bankCode) where TProvider : class, IBankConnector
        {
            return Resolve(bankCode) as TProvider
                ?? throw new InvalidOperationException("The selected connector does not support the requested provider contract.");
        }
    }
}