namespace Common.Fabric.Payments
{
    public interface IIso20022Mapper
    {
        InternalTransfer MapPacs008(string xml);
    }

    public class Iso20022MapperStub : IIso20022Mapper
    {
        public InternalTransfer MapPacs008(string xml)
        {
            return new InternalTransfer { Amount = 0m, Currency = "USD", Beneficiary = "", Debtor = "" };
        }
    }
}
