using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class ComplianceContractConfig
{
    public string Blockchain { get; set; } = "Ethereum";
    public List<string> Rules { get; set; } = new();
    public decimal TransactionLimit { get; set; }
    public bool RequireKYC { get; set; } = true;
    public bool AutomateAML { get; set; } = true;
}

public class TravelRuleData
{
    public string OriginatorName { get; set; } = string.Empty;
    public string OriginatorAddress { get; set; } = string.Empty;
    public string BeneficiaryName { get; set; } = string.Empty;
    public string BeneficiaryAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
}

public class SmartContractDeploymentResult
{
    public bool Success { get; set; }
    public string ContractAddress { get; set; } = string.Empty;
    public string DeploymentTxHash { get; set; } = string.Empty;
    public string Blockchain { get; set; } = string.Empty;
    public List<string> ComplianceRules { get; set; } = new();
    public DateTime DeployedTimestamp { get; set; }
    public long GasUsed { get; set; }
    public string ContractType { get; set; } = string.Empty;
}

public class SmartContractExecutionResult
{
    public bool Success { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string FunctionCalled { get; set; } = string.Empty;
    public string Result { get; set; } = string.Empty;
    public long GasUsed { get; set; }
    public DateTime ExecutedTimestamp { get; set; }
    public List<string> EventsEmitted { get; set; } = new();
}

public class ComplianceEvent
{
    public string EventName { get; set; } = string.Empty;
    public long BlockNumber { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Data { get; set; } = string.Empty;
}
