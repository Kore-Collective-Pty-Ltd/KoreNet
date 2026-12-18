"""Compare the served catalogue with the MQSGA registry and retain each measured probe."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

REGISTRY = Path(__file__).resolve().parent / "mqsga" / "omega_catalogue_snapshot.json"


def fetch(base, path):
    with urlopen(base.rstrip("/") + path, timeout=12) as response:
        return json.load(response)


def verify(base, registry):
    expected = [row["id"] for row in registry]
    if (
        len(expected) != 94
        or len(set(expected)) != 94
        or not all(re.fullmatch(r"OMEGA[A-Z0-9-]+", key) for key in expected)
    ):
        raise ValueError("Expected 94 distinct Omega777 registry IDs")
    requirements = {
        row["id"]
        for row in registry
        if "registered_service" in row and row["registered_service"] is None
    }
    expected_by_id = {row["id"]: row for row in registry}
    catalogue = fetch(base, "/omega/catalogue")
    served = [row["catalogueId"] for row in catalogue]
    catalogue_matches = sorted(served) == sorted(expected) and all(
        row.get("name") == expected_by_id[row["catalogueId"]]["name"]
        and row.get("implementedBy")
        == (None if row["catalogueId"] in requirements else row["catalogueId"])
        for row in catalogue
    )
    probes = []
    for key in expected:
        if key in requirements:
            continue  # registered requirement, not an operational service
        try:
            probe = fetch(base, f"/omega/capabilities/{key}/probe")
            digest = probe.get("evidenceDigest")
            passed = (
                probe.get("capabilityId") == key
                and probe.get("operational") is True
                and isinstance(digest, str)
                and bool(re.fullmatch(r"[a-fA-F0-9]{64}", digest))
            )
            probes.append({"id": key, "passed": passed, "evidenceDigest": digest})
        except (URLError, TimeoutError, ValueError, AttributeError) as exc:
            probes.append({"id": key, "passed": False, "error": str(exc)})
    return {
        "catalogueMatches": catalogue_matches,
        "servedIds": served,
        "probes": probes,
        "unimplementedRequirements": sorted(requirements),
        "operationalCapabilityProbes": sum(p["passed"] for p in probes),
        "passed": catalogue_matches
        and not requirements
        and len(probes) == len(expected)
        and all(probe["passed"] for probe in probes),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = verify(args.base_url, json.loads(REGISTRY.read_text()))
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    sys.exit(0 if report["passed"] else 1)
