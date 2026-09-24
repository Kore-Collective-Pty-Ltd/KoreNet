namespace KoreNet.AccountsOrchestrator.Module.Models;

public class AuthorityModel
{
    public OperatingEntity OperatingEntity { get; set; } = new();
    public SovereignGovernance SovereignGovernance { get; set; } = new();
    public OwnershipEntity OwnershipEntity { get; set; } = new();
    public RegulatoryVehicle RegulatoryVehicle { get; set; } = new();
    public SovereignPrincipal SovereignPrincipal { get; set; } = new();
}

public class OperatingEntity
{
    public string Name { get; set; } = "Kore Collective Pty Ltd";
    public bool HoldsBankAccounts { get; set; } = true;
}

public class SovereignGovernance
{
    public string Name { get; set; } = "Kore Nation Sovereign DAO Cooperative";
    public bool HoldsBankAccounts { get; set; } = false;
    public bool TradingProhibited { get; set; } = true;
    public List<string> Functions { get; set; } = new() { "governance", "mandate_issuance" };
}

public class OwnershipEntity
{
    public string Name { get; set; } = "Kore Holdings";
    public bool ExecutesSettlement { get; set; } = false;
    public List<string> Functions { get; set; } = new() { "ownership", "capital_governance" };
}

public class RegulatoryVehicle
{
    public string Name { get; set; } = "Mudzimrema Group";
    public List<string> TradingAs { get; set; } = new() 
    { 
        "African Central Bank (ACB)", 
        "African Finance Regulatory Authority (AFRA)" 
    };
    public bool ExecutesSettlement { get; set; } = false;
    public List<string> Signatories { get; set; } = new() { "BW Maiden", "Dr Agrippa Damba" };
    public QuorumRequirement Quorum { get; set; } = new() { Mode = QuorumMode.Dual, Required = 2 };
}

public class SovereignPrincipal
{
    public string Name { get; set; } = "Kingdom of the Philippine Islands";
    public string SovereignHead { get; set; } = "Julius Divinagracia";
    public List<string> Signatories { get; set; } = new() { "Manny Portes", "BW Maiden", "TM Mokoena" };
    public QuorumRequirement Quorum { get; set; } = new() 
    { 
        Mode = QuorumMode.AnyTwoWithAnchor, 
        Required = 2, 
        AnchorRequiredOneOf = new List<string> { "BW Maiden", "TM Mokoena" } 
    };
}

public class QuorumRequirement
{
    public QuorumMode Mode { get; set; }
    public int Required { get; set; }
    public List<string>? AnchorRequiredOneOf { get; set; }
}
