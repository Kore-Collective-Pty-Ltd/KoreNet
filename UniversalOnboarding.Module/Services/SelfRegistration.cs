namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Fleet self-registration contract. Any feature service implementing this
/// interface is auto-registered (scoped) by Program.cs assembly scan — feature
/// agents MUST implement this instead of editing Program.cs.
/// </summary>
public interface IScopedService { }
