namespace KoreNet.Krpt.Tests;

internal static class KrptTestTimeouts
{
    /// <summary>
    /// Guard so a hung test fails instead of hanging the run. This is NOT the bound under test:
    /// these tests hold the transport open deliberately, so any finite wait still fails if the
    /// handler's own deadline is missing — the assertions are the exception type, the token
    /// identity and the emitted audits, none of which this value affects.
    ///
    /// It was previously an arbitrary 2s-15s spread. Anything near the handler's 5s terminal
    /// deadline leaves too little slack and flakes under parallel build load, which made a
    /// single green run weak evidence.
    /// </summary>
    internal static readonly TimeSpan HarnessGuard = TimeSpan.FromSeconds(30);
}
