from __future__ import annotations

import importlib.util
import json
import posixpath
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("omega_certification", ROOT / "Scripts/generate_omega_certification.py")
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def _manifest(status: str, evidence: list[str]) -> dict:
    return {
        "schema": "korenet.omega-certification-evidence/v1",
        "releaseId": "test-release",
        "checks": {
            name: {"status": status, "evidence": evidence, "detail": "test"}
            for name in module.REQUIRED_CHECKS
        },
    }


def test_pass_without_evidence_fails_closed(tmp_path: Path) -> None:
    report = module.build_certification(tmp_path, _manifest("PASS", []))
    assert report["productionReady"] is False
    assert report["verdict"] == "NOT_CERTIFIED"
    assert all(check["status"] == "FAIL" for check in report["checks"])


def test_release_evidence_without_images_cannot_certify(tmp_path: Path) -> None:
    evidence = tmp_path / "evidence.json"
    evidence.write_text(json.dumps({"passed": True}), encoding="utf-8")
    report = module.build_certification(tmp_path, _manifest("PASS", ["evidence.json"]))
    module.validate_certification(tmp_path, report)
    assert report["productionReady"] is False
    assert report["imageAssurance"]["verified"] is False
    assert all(check["evidence"][0]["sha256"] for check in report["checks"])


def test_tampered_evidence_fails_independent_validation(tmp_path: Path) -> None:
    evidence = tmp_path / "evidence.json"
    evidence.write_text(json.dumps({"passed": True}), encoding="utf-8")
    report = module.build_certification(tmp_path, _manifest("PASS", ["evidence.json"]))
    evidence.write_text(json.dumps({"passed": False}), encoding="utf-8")
    with pytest.raises(ValueError, match="evidence changed"):
        module.validate_certification(tmp_path, report)


def test_forged_pass_without_evidence_is_rejected(tmp_path: Path) -> None:
    report = module.build_certification(tmp_path, _manifest("NOT_RUN", []))
    for check in report["checks"]:
        check.update(status="PASS", declaredStatus="PASS")
    report.update(productionReady=True, verdict="CERTIFIED")
    with pytest.raises(ValueError, match="PASS requires"):
        module.validate_certification(tmp_path, report)


@pytest.mark.parametrize("release", [None, "", "  ", "UNASSIGNED", " UNASSIGNED "])
def test_unassigned_release_cannot_certify(tmp_path: Path, release) -> None:
    (tmp_path / "evidence.json").write_text('{"passed":true}', encoding="utf-8")
    manifest = _manifest("PASS", ["evidence.json"])
    manifest["releaseId"] = release
    report = module.build_certification(tmp_path, manifest)
    assert report["productionReady"] is False
    module.validate_certification(tmp_path, report)


def test_external_certification_claim_is_rejected(tmp_path: Path) -> None:
    report = module.build_certification(tmp_path, _manifest("NOT_RUN", []))
    report["externalAccreditationEstablished"] = True
    with pytest.raises(ValueError, match="external accreditation"):
        module.validate_certification(tmp_path, report)


