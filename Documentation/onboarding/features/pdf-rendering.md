# PDF Rendering & Document Artifacts (§58)

Binary output for the Document Factory: generated documents render to real
PDF bytes, persisted with content-addressed SHA-256 hashes and verified on
read — no third-party rendering dependency.

## Spec → code map

| Concern | File |
|---|---|
| Dependency-free PDF 1.4 writer | `Engines/PdfWriter.cs` |
| Render + store + hash-verify | `Services/DocumentRenderService.cs` (`IScopedService`) |
| Artifact entity (`onboarding.document_artifacts`) | `Entities/DocumentArtifactEntities.cs` |
| REST surface `api/documents/*` | `Controllers/DocumentArtifactController.cs` |
| MSSQL schema | `sql/046_document_artifacts.sql` |
| Tests | `UniversalOnboarding.Module.Tests/DocumentRenderTests.cs` |

## Guarantees

- **Deterministic**: no timestamps or random IDs — the trailer `/ID` derives
  from the document hash; same input → byte-identical output → stable hash.
- **Integrity**: `verify` recomputes SHA-256 over stored `varbinary(max)`
  content vs stored hash — tamper detectable.
- **Layout limits (honest)**: text-only, Helvetica/Helvetica-Bold, US Letter,
  ~105-char wrap, Latin-1 folding for non-ASCII. No embedded fonts, images or
  tables — sufficient for evidence/approval/certificate documents.
