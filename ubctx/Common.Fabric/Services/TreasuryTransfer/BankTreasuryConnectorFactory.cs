using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>Selects a configured treasury connector by identifier or BIC.</summary>
    public sealed class BankTreasuryConnectorFactory : IBankTreasuryConnectorFactory
    {
        private readonly ILogger<BankTreasuryConnectorFactory> _logger;
        private readonly ConcurrentDictionary<string, IBankTreasuryConnector> _connectors =
            new(StringComparer.OrdinalIgnoreCase);
        private readonly IBankTreasuryConnector _manualConnector;

        public BankTreasuryConnectorFactory(
            ILogger<BankTreasuryConnectorFactory> logger,
            GenericManualOpsConnector manualConnector,
            IEnumerable<IBankTreasuryConnector> connectors)
        {
            _logger = logger;
            _manualConnector = manualConnector;

            foreach (var connector in connectors)
            {
                RegisterConnector(connector.BankIdentifier, connector);
                RegisterConnector(connector.BankBic, connector);
            }
        }

        public IBankTreasuryConnector GetConnector(string bankName)
        {
            if (string.IsNullOrWhiteSpace(bankName))
            {
                _logger.LogWarning("Treasury connector selection received an empty bank identifier");
                return _manualConnector;
            }

            if (_connectors.TryGetValue(bankName.Trim(), out var connector))
            {
                return connector;
            }

            _logger.LogWarning(
                "No API treasury connector is registered for {BankName}; returning the non-executing manual connector",
                bankName);
            return _manualConnector;
        }

        public void RegisterConnector(string bankName, IBankTreasuryConnector connector)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(bankName);
            ArgumentNullException.ThrowIfNull(connector);
            _connectors[bankName.Trim()] = connector;
        }
    }
}
