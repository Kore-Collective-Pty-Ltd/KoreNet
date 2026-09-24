from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

CS_ROOTS = (
    "Common.Fabric",
    "KMA.Module",
    "KoreNet.API",
    "Banking.Module",
    "Banks.Module",
    "CorridorManagement.Module",
    "NodeManagement.Module",
    "NostroManagement.Module",
    "Rails.Module",
    "SettlementClearing.Module",
    "ToggleManagement.Module",
    "UnifiedAccountView.Module",
    "src/modules",
)
PY_ROOTS = ("api", "banking", "korenet_infrastructure", "services")
EXCLUDED_PARTS = {
    "bin",
    "obj",
    "tests",
    "test",
    "migrations",
    "__pycache__",
    "node_modules",
}

CS_FORBIDDEN = (
    re.compile(r"(?i)(?:var\s+uetr|uetr\s*=|UETR\s*=).*?\?\?\s*Guid\.NewGuid"),
    re.compile(r'(?i)GetValueOrDefault\("uetr"\).*?\?\?'),
    re.compile(r"(?i)Uetr\s*=\s*transaction\.Uetr\s*\?\?"),
)
PY_FORBIDDEN = (
    re.compile(r"(?i)(?:uetr|['\"]uetr['\"])\s*(?:=|:)?.*?\bor\s+(?:str\()?uuid\.uuid4\("),
    re.compile(r"(?i)(?:get|pop)\(['\"]uetr['\"].*?\bor\s+.*?uuid"),
)


def _production_files(roots: tuple[str, ...], suffix: str):
    for relative_root in roots:
        root = REPO_ROOT / relative_root
        if not root.exists():
            continue
        for path in root.rglob(f"*{suffix}"):
            relative = path.relative_to(REPO_ROOT)
            if any(part.lower() in EXCLUDED_PARTS for part in relative.parts):
                continue
            yield path, relative


def _find_forbidden(roots: tuple[str, ...], suffix: str, patterns):
    findings = []
    for path, relative in _production_files(roots, suffix):
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1
        ):
            if any(pattern.search(line) for pattern in patterns):
                findings.append(f"{relative.as_posix()}:{line_number}:{line.strip()}")
    return findings


def test_no_downstream_csharp_uetr_generation_fallbacks() -> None:
    findings = _find_forbidden(CS_ROOTS, ".cs", CS_FORBIDDEN)
    assert findings == [], "Downstream C# code must require/pass UETR:\n" + "\n".join(findings)


def test_no_downstream_python_uetr_generation_fallbacks() -> None:
    findings = _find_forbidden(PY_ROOTS, ".py", PY_FORBIDDEN)
    assert findings == [], "Downstream Python code must require/pass UETR:\n" + "\n".join(findings)


def test_shared_uetr_contract_rejects_missing_and_non_v4() -> None:
    source = (REPO_ROOT / "Common.Fabric/Validation/UetrContract.cs").read_text(
        encoding="utf-8"
    )
    assert "string.IsNullOrWhiteSpace" in source
    assert "Guid.TryParse" in source
    assert "canonical[14] != '4'" in source
    assert "return canonical" in source


def test_global_kip_escrow_requires_caller_uetr_before_side_effects() -> None:
    source = (
        REPO_ROOT / "Common.Fabric/Services/GlobalKIPResetEscrowOmnifinalOrchestrator.cs"
    ).read_text(encoding="utf-8-sig")
    method = source.split("ExecuteEscrowSettlementOmnifinalMXAsync(", 2)[2]
    validation = "UetrContract.RequireCanonical(request.Uetr, nameof(request.Uetr))"

    assert validation in method
    assert method.index(validation) < method.index("EscrowSettlementOmnifinalStarted")

    step_four = source.split("ExecuteOmnifinalStep4PaymentInstructionAsync(", 2)[2]
    step_four = step_four.split("ExecuteOmnifinalStep5DualSignOffAsync(", 1)[0]
    assert "Guid.NewGuid().ToString(\"N\").ToUpperInvariant()" not in step_four
    assert "Uetr = uetr" in step_four
