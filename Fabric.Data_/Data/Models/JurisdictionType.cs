namespace Fabric.Data.Data.Models
{
    public enum JurisdictionType
    {
        /// <summary>Persisted value that does not map to a known jurisdiction (legacy free-text such as "NETHERLANDS").</summary>
        Unknown = -1,
        SARB = 0,
        Barclays = 1,
        Ithala = 2,
        Oman = 3,
        Philippines = 4,
        HongKong = 5,
        US = 6,
        JPMorgan = 7
    }
}
