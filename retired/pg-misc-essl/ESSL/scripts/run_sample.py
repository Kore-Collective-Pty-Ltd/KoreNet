<<<<<<< origin/main
#!/usr/bin/env python3
"""Run a sample scenario and print results."""

from __future__ import annotations

import json
import os
import sys
import time

import httpx

API_URL = os.environ.get("API_GATEWAY_URL", "http://localhost:8000")
SIM_URL = os.environ.get("SIMULATION_SERVICE_URL", "http://localhost:8003")
SCORE_URL = os.environ.get("SCORING_SERVICE_URL", "http://localhost:8004")


def main() -> None:
    print("=== ESSL Sample Scenario Run ===\n")

    print("1. Authenticating...")
    r = httpx.post(
        f"{API_URL}/auth/login",
        json={
            "username": "admin",
            "password": "admin123",
        },
    )
    if r.status_code != 200:
        print("Login failed. Run 'make seed' first.")
        sys.exit(1)

    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    print("2. Fetching projects...")
    r = httpx.get(f"{API_URL}/projects/", headers=headers)
    projects = r.json()
    if not projects:
        print("No projects found. Run 'make seed' first.")
        sys.exit(1)

    project = projects[0]
    project_id = project["id"]
    print(f"   Project: {project['name']} ({project_id})")

    print("3. Fetching scenarios...")
    r = httpx.get(f"{API_URL}/projects/{project_id}/scenarios/", headers=headers)
    scenarios = r.json()
    if not scenarios:
        print("No scenarios found. Run 'make seed' first.")
        sys.exit(1)

    scenario = scenarios[0]
    scenario_id = scenario["id"]
    params = scenario["params"]
    print(f"   Scenario: {scenario['name']} ({scenario_id})")

    print("4. Running cascade simulation...")
    initial_shocks = params.get("initial_shocks", {})
    r = httpx.post(
        f"{SIM_URL}/simulation/cascade",
        json={
            "project_id": project_id,
            "scenario_id": scenario_id,
            "run_id": "sample-run-001",
            "initial_shocks": initial_shocks,
            "max_steps": params.get("max_steps", 30),
            "params": params,
        },
        headers=headers,
        timeout=60,
    )

    if r.status_code != 200:
        print(f"   Cascade simulation failed: {r.status_code}")
        print(f"   Response: {r.text}")
    else:
        cascade = r.json()
        print(f"\n   === Cascade Results ===")
        print(f"   Total entities: {cascade['total_entities']}")
        print(f"   Failed entities: {cascade['total_failures']}")
        print(f"   Failure rate: {cascade['failure_rate']*100:.1f}%")
        print(f"   Cascade speed: {cascade['cascade_speed']:.4f}")
        print(f"   Steps taken: {cascade['total_steps']}")
        print(f"\n   Failure Timeline:")
        for event in cascade.get("failure_timeline", []):
            print(
                f"     Step {event['step']}: {event['entity_name']} ({event['entity_type']}) - stress: {event['stress']:.3f}"
            )

    print("\n5. Running Monte Carlo simulation...")
    shock_ranges = params.get("shock_ranges", {})
    r = httpx.post(
        f"{SIM_URL}/simulation/monte-carlo",
        json={
            "project_id": project_id,
            "scenario_id": scenario_id,
            "run_id": "sample-mc-001",
            "initial_shocks": initial_shocks,
            "shock_ranges": shock_ranges,
            "iterations": min(params.get("monte_carlo_iterations", 200), 200),
            "max_steps": params.get("max_steps", 30),
            "params": params,
        },
        headers=headers,
        timeout=120,
    )

    if r.status_code != 200:
        print(f"   Monte Carlo failed: {r.status_code}")
        print(f"   Response: {r.text}")
    else:
        mc = r.json()
        print(f"\n   === Monte Carlo Results ({mc['iterations']} iterations) ===")
        print(f"   Mean failures: {mc['mean_failures']}")
        print(f"   P50 failures: {mc['p50_failures']}")
        print(f"   P95 failures: {mc['p95_failures']}")
        print(f"   P99 failures: {mc['p99_failures']}")
        print(f"   Std deviation: {mc['std_failures']}")
        print(
            f"   95% CI: [{mc['confidence_interval_95'][0]}, {mc['confidence_interval_95'][1]}]"
        )
        print(f"\n   Most Vulnerable Entities:")
        for v in mc.get("most_vulnerable", [])[:5]:
            print(
                f"     {v['entity_name']} ({v['entity_type']}): fails {v['failure_frequency']*100:.1f}% of runs"
            )

    print("\n6. Computing scorecard...")
    r = httpx.post(
        f"{SCORE_URL}/scoring/scorecard",
        json={"project_id": project_id},
        headers=headers,
        timeout=60,
    )

    if r.status_code != 200:
        print(f"   Scorecard failed: {r.status_code}")
        print(f"   Response: {r.text}")
    else:
        scorecard = r.json()
        print(f"\n   === Scorecard ===")
        print(f"   Overall Resilience: {scorecard['overall_resilience']:.4f}")
        print(f"   Overall Fragility: {scorecard['overall_fragility']:.4f}")
        print(f"   Total Entities: {scorecard['total_entities']}")
        print(f"   Critical Entities: {scorecard['critical_entities']}")
        print(f"   High Fragility: {scorecard['high_fragility_entities']}")
        print(f"\n   Top Critical Entities:")
        for c in scorecard.get("criticality_rankings", [])[:5]:
            print(f"     {c['entity_name']}: criticality={c['criticality_score']:.4f}")
        print(f"\n   Top Fragile Entities:")
        for f in scorecard.get("fragility_rankings", [])[:5]:
            print(f"     {f['entity_name']}: fragility={f['fragility_score']:.4f}")
        print(f"\n   Top Recommendations:")
        for rec in scorecard.get("recommendations", [])[:5]:
            print(
                f"     [{rec['priority']}] {rec['entity_name']}: {rec['recommendation_type']}"
            )
            print(f"       {rec['description']}")

    print("\n=== Sample Run Complete ===")


