namespace Common.Fabric.Security
{
    public interface ILickSigner
    {
        string Sign(string body, long ts);
        bool Verify(string body, long ts, string hexSignature);
    }
}