def test_independent_validation_rejects_evidence_outside_root(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text('{"passed":true}', encoding="utf-8")
    report = module.build_certification(root, _manifest("NOT_RUN", []))
    report["checks"][0]["evidence"] = [{"path": "../outside.json", "sha256": module._sha256(outside)}]
    with pytest.raises(ValueError, match="evidence changed"):
        module.validate_certification(root, report)


@pytest.mark.parametrize("field,value", [("status", "UNKNOWN"), ("declaredStatus", "FAIL"), ("validationErrors", ["invalid proof"])])
def test_inconsistent_pass_is_rejected(tmp_path: Path, field: str, value) -> None:
    (tmp_path / "evidence.json").write_text('{"passed":true}', encoding="utf-8")
    report = module.build_certification(tmp_path, _manifest("PASS", ["evidence.json"]))
    report["checks"][0][field] = value
    with pytest.raises(ValueError):
        module.validate_certification(tmp_path, report)


def test_outputs_do_not_claim_accreditation_or_fabricate_sbom(tmp_path: Path) -> None:
    (tmp_path / "evidence.json").write_text('{"passed":true}', encoding="utf-8")
    report = module.build_certification(tmp_path, _manifest("PASS", ["evidence.json"]))
    output = tmp_path / "certification"
    module.write_outputs(tmp_path, output, report)
    sbom = json.loads((output / "SBOM.json").read_text(encoding="utf-8"))
    assert sbom["isReleaseSbom"] is False
    assert "spdxVersion" not in sbom
    assert "packages" not in sbom
    assert "external accreditation not established" in (output / "OMEGA_CERTIFICATION.md").read_text(encoding="utf-8")
    assert "NOT_RUN until receipts exist" in (output / "DEPLOYMENT_GUIDE.md").read_text(encoding="utf-8")
    assert "hashes establish local integrity only" in (output / "ASSESSMENT_LIMITATIONS.md").read_text(encoding="utf-8")


def _image_manifest(tmp_path):
    image = "registry.example/service@sha256:" + "a" * 64
    (tmp_path / "proof.json").write_text('{"testFixture":true}')
    manifest = _manifest("PASS", ["proof.json"])
    manifest["expectedImages"] = [image]
    manifest["images"] = [{"image": image, "evidence": "image.json"}]
    document = {"schema": "korenet.image-assurance-evidence/v1", "releaseId": manifest["releaseId"],
                "image": image, "labels": module.IMAGE_LABELS.copy()}
    for group, names in (("build", ("BUILD", "SBOM", "CONTAINER_SCAN", "BRANDING")),
                         ("ingress", module.BOUNDARY_CHECKS), ("egress", module.BOUNDARY_CHECKS)):
        document[group] = {name: {"status": "PASS", "image": image, "releaseId": manifest["releaseId"], "evidence": ["proof.json"]} for name in names}
    (tmp_path / "image.json").write_text(json.dumps(document))
    return manifest, document


def test_digest_bound_images_and_symmetric_checks(tmp_path):
    manifest, _ = _image_manifest(tmp_path)
    report = module.build_certification(tmp_path, manifest)
    assert report["productionReady"] is True
    assert report["externalAccreditationEstablished"] is False
    module.validate_certification(tmp_path, report)
    (tmp_path / "proof.json").write_text('{"tampered":true}')
    with pytest.raises(ValueError):
        module.validate_certification(tmp_path, report)


@pytest.mark.parametrize("group", ["ingress", "egress"])
@pytest.mark.parametrize("check", module.BOUNDARY_CHECKS)
def test_each_boundary_check_is_required(tmp_path, group, check):
    manifest, document = _image_manifest(tmp_path)
    document[group][check]["status"] = "NOT_RUN"
    (tmp_path / "image.json").write_text(json.dumps(document))
    assert module.build_certification(tmp_path, manifest)["productionReady"] is False


@pytest.mark.parametrize("defect", ["labels", "digest", "scope", "proof"])
def test_image_branding_digest_scope_and_proof_fail_closed(tmp_path, defect):
    manifest, document = _image_manifest(tmp_path)
    if defect == "labels":
        document["labels"]["org.korenet.branding.profile"] = "other"
    elif defect == "digest":
        document["image"] = "registry.example/service:latest"
    elif defect == "scope":
        manifest["expectedImages"].append("registry.example/missing@sha256:" + "b" * 64)
    else:
        document["build"]["BRANDING"]["evidence"] = []
    (tmp_path / "image.json").write_text(json.dumps(document))
    assert module.build_certification(tmp_path, manifest)["productionReady"] is False


def test_api_dependency_explicit_compile_inputs_are_tracked():
    tracked = set(subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=ROOT,
    ).decode("utf-8").split("\0"))
    project = "Fabric.Data/Fabric.Data.csproj"
    missing = []
    for element in ET.parse(ROOT / project).iter("Compile"):
        source = element.get("Include", "").replace("\\", "/")
        if not source or any(marker in source for marker in ("*", "?", "$")):
            continue
        path = posixpath.normpath(posixpath.join(posixpath.dirname(project), source))
        if path not in tracked:
            missing.append(path)
    assert not missing, f"Explicit compile inputs missing from Git: {missing}"


def test_openapi_middleware_is_registered_before_other_request_handlers():
    program = (ROOT / "KoreNet.API/Program.cs").read_text(encoding="utf-8-sig")
    registration = "app.UseMiddleware<KoreNet.API.Middleware.OpenApiDocumentMiddleware>(fastApiUpstream);"
    assert program.count(registration) == 1
    startup = program.split("var app = builder.Build();", 1)[1].lstrip()
    assert startup.startswith(registration)


def test_api_recipe_declares_branding_without_certification_claim():
    recipe = (ROOT / "KoreNet.API/Dockerfile").read_text(encoding="utf-8")
    for key, value in module.IMAGE_LABELS.items():
        assert f'{key}="{value}"' in recipe
    assert 'certified="true"' not in recipe.lower()
    assert "COPY --from=build /src/assets/branding/korenation_branding_full_transparent.png /app/wwwroot/branding/omega_full.png" in recipe
    asset = ROOT / "assets/branding/korenation_branding_full_transparent.png"
    assert asset.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_security_dependency_overrides_are_applied_after_project_declarations():
    document = ET.parse(ROOT / "Directory.Build.targets")
    versions = {item.get("Update"): item.get("Version") for item in document.iter("PackageReference")}
    assert versions["Microsoft.AspNetCore.SignalR.Protocols.MessagePack"] == "10.0.11"
    assert versions["Microsoft.AspNetCore.OpenApi"] == "10.0.11"
    assert versions["Microsoft.OpenApi"] == "2.7.5"
    assert versions["Swashbuckle.AspNetCore"] == "10.2.3"
    assert versions["SSH.NET"] == "2026.0.0"


def test_runtime_hardening_preserves_application_and_scanner_inventory():
    recipe = (ROOT / "KoreNet.API/Dockerfile.runtime-hardening").read_text()
    final = recipe.split("FROM runtime AS final", 1)[1]
    assert "COPY --from=application /app/ /app/" in final
    assert "COPY --from=probe-build /merged-status /var/lib/dpkg/status" in final
    assert 'CMD ["dotnet", "/opt/korenet-health/KoreNet.API.HealthProbe.dll"]' in final
    assert 'ENTRYPOINT ["dotnet", "KoreNet.API.dll"]' in final
    assert "USER 10001" in final
    assert "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false" in final
    assert "RUN " not in final
    assert "dpkg-query -s" in recipe
    assert "libc6 zlib1g libjpeg-turbo8" in recipe
    assert "--ignore-unfixed" not in recipe
    for key, value in module.IMAGE_LABELS.items():
        assert f'{key}="{value}"' in final