if __name__ == "__main__":
    main()
=======
#!/usr/bin/env python3
"""Run a sample scenario and print results."""

from __future__ import annotations

import json
import os
import sys
import time

import httpx

API_URL = os.environ.get("API_GATEWAY_URL", "http://localhost:8000")
SIM_URL = os.environ.get("SIMULATION_SERVICE_URL", "http://localhost:8003")
SCORE_URL = os.environ.get("SCORING_SERVICE_URL", "http://localhost:8004")


def main() -> None:
    print("=== ESSL Sample Scenario Run ===\n")

    print("1. Authenticating...")
    r = httpx.post(
        f"{API_URL}/auth/login",
        json={
            "username": "admin",
            "password": "REDACTED_ROTATE",
        },
    )
    if r.status_code != 200:
        print("Login failed. Run 'make seed' first.")
        sys.exit(1)

    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    print("2. Fetching projects...")
    r = httpx.get(f"{API_URL}/projects/", headers=headers)
    projects = r.json()
    if not projects:
        print("No projects found. Run 'make seed' first.")
        sys.exit(1)

    project = projects[0]
    project_id = project["id"]
    print(f"   Project: {project['name']} ({project_id})")

    print("3. Fetching scenarios...")
    r = httpx.get(f"{API_URL}/projects/{project_id}/scenarios/", headers=headers)
    scenarios = r.json()
    if not scenarios:
        print("No scenarios found. Run 'make seed' first.")
        sys.exit(1)

    scenario = scenarios[0]
    scenario_id = scenario["id"]
    params = scenario["params"]
    print(f"   Scenario: {scenario['name']} ({scenario_id})")

    print("4. Running cascade simulation...")
    initial_shocks = params.get("initial_shocks", {})
    r = httpx.post(
        f"{SIM_URL}/simulation/cascade",
        json={
            "project_id": project_id,
            "scenario_id": scenario_id,
            "run_id": "sample-run-001",
            "initial_shocks": initial_shocks,
            "max_steps": params.get("max_steps", 30),
            "params": params,
        },
        headers=headers,
        timeout=60,
    )

    if r.status_code != 200:
        print(f"   Cascade simulation failed: {r.status_code}")
        print(f"   Response: {r.text}")
    else:
        cascade = r.json()
        print(f"\n   === Cascade Results ===")
        print(f"   Total entities: {cascade['total_entities']}")
        print(f"   Failed entities: {cascade['total_failures']}")
        print(f"   Failure rate: {cascade['failure_rate']*100:.1f}%")
        print(f"   Cascade speed: {cascade['cascade_speed']:.4f}")
        print(f"   Steps taken: {cascade['total_steps']}")
        print(f"\n   Failure Timeline:")
        for event in cascade.get("failure_timeline", []):
            print(
                f"     Step {event['step']}: {event['entity_name']} ({event['entity_type']}) - stress: {event['stress']:.3f}"
            )

    print("\n5. Running Monte Carlo simulation...")
    shock_ranges = params.get("shock_ranges", {})
    r = httpx.post(
        f"{SIM_URL}/simulation/monte-carlo",
        json={
            "project_id": project_id,
            "scenario_id": scenario_id,
            "run_id": "sample-mc-001",
            "initial_shocks": initial_shocks,
            "shock_ranges": shock_ranges,
            "iterations": min(params.get("monte_carlo_iterations", 200), 200),
            "max_steps": params.get("max_steps", 30),
            "params": params,
        },
        headers=headers,
        timeout=120,
    )

    if r.status_code != 200:
        print(f"   Monte Carlo failed: {r.status_code}")
        print(f"   Response: {r.text}")
    else:
        mc = r.json()
        print(f"\n   === Monte Carlo Results ({mc['iterations']} iterations) ===")
        print(f"   Mean failures: {mc['mean_failures']}")
        print(f"   P50 failures: {mc['p50_failures']}")
        print(f"   P95 failures: {mc['p95_failures']}")
        print(f"   P99 failures: {mc['p99_failures']}")
        print(f"   Std deviation: {mc['std_failures']}")
        print(
            f"   95% CI: [{mc['confidence_interval_95'][0]}, {mc['confidence_interval_95'][1]}]"
        )
        print(f"\n   Most Vulnerable Entities:")
        for v in mc.get("most_vulnerable", [])[:5]:
            print(
                f"     {v['entity_name']} ({v['entity_type']}): fails {v['failure_frequency']*100:.1f}% of runs"
            )

    print("\n6. Computing scorecard...")
    r = httpx.post(
        f"{SCORE_URL}/scoring/scorecard",
        json={"project_id": project_id},
        headers=headers,
        timeout=60,
    )

    if r.status_code != 200:
        print(f"   Scorecard failed: {r.status_code}")
        print(f"   Response: {r.text}")
    else:
        scorecard = r.json()
        print(f"\n   === Scorecard ===")
        print(f"   Overall Resilience: {scorecard['overall_resilience']:.4f}")
        print(f"   Overall Fragility: {scorecard['overall_fragility']:.4f}")
        print(f"   Total Entities: {scorecard['total_entities']}")
        print(f"   Critical Entities: {scorecard['critical_entities']}")
        print(f"   High Fragility: {scorecard['high_fragility_entities']}")
        print(f"\n   Top Critical Entities:")
        for c in scorecard.get("criticality_rankings", [])[:5]:
            print(f"     {c['entity_name']}: criticality={c['criticality_score']:.4f}")
        print(f"\n   Top Fragile Entities:")
        for f in scorecard.get("fragility_rankings", [])[:5]:
            print(f"     {f['entity_name']}: fragility={f['fragility_score']:.4f}")
        print(f"\n   Top Recommendations:")
        for rec in scorecard.get("recommendations", [])[:5]:
            print(
                f"     [{rec['priority']}] {rec['entity_name']}: {rec['recommendation_type']}"
            )
            print(f"       {rec['description']}")

    print("\n=== Sample Run Complete ===")


if __name__ == "__main__":
    main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
