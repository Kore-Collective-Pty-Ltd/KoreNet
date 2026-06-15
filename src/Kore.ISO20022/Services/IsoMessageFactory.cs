namespace Kore.ISO20022.Services;

public interface IIsoMessageFactory
{
    string CreatePain001Message(object paymentData);
    string CreatePacs008Message(object paymentData);
}

public class IsoMessageFactory : IIsoMessageFactory
{
    public string CreatePain001Message(object paymentData)
    {
        return "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pain.001.001.09\"></Document>";
    }
    
    public string CreatePacs008Message(object paymentData)
    {
        return "<?xml version=\"1.0\" encoding=\"UTF-8\"?><Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08\"></Document>";
    }
}
