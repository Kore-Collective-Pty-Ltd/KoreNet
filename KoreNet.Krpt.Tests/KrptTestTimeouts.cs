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
    ///
    /// 30s was still too tight on shared CI runners: with ~10k tests saturating the thread pool,
    /// the handler's 5s deadline continuation can be queued for 25s+, so the guard fired first
    /// and whichever cancellation-bound tests were in flight failed with TimeoutException.
    /// </summary>
    internal static readonly TimeSpan HarnessGuard = TimeSpan.FromSeconds(120);
}
