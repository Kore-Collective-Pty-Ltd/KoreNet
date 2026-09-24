namespace KoreNet.AccountsOrchestrator.Module.Models;

public class KycRegistry
{
    public Dictionary<string, KycStatus> Entities { get; set; } = new()
    {
        { "Kore Collective Pty Ltd", KycStatus.KYC_COMPLETE },
        { "Mudzimrema Group", KycStatus.KYC_REFERENCE_LOADED }
    };

    public Dictionary<string, KycStatus> Persons { get; set; } = new()
    {
        { "BW Maiden", KycStatus.KYC_COMPLETE },
        { "Dr Agrippa Damba", KycStatus.KYC_COMPLETE },
        { "TM Mokoena", KycStatus.KYC_PENDING },
        { "Manny Portes", KycStatus.KYC_PENDING },
        { "Julius Divinagracia", KycStatus.KYC_PENDING }
    };

    public bool IsEntityKycComplete(string entityName)
    {
        return Entities.TryGetValue(entityName, out var status) && status == KycStatus.KYC_COMPLETE;
    }

    public bool IsPersonKycComplete(string personName)
    {
        return Persons.TryGetValue(personName, out var status) && status == KycStatus.KYC_COMPLETE;
    }

    public bool AreAllSignatoriesKycComplete(IEnumerable<string> signatories)
    {
        return signatories.All(IsPersonKycComplete);
    }

    public List<string> GetPendingKycSignatories(IEnumerable<string> signatories)
    {
        return signatories.Where(s => !IsPersonKycComplete(s)).ToList();
    }

    public void UpdateEntityKycStatus(string entityName, KycStatus status)
    {
        Entities[entityName] = status;
    }

    public void UpdatePersonKycStatus(string personName, KycStatus status)
    {
        Persons[personName] = status;
    }
}
