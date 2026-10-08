"""Block 07 has one canonical commitment owner; the others must not drift into it.

The decision is that `korenet_infrastructure/genesis/block07_canonical.py` owns the
canonical commitment. That is only real while the other implementations stay out of
the role, so these pin the boundary rather than describing it.

Two defects in the .NET module are already fixed on main and are pinned here because
both were silent: a commitment derived from wall-clock input can never be recomputed,
and a read path that returns a different hash than the write path produced looks
authoritative while meaning nothing.

Source is read rather than executed so this runs without a .NET SDK.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOTNET_SERVICE = (
    ROOT / "GenesisBlock07.Module" / "Services" / "GenesisBlock07Service.cs"
)
CANONICAL = ROOT / "korenet_infrastructure" / "genesis" / "block07_canonical.py"

# Any of these inside a commitment computation makes it unrecomputable.
NON_DETERMINISTIC = re.compile(
    r"DateTime\.UtcNow|\.Ticks|Guid\.NewGuid|new Random|Random\.Shared"
)


def csharp_method_body(source: str, signature_fragment: str) -> str:
    """The body of the first method whose signature contains the fragment.

    Brace-matched rather than line-sliced so an edit that grows the method cannot
    quietly move code out of what the test inspects.
    """
    start = source.find(signature_fragment)
    assert start != -1, f"method not found: {signature_fragment}"
    opening = source.find("{", start)
    assert opening != -1, f"no body for: {signature_fragment}"
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening : index + 1]
    raise AssertionError(f"unbalanced braces in: {signature_fragment}")


@pytest.fixture(scope="module")
def dotnet_source() -> str:
    assert DOTNET_SERVICE.exists(), f"missing {DOTNET_SERVICE}"
    return DOTNET_SERVICE.read_text(encoding="utf-8")


def test_canonical_commitment_has_exactly_one_definition():
    """Two modules defining a commitment domain is two competing commitments."""
    definers = [
        path
        for path in ROOT.rglob("*.py")
        if ".git" not in path.parts
        and "node_modules" not in path.parts
        and not any(
            part.startswith("build-stage-") for part in path.parts
        )
        and re.search(
            r"^COMMITMENT_DOMAIN\s*=",
            path.read_text(encoding="utf-8", errors="ignore"),
            re.M,
        )
    ]
    assert definers == [CANONICAL], f"expected only {CANONICAL.name}, found {definers}"


@pytest.mark.parametrize(
    "signature",
    ["string ComputeGenesisBlockHash", "string ComputeFinalityProof"],
)
def test_dotnet_commitments_are_recomputable(dotnet_source: str, signature: str):
    body = csharp_method_body(dotnet_source, signature)
    found = NON_DETERMINISTIC.findall(body)
    assert not found, f"{signature} takes non-deterministic input: {found}"


def test_dotnet_read_path_refuses_rather_than_fabricating(dotnet_source: str):
    """It previously returned SHA256("genesis-" + epochId) — not the hash it produced."""
    body = csharp_method_body(dotnet_source, "GetGenesisStateAsync")
    assert "throw new InvalidOperationException" in body
    assert "ComputeHash" not in body, "the read path must not compute a hash of its own"
