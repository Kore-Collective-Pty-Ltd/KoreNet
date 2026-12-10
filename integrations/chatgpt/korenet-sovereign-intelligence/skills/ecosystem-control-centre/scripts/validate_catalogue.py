#!/usr/bin/env python3
"""Validate packaged ecosystem coverage and routing; does not call any service."""
import argparse
import json
import re
from pathlib import Path


def validate(root):
    refs = root / "skills/ecosystem-control-centre/references"
    registry = json.loads((refs / "domain-catalogue.json").read_text())
    required = json.loads((refs / "requested-labels.json").read_text())
    domains = registry["domains"]
    ids = [area["id"] for area in domains]
    assert len(ids) == len(set(ids)), "Duplicate domain IDs"
    aliases = {label.casefold() for area in domains for label in area["labels"]}
    missing = [label for label in required if label.casefold() not in aliases]
    assert not missing, "Missing requested labels: " + repr(missing)
    expected = set(registry["expectedSkillNames"])
    for name in expected:
        path = root / "skills" / name / "SKILL.md"
        text = path.read_text()
        assert text.startswith("---\n"), str(path)
        assert re.search(r"^name:\s*" + re.escape(name) + r"\s*$", text, re.M), str(
            path
        )
        assert re.search(r"^description:\s*\S", text, re.M), str(path)
        assert len(text.encode()) <= 1048576, str(path)
    for area in domains:
        assert area["skill"] in expected, area["id"]
        assert area["runtimeState"] == "UNVERIFIED", "Packaging cannot verify runtime"
        assert area["discoveryQueries"], area["id"]
    for preset in json.loads((refs / "toolset-presets.json").read_text())["presets"]:
        assert set(preset["domains"]).issubset(ids), preset["id"]
    for name in ("mission-template.json", "campaign-template.json"):
        template = json.loads((refs / name).read_text())
        assert template["status"] == "PLANNED"
        assert (
            not template["executionReceipts"] and not template["verificationReceipts"]
        )
    for path in root.rglob("*.json"):
        json.loads(path.read_text())
    metadata = json.loads((root / "plugin.json").read_text())
    compatibility = json.loads((root / ".codex-plugin/plugin.json").read_text())
    assert metadata["version"] == compatibility["version"] == registry["pluginVersion"]
    assert (
        metadata["extensions"]["com.openai"]["interface"] == compatibility["interface"]
    )
    routing = json.loads(
        (
            root
            / "skills/master-sovereign-intelligence/references/operation-routing.json"
        ).read_text()
    )
    assert (root / routing["ecosystemCatalogue"]).is_file()
    intents = [rule["intent"] for rule in routing["rules"]]
    assert len(intents) == len(set(intents))
    return {
        "status": "VALIDATED",
        "expectedSkills": len(expected),
        "domains": len(domains),
        "requestedLabelsCovered": len(required),
        "runtimeVerification": "NOT_PERFORMED",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[3]
    )
    args = parser.parse_args()
    print(json.dumps(validate(args.root), indent=2))
