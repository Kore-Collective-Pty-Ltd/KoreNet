using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreReconcile.Services.Connectors
{
    /// <summary>
    /// Mock bank connector for integration testing.
    /// Simulates various reconciliation scenarios including:
    /// - Missing debit
    /// - Correspondent hold
    /// - Truncated UETR variants (35 chars)
    /// - Duplicates
    /// - Successful settlement
    /// </summary>
    public class MockBankConnector : IMessageAckProvider, INostroProvider, IGpiProvider, IInboundVisibilityProvider
    {
        private readonly MockBankConnectorConfiguration _config;
        private readonly ILogger<MockBankConnector> _logger;
        private readonly Dictionary<string, MockTransactionScenario> _scenarios;

        public string ConnectorName => "MockBankConnector";
        public string BankCode => "MOCKBANK";
        public bool IsEnabled => _config.Enabled;

        public MockBankConnector(
            IOptions<MockBankConnectorConfiguration> config,
            ILogger<MockBankConnector> logger)
        {
            _config = config.Value;
            _logger = logger;
            _scenarios = new Dictionary<string, MockTransactionScenario>(StringComparer.OrdinalIgnoreCase);

            InitializeDefaultScenarios();
        }

        private void InitializeDefaultScenarios()
        {
            _scenarios["scenario-a-ack-no-debit"] = new MockTransactionScenario
            {
                ScenarioName = "ACK but no debit",
                AckReceived = true,
                AckTimestamp = DateTime.UtcNow.AddMinutes(-180),
                DebitConfirmed = false,
                GpiStatus = "ACSP",
                CorrespondentHold = false,
                InboundVisible = false,
                CreditPosted = false
            };

            _scenarios["scenario-b-truncated-uetr"] = new MockTransactionScenario
            {
                ScenarioName = "Debit observed but truncated UETR on gpi",
                AckReceived = true,
                AckTimestamp = DateTime.UtcNow.AddMinutes(-120),
                DebitConfirmed = true,
                DebitTimestamp = DateTime.UtcNow.AddMinutes(-90),
                NostroReference = "NOSTRO-REF-12345",
                GpiStatus = "ACSP",
                ObservedUetrTruncated = true,
                CorrespondentHold = false,
                InboundVisible = false,
                CreditPosted = false
            };

            _scenarios["scenario-c-correspondent-hold"] = new MockTransactionScenario
            {
                ScenarioName = "Correspondent hold",
                AckReceived = true,
                AckTimestamp = DateTime.UtcNow.AddMinutes(-240),
                DebitConfirmed = true,
                DebitTimestamp = DateTime.UtcNow.AddMinutes(-210),
                NostroReference = "NOSTRO-REF-67890",
                GpiStatus = "ACSP",
                CorrespondentHold = true,
                HoldReason = "Compliance review pending",
                HoldStartedAt = DateTime.UtcNow.AddMinutes(-180),
                InboundVisible = false,
                CreditPosted = false
            };

            _scenarios["scenario-d-duplicate"] = new MockTransactionScenario
            {
                ScenarioName = "Potential duplicate",
                AckReceived = true,
                AckTimestamp = DateTime.UtcNow.AddMinutes(-60),
                DebitConfirmed = true,
                DebitTimestamp = DateTime.UtcNow.AddMinutes(-45),
                NostroReference = "NOSTRO-REF-DUPLICATE",
                GpiStatus = "ACSP",
                CorrespondentHold = false,
                InboundVisible = true,
                InboundTimestamp = DateTime.UtcNow.AddMinutes(-30),
                CreditPosted = false,
                IsDuplicate = true
            };

            _scenarios["scenario-e-settled"] = new MockTransactionScenario
            {
                ScenarioName = "Fully settled",
                AckReceived = true,
                AckTimestamp = DateTime.UtcNow.AddMinutes(-300),
                DebitConfirmed = true,
                DebitTimestamp = DateTime.UtcNow.AddMinutes(-270),
                NostroReference = "NOSTRO-REF-SETTLED",
                GpiStatus = "ACCC",
                CorrespondentHold = false,
                InboundVisible = true,
                InboundTimestamp = DateTime.UtcNow.AddMinutes(-180),
                CreditPosted = true,
                CreditTimestamp = DateTime.UtcNow.AddMinutes(-120),
                CreditReference = "CREDIT-REF-FINAL"
            };

            _scenarios["scenario-f-new"] = new MockTransactionScenario
            {
                ScenarioName = "New transaction - no data yet",
                AckReceived = false,
                DebitConfirmed = false,
                GpiStatus = null,
                CorrespondentHold = false,
                InboundVisible = false,
                CreditPosted = false
            };
        }

        public void RegisterScenario(string uetr, MockTransactionScenario scenario)
        {
            _scenarios[uetr.ToLowerInvariant()] = scenario;
            _logger.LogInformation("Registered mock scenario for UETR {Uetr}: {ScenarioName}", uetr, scenario.ScenarioName);
        }

        public void ClearScenarios()
        {
            _scenarios.Clear();
            InitializeDefaultScenarios();
        }

        private MockTransactionScenario GetScenario(string uetr)
        {
            if (_scenarios.TryGetValue(uetr.ToLowerInvariant(), out var scenario))
            {
                return scenario;
            }

            if (uetr.StartsWith("scenario-", StringComparison.OrdinalIgnoreCase))
            {
                var scenarioKey = uetr.ToLowerInvariant();
                if (_scenarios.TryGetValue(scenarioKey, out var namedScenario))
                {
                    return namedScenario;
                }
            }

            return _scenarios["scenario-f-new"];
        }

        public Task<bool> TestConnectionAsync(CancellationToken cancellationToken = default)
        {
            _logger.LogDebug("Mock connector connection test - always returns true");
            return Task.FromResult(true);
        }

        public Task<MessageAckResult> GetAckStatusAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var scenario = GetScenario(uetr);
            var result = new MessageAckResult
            {
                Uetr = uetr,
                Success = true,
                AckReceived = scenario.AckReceived,
                AckTimestamp = scenario.AckTimestamp,
                AckReference = scenario.AckReceived ? $"ACK-{uetr[..8].ToUpperInvariant()}" : null,
                AckType = scenario.AckReceived ? "MT012" : null,
                AckStatus = scenario.AckReceived ? "ACCEPTED" : "PENDING",
                ParsedFields = new Dictionary<string, string>
                {
                    ["scenario"] = scenario.ScenarioName,
                    ["mockConnector"] = "true"
                }
            };

            _logger.LogDebug("Mock ACK status for {Uetr}: AckReceived={AckReceived}", uetr, result.AckReceived);
            return Task.FromResult(result);
        }

        public Task<IEnumerable<MessageAckResult>> GetAckStatusBatchAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
        {
            var results = uetrs.Select(uetr => GetAckStatusAsync(uetr, cancellationToken).Result);
            return Task.FromResult(results);
        }

        public Task<NostroStatusResult> GetNostroStatusAsync(string uetr, decimal amount, string currency, CancellationToken cancellationToken = default)
        {
            var scenario = GetScenario(uetr);
            var observedUetr = scenario.ObservedUetrTruncated ? uetr[..35] : uetr;

            var result = new NostroStatusResult
            {
                Uetr = uetr,
                Success = true,
                DebitConfirmed = scenario.DebitConfirmed,
                DebitTimestamp = scenario.DebitTimestamp,
                NostroReference = scenario.NostroReference,
                Mt900Reference = scenario.DebitConfirmed ? $"MT900-{uetr[..8].ToUpperInvariant()}" : null,
                DebitAmount = scenario.DebitConfirmed ? amount : null,
                DebitCurrency = scenario.DebitConfirmed ? currency : null,
                NostroAccountNumber = scenario.DebitConfirmed ? "NL91ABNA0417164300" : null,
                ObservedUetr = scenario.DebitConfirmed ? observedUetr : null,
                UetrMismatch = scenario.ObservedUetrTruncated,
                UetrTruncated = scenario.ObservedUetrTruncated,
                ParsedFields = new Dictionary<string, string>
                {
                    ["scenario"] = scenario.ScenarioName,
                    ["mockConnector"] = "true"
                }
            };

            _logger.LogDebug("Mock nostro status for {Uetr}: DebitConfirmed={DebitConfirmed}, UetrTruncated={UetrTruncated}", 
                uetr, result.DebitConfirmed, result.UetrTruncated);
            return Task.FromResult(result);
        }

        public Task<NostroStatusResult> GetNostroStatusByReferenceAsync(string nostroRef, CancellationToken cancellationToken = default)
        {
            var result = new NostroStatusResult
            {
                NostroReference = nostroRef,
                Success = true,
                DebitConfirmed = true,
                DebitTimestamp = DateTime.UtcNow.AddMinutes(-60),
                Mt900Reference = $"MT900-{nostroRef}",
                DebitAmount = 10000.00m,
                DebitCurrency = "EUR",
                NostroAccountNumber = "NL91ABNA0417164300",
                ParsedFields = new Dictionary<string, string>
                {
                    ["mockConnector"] = "true"
                }
            };

            return Task.FromResult(result);
        }

        public Task<IEnumerable<NostroStatusResult>> GetNostroStatusBatchAsync(IEnumerable<NostroQuery> queries, CancellationToken cancellationToken = default)
        {
            var results = queries.Select(q => GetNostroStatusAsync(q.Uetr, q.Amount, q.Currency, cancellationToken).Result);
            return Task.FromResult(results);
        }

        public Task<GpiStatusResult> GetGpiStatusAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var scenario = GetScenario(uetr);
            var observedUetr = scenario.ObservedUetrTruncated ? uetr[..35] : uetr;

            var result = new GpiStatusResult
            {
                Uetr = uetr,
                Success = true,
                GpiStatus = scenario.GpiStatus ?? "PDNG",
                GpiStatusCode = scenario.GpiStatus switch
                {
                    "ACCC" => "COMPLETED",
                    "ACSP" => "IN_PROGRESS",
                    "RJCT" => "REJECTED",
                    _ => "PENDING"
                },
                LastUpdateTimestamp = DateTime.UtcNow.AddMinutes(-30),
                ObservedUetr = observedUetr,
                UetrMismatch = scenario.ObservedUetrTruncated,
                UetrTruncated = scenario.ObservedUetrTruncated,
                CorrespondentBankCode = "DEUTDEFF",
                CorrespondentBankName = "Deutsche Bank AG",
                CorrespondentHold = scenario.CorrespondentHold,
                HoldReason = scenario.HoldReason,
                HoldStartedAt = scenario.HoldStartedAt,
                SettledAmount = scenario.CreditPosted ? 10000.00m : null,
                SettledCurrency = scenario.CreditPosted ? "EUR" : null,
                SettledTimestamp = scenario.CreditTimestamp,
                Legs = new List<GpiLegStatus>
                {
                    new GpiLegStatus
                    {
                        LegNumber = 1,
                        BankCode = "ABNANL2A",
                        BankName = "ABN AMRO Bank N.V.",
                        Status = scenario.DebitConfirmed ? "COMPLETED" : "PENDING",
                        Timestamp = scenario.DebitTimestamp,
                        Amount = 10000.00m,
                        Currency = "EUR",
                        Reference = scenario.NostroReference
                    },
                    new GpiLegStatus
                    {
                        LegNumber = 2,
                        BankCode = "DEUTDEFF",
                        BankName = "Deutsche Bank AG",
                        Status = scenario.CorrespondentHold ? "ON_HOLD" : (scenario.InboundVisible ? "COMPLETED" : "PENDING"),
                        Timestamp = scenario.InboundTimestamp,
                        Amount = 10000.00m,
                        Currency = "EUR"
                    },
                    new GpiLegStatus
                    {
                        LegNumber = 3,
                        BankCode = "RABONL2U",
                        BankName = "Rabobank",
                        Status = scenario.CreditPosted ? "COMPLETED" : "PENDING",
                        Timestamp = scenario.CreditTimestamp,
                        Amount = scenario.CreditPosted ? 10000.00m : null,
                        Currency = scenario.CreditPosted ? "EUR" : null,
                        Reference = scenario.CreditReference
                    }
                },
                ParsedFields = new Dictionary<string, string>
                {
                    ["scenario"] = scenario.ScenarioName,
                    ["mockConnector"] = "true"
                }
            };

            _logger.LogDebug("Mock GPI status for {Uetr}: Status={GpiStatus}, CorrespondentHold={CorrespondentHold}", 
                uetr, result.GpiStatus, result.CorrespondentHold);
            return Task.FromResult(result);
        }

        public Task<IEnumerable<GpiStatusResult>> GetGpiStatusBatchAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
        {
            var results = uetrs.Select(uetr => GetGpiStatusAsync(uetr, cancellationToken).Result);
            return Task.FromResult(results);
        }

        public Task<InboundVisibilityResult> GetInboundVisibilityAsync(string uetr, decimal amount, string currency, CancellationToken cancellationToken = default)
        {
            var scenario = GetScenario(uetr);
            var observedUetr = scenario.ObservedUetrTruncated ? uetr[..35] : uetr;

            var result = new InboundVisibilityResult
            {
                Uetr = uetr,
                Success = true,
                InboundVisible = scenario.InboundVisible,
                InboundTimestamp = scenario.InboundTimestamp,
                InboundReference = scenario.InboundVisible ? $"INBOUND-{uetr[..8].ToUpperInvariant()}" : null,
                CreditPosted = scenario.CreditPosted,
                CreditTimestamp = scenario.CreditTimestamp,
                CreditReference = scenario.CreditReference,
                CreditAmount = scenario.CreditPosted ? amount : null,
                CreditCurrency = scenario.CreditPosted ? currency : null,
                BeneficiaryAccountNumber = "NL91RABO0315273637",
                BeneficiaryName = "Test Beneficiary",
                ObservedUetr = scenario.InboundVisible ? observedUetr : null,
                UetrMismatch = scenario.ObservedUetrTruncated && scenario.InboundVisible,
                UetrTruncated = scenario.ObservedUetrTruncated && scenario.InboundVisible,
                ParsedFields = new Dictionary<string, string>
                {
                    ["scenario"] = scenario.ScenarioName,
                    ["mockConnector"] = "true",
                    ["isDuplicate"] = scenario.IsDuplicate.ToString()
                }
            };

            _logger.LogDebug("Mock inbound visibility for {Uetr}: InboundVisible={InboundVisible}, CreditPosted={CreditPosted}", 
                uetr, result.InboundVisible, result.CreditPosted);
            return Task.FromResult(result);
        }

        public Task<IEnumerable<InboundVisibilityResult>> GetInboundVisibilityBatchAsync(IEnumerable<InboundVisibilityQuery> queries, CancellationToken cancellationToken = default)
        {
            var results = queries.Select(q => GetInboundVisibilityAsync(q.Uetr, q.Amount, q.Currency, cancellationToken).Result);
            return Task.FromResult(results);
        }
    }

    /// <summary>
    /// Configuration for mock bank connector.
    /// </summary>
    public class MockBankConnectorConfiguration
    {
        public bool Enabled { get; set; } = true;
        public int SimulatedDelayMs { get; set; } = 0;
        public double FailureRate { get; set; } = 0.0;
    }

    /// <summary>
    /// Defines a mock transaction scenario for testing.
    /// </summary>
    public class MockTransactionScenario
    {
        public string ScenarioName { get; set; } = string.Empty;
        public bool AckReceived { get; set; }
        public DateTime? AckTimestamp { get; set; }
        public bool DebitConfirmed { get; set; }
        public DateTime? DebitTimestamp { get; set; }
        public string? NostroReference { get; set; }
        public string? GpiStatus { get; set; }
        public bool ObservedUetrTruncated { get; set; }
        public bool CorrespondentHold { get; set; }
        public string? HoldReason { get; set; }
        public DateTime? HoldStartedAt { get; set; }
        public bool InboundVisible { get; set; }
        public DateTime? InboundTimestamp { get; set; }
        public bool CreditPosted { get; set; }
        public DateTime? CreditTimestamp { get; set; }
        public string? CreditReference { get; set; }
        public bool IsDuplicate { get; set; }
    }
}
