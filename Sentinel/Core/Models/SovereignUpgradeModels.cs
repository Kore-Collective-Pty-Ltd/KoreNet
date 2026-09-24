using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class SovereignUpgradeRequest
{
    public SovereignMetadata Metadata { get; set; }
    public SovereignTechnology Technology { get; set; }
    public SovereignCompliance Compliance { get; set; }
    public SovereignLegal Legal { get; set; }
    public SovereignScripts Scripts { get; set; }
    public SovereignExecution Execution { get; set; }
}

public class SovereignUpgradeResult
{
    public string OperationId { get; set; }
    public string Status { get; set; }
    public string Error { get; set; }
    public PoSAConsensusResult ConsensusUpgrade { get; set; }
    public SovereignSmartContractDeploymentResult SmartContractDeployment { get; set; }
    public object ComplianceValidation { get; set; }
    public DateTime ExecutedAt { get; set; }
    public string LICKSignature { get; set; }
}

public class SovereignMetadata
{
    public string Name { get; set; }
    public string Version { get; set; }
    public DateTime EffectiveDate { get; set; }
    public GoverningLaw GoverningLaw { get; set; }
}

public class GoverningLaw
{
    public string Default { get; set; }
    public Dictionary<string, string> Overrides { get; set; }
}

public class SovereignTechnology
{
    public KoreChainConfig KoreChain { get; set; }
    public SmartContractsConfig SmartContracts { get; set; }
    public KoreIdConfig KoreId { get; set; }
}

public class KoreChainConfig
{
    public ConsensusUpgrade ConsensusUpgrade { get; set; }
}

public class ConsensusUpgrade
{
    public string Type { get; set; }
    public List<string> Validators { get; set; }
}

public class SmartContractsConfig
{
    public KoreSovereignBridge KoreSovereignBridge { get; set; }
}

public class KoreSovereignBridge
{
    public string Bytecode { get; set; }
    public string IPFS { get; set; }
    public ComplianceConfig Compliance { get; set; }
}

public class ComplianceConfig
{
    public List<string> SovereignWhitelist { get; set; }
    public string SanctionsOracle { get; set; }
}

public class KoreIdConfig
{
    public SovereignAttestations SovereignAttestations { get; set; }
}

public class SovereignAttestations
{
    public List<string> Required { get; set; }
    public string OnchainProof { get; set; }
}

public class SovereignCompliance
{
    public Dictionary<string, object> ModularLayers { get; set; }
    public Dictionary<string, object> SovereignOverrides { get; set; }
}

public class SovereignLegal
{
    public IPOwnership IPOwnership { get; set; }
    public Enforcement Enforcement { get; set; }
}

public class IPOwnership
{
    public string Holder { get; set; }
    public List<string> Patents { get; set; }
    public License License { get; set; }
}

public class License
{
    public string Type { get; set; }
    public Jurisdictions Jurisdictions { get; set; }
}

public class Jurisdictions
{
    public List<string> Excluded { get; set; }
}

public class Enforcement
{
    public Killswitch Killswitch { get; set; }
}

public class Killswitch
{
    public string Address { get; set; }
    public List<string> Triggers { get; set; }
}

public class SovereignScripts
{
    public List<PreflightScript> Preflight { get; set; }
    public DeployScripts Deploy { get; set; }
    public List<PostDeployScript> PostDeploy { get; set; }
}

public class PreflightScript
{
    public string Name { get; set; }
    public string Cmd { get; set; }
    public string Timeout { get; set; }
}

public class DeployScripts
{
    public ChainScript Chain { get; set; }
    public ContractsScript Contracts { get; set; }
}

public class ChainScript
{
    public string Cmd { get; set; }
    public string ExpectedOutput { get; set; }
}

public class ContractsScript
{
    public string Cmd { get; set; }
    public string GasLimit { get; set; }
}

public class PostDeployScript
{
    public string Name { get; set; }
    public string Cmd { get; set; }
}

public class SovereignExecution
{
    public ExecutionRequires Requires { get; set; }
    public RevocationConfig Revocation { get; set; }
}

public class ExecutionRequires
{
    public List<string> Multisig { get; set; }
    public List<string> Conditions { get; set; }
}

public class RevocationConfig
{
    public List<string> Conditions { get; set; }
    public string Action { get; set; }
}

public class MultisigValidationResult
{
    public bool IsValid { get; set; }
    public int ValidSigners { get; set; }
    public int RequiredSigners { get; set; }
    public DateTime ValidatedAt { get; set; }
}

public class PoSAConsensusResult
{
    public string ConsensusType { get; set; }
    public List<SovereignValidator> Validators { get; set; }
    public string DeploymentStatus { get; set; }
    public string Error { get; set; }
    public long BlockHeight { get; set; }
    public DateTime DeployedAt { get; set; }
}

public class SovereignValidator
{
    public string Address { get; set; }
    public string AuthorityLevel { get; set; }
    public string Status { get; set; }
    public DateTime ValidatedAt { get; set; }
}

public class SovereignSmartContractDeploymentResult
{
    public string ContractName { get; set; }
    public string Bytecode { get; set; }
    public string IPFSHash { get; set; }
    public ComplianceConfig ComplianceConfig { get; set; }
    public string DeploymentAddress { get; set; }
    public string DeploymentStatus { get; set; }
    public string Error { get; set; }
    public long GasUsed { get; set; }
    public DateTime DeployedAt { get; set; }
}

public class PreflightResult
{
    public bool Success { get; set; }
    public string Error { get; set; }
}

public class PostDeploymentResult
{
    public bool Success { get; set; }
    public string Error { get; set; }
}
