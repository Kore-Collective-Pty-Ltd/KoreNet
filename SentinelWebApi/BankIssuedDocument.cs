namespace SentinelWebApi;

/// <summary>
/// Guards against composing bank payment evidence locally.
/// </summary>
/// <remarks>
/// MT103s, transaction slips and payment traces are issued by a bank. Composing one
/// here would assert a payment the bank never saw, so the only honest result is a
/// refusal. Callers take the bank-issued document from the bank rail response.
/// </remarks>
public static class BankIssuedDocument
{
    public static Task<string> RequiredAsync(string generatorName) =>
        Task.FromException<string>(Required(generatorName));

    public static NotSupportedException Required(string generatorName) =>
        new($"{generatorName} cannot produce payment evidence. MT103s and payment slips " +
            "are issued by the bank; use the reference returned by the authorised bank rail.");
}
