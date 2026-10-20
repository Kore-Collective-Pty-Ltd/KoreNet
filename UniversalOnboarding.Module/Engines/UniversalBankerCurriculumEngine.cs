namespace UniversalOnboarding.Module.Engines;

public sealed class UniversalBankerCurriculumEngine
{
    public static readonly IReadOnlyList<AcademyCurriculumEngine.CourseDefinition> AdditionalCourses =
    [
        new("universal-settlement", "Universal Settlement Operations", "settlement", "advanced", 180),
        new("ledger-truth", "Ledger Truth and Transaction Forensics", "ledger", "advanced", 180),
        new("swift-investigation", "SWIFT and Payment Confirmation", "payments", "advanced", 120),
        new("bank-node-operations", "Bank, Agent, Edge and Core Banking Operations", "infrastructure", "advanced", 120),
        new("banker-authority", "Competence, Licence, Mandate and Segregation of Duties", "governance", "advanced", 120),
        new("banker-capstone", "Universal Banking Multi-Fault Capstone", "banking", "advanced", 240),
        new("cross-bank-barriers", "Institutional Sovereignty and Information Barriers", "governance", "advanced", 120),
        new("banker-chaos", "Blind Banking Failure Diagnosis", "resilience", "advanced", 180),
        new("tiger-team-command", "Tiger Team Mission and Incident Command", "operations", "advanced", 180)
    ];

    public IReadOnlyList<AcademyCurriculumEngine.CourseDefinition> Catalog =>
        AcademyCurriculumEngine.Catalog.Concat(AdditionalCourses).ToArray();

    public IReadOnlyList<string> Resolve(string designation)
    {
        if (designation is not ("KCUB" or "IKUB" or "KCUB-TL"))
            throw new ArgumentException("Unknown Universal Banker designation.", nameof(designation));
        var existing = new AcademyCurriculumEngine();
        var courses = existing.ResolveCourses("bank_admin")
            .Concat(existing.ResolveCourses("treasury_officer"))
            .Concat(existing.ResolveCourses("compliance_officer"))
            .Concat(AdditionalCourses.Take(6).Select(course => course.CourseKey)).ToList();
        if (designation is "IKUB" or "KCUB-TL")
            courses.AddRange(["cross-bank-barriers", "banker-chaos"]);
        if (designation == "KCUB-TL") courses.Add("tiger-team-command");
        return courses.Distinct(StringComparer.Ordinal).ToArray();
    }
}