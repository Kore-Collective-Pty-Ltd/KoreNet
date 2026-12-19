<<<<<<< origin/main
#!/usr/bin/env python3
"""Seed demo data for ESSL - creates a cross-domain cascade example.

Scenario: Drought -> crop failure -> food inflation -> FX stress ->
          bank liquidity -> corporate defaults
"""

from __future__ import annotations

import os
import sys
import time

import httpx

API_URL = os.environ.get("API_GATEWAY_URL", "http://localhost:8000")


def wait_for_api(max_retries: int = 30) -> None:
    for i in range(max_retries):
        try:
            r = httpx.get(f"{API_URL}/health", timeout=5)
            if r.status_code == 200:
                print(f"API Gateway is ready")
                return
        except Exception:
            pass
        print(f"Waiting for API Gateway... ({i+1}/{max_retries})")
        time.sleep(2)
    print("ERROR: API Gateway not ready")
    sys.exit(1)


def main() -> None:
    wait_for_api()

    print("Registering admin user...")
    r = httpx.post(
        f"{API_URL}/auth/register",
        json={
            "username": "admin",
            "email": "admin@essl.dev",
            "password": "admin123",
            "tenant_name": "essl-demo",
        },
    )
    if r.status_code in (201, 409):
        if r.status_code == 409:
            r = httpx.post(
                f"{API_URL}/auth/login",
                json={
                    "username": "admin",
                    "password": "admin123",
                },
            )
        auth = r.json()
        token = auth["access_token"]
    else:
        print(f"Auth failed: {r.status_code} {r.text}")
        sys.exit(1)

    headers = {"Authorization": f"Bearer {token}"}

    print("Creating demo project...")
    r = httpx.post(
        f"{API_URL}/projects/",
        json={
            "name": "Cross-Domain Cascade Demo",
            "description": "Drought -> crop failure -> food inflation -> FX stress -> bank liquidity -> corporate defaults",
        },
        headers=headers,
    )
    project = r.json()
    project_id = project["id"]
    print(f"  Project: {project_id}")

    print("Creating entities...")
    entities_data = [
        {
            "type": "reservoir",
            "name": "Central Reservoir",
            "region": "Southern Africa",
            "buffer_capacity": 0.6,
            "failure_threshold": 0.8,
        },
        {
            "type": "farm",
            "name": "AgriCorp Farms",
            "region": "Southern Africa",
            "buffer_capacity": 0.3,
            "failure_threshold": 0.7,
        },
        {
            "type": "supplier",
            "name": "FoodCo Supply Chain",
            "region": "Southern Africa",
            "buffer_capacity": 0.4,
            "failure_threshold": 0.8,
        },
        {
            "type": "exchange",
            "name": "JSE Exchange",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.9,
        },
        {
            "type": "bank",
            "name": "First National Bank",
            "region": "Southern Africa",
            "buffer_capacity": 0.6,
            "failure_threshold": 0.85,
        },
        {
            "type": "bank",
            "name": "Standard Bank",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.8,
        },
        {
            "type": "corporation",
            "name": "MiningCorp Ltd",
            "region": "Southern Africa",
            "buffer_capacity": 0.4,
            "failure_threshold": 0.75,
        },
        {
            "type": "corporation",
            "name": "TechVentures Inc",
            "region": "Southern Africa",
            "buffer_capacity": 0.3,
            "failure_threshold": 0.7,
        },
        {
            "type": "grid",
            "name": "Eskom Power Grid",
            "region": "Southern Africa",
            "buffer_capacity": 0.4,
            "failure_threshold": 0.85,
        },
        {
            "type": "utility",
            "name": "WaterWorks Utility",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.8,
        },
        {
            "type": "insurer",
            "name": "SafeGuard Insurance",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.9,
        },
        {
            "type": "government",
            "name": "Reserve Bank",
            "region": "Southern Africa",
            "buffer_capacity": 0.7,
            "failure_threshold": 0.95,
        },
        {
            "type": "port",
            "name": "Durban Port Authority",
            "region": "Southern Africa",
            "buffer_capacity": 0.4,
            "failure_threshold": 0.8,
        },
        {
            "type": "datacenter",
            "name": "CloudAfrica DC",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.85,
        },
        {
            "type": "hospital",
            "name": "Central Hospital",
            "region": "Southern Africa",
            "buffer_capacity": 0.6,
            "failure_threshold": 0.9,
        },
    ]

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/entities/bulk",
        json=entities_data,
        headers=headers,
        timeout=30,
    )
    entities = r.json()
    entity_map = {e["name"]: e["id"] for e in entities}
    print(f"  Created {len(entities)} entities")

    print("Creating dependencies...")
    dependencies_data = [
        {
            "source_entity_id": entity_map["Central Reservoir"],
            "target_entity_id": entity_map["AgriCorp Farms"],
            "dependency_type": "water_dependency",
            "strength": 0.9,
            "lag_time": 1,
            "substitutability": 0.2,
        },
        {
            "source_entity_id": entity_map["Central Reservoir"],
            "target_entity_id": entity_map["WaterWorks Utility"],
            "dependency_type": "water_dependency",
            "strength": 0.8,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["AgriCorp Farms"],
            "target_entity_id": entity_map["FoodCo Supply Chain"],
            "dependency_type": "supply_reliance",
            "strength": 0.85,
            "lag_time": 2,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["FoodCo Supply Chain"],
            "target_entity_id": entity_map["JSE Exchange"],
            "dependency_type": "financial_flow",
            "strength": 0.6,
            "lag_time": 1,
            "substitutability": 0.4,
        },
        {
            "source_entity_id": entity_map["JSE Exchange"],
            "target_entity_id": entity_map["First National Bank"],
            "dependency_type": "credit_exposure",
            "strength": 0.7,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["JSE Exchange"],
            "target_entity_id": entity_map["Standard Bank"],
            "dependency_type": "credit_exposure",
            "strength": 0.65,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["First National Bank"],
            "target_entity_id": entity_map["MiningCorp Ltd"],
            "dependency_type": "credit_exposure",
            "strength": 0.7,
            "lag_time": 2,
            "substitutability": 0.4,
        },
        {
            "source_entity_id": entity_map["Standard Bank"],
            "target_entity_id": entity_map["TechVentures Inc"],
            "dependency_type": "credit_exposure",
            "strength": 0.6,
            "lag_time": 2,
            "substitutability": 0.4,
        },
        {
            "source_entity_id": entity_map["Eskom Power Grid"],
            "target_entity_id": entity_map["MiningCorp Ltd"],
            "dependency_type": "energy_dependency",
            "strength": 0.8,
            "lag_time": 1,
            "substitutability": 0.2,
        },
        {
            "source_entity_id": entity_map["Eskom Power Grid"],
            "target_entity_id": entity_map["CloudAfrica DC"],
            "dependency_type": "energy_dependency",
            "strength": 0.9,
            "lag_time": 1,
            "substitutability": 0.1,
        },
        {
            "source_entity_id": entity_map["Eskom Power Grid"],
            "target_entity_id": entity_map["Central Hospital"],
            "dependency_type": "energy_dependency",
            "strength": 0.7,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["WaterWorks Utility"],
            "target_entity_id": entity_map["Central Hospital"],
            "dependency_type": "water_dependency",
            "strength": 0.6,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["MiningCorp Ltd"],
            "target_entity_id": entity_map["Durban Port Authority"],
            "dependency_type": "logistics",
            "strength": 0.5,
            "lag_time": 3,
            "substitutability": 0.5,
        },
        {
            "source_entity_id": entity_map["SafeGuard Insurance"],
            "target_entity_id": entity_map["First National Bank"],
            "dependency_type": "financial_flow",
            "strength": 0.5,
            "lag_time": 2,
            "substitutability": 0.5,
        },
        {
            "source_entity_id": entity_map["Reserve Bank"],
            "target_entity_id": entity_map["First National Bank"],
            "dependency_type": "regulatory",
            "strength": 0.4,
            "lag_time": 1,
            "substitutability": 0.1,
        },
        {
            "source_entity_id": entity_map["Reserve Bank"],
            "target_entity_id": entity_map["Standard Bank"],
            "dependency_type": "regulatory",
            "strength": 0.4,
            "lag_time": 1,
            "substitutability": 0.1,
        },
        {
            "source_entity_id": entity_map["CloudAfrica DC"],
            "target_entity_id": entity_map["TechVentures Inc"],
            "dependency_type": "data_dependency",
            "strength": 0.75,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["FoodCo Supply Chain"],
            "target_entity_id": entity_map["Durban Port Authority"],
            "dependency_type": "logistics",
            "strength": 0.6,
            "lag_time": 2,
            "substitutability": 0.4,
        },
    ]

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/dependencies/bulk",
        json=dependencies_data,
        headers=headers,
        timeout=30,
    )
    deps = r.json()
    print(f"  Created {len(deps)} dependencies")

    print("Creating signals...")
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    signals_data = [
        {
            "entity_id": entity_map["Central Reservoir"],
            "signal_type": "climate",
            "timestamp": (now - timedelta(days=30)).isoformat(),
            "value": -0.4,
            "unit": "z-score",
            "source": "weather-api",
            "confidence": 0.9,
        },
        {
            "entity_id": entity_map["Central Reservoir"],
            "signal_type": "climate",
            "timestamp": (now - timedelta(days=15)).isoformat(),
            "value": -0.7,
            "unit": "z-score",
            "source": "weather-api",
            "confidence": 0.95,
        },
        {
            "entity_id": entity_map["Central Reservoir"],
            "signal_type": "climate",
            "timestamp": now.isoformat(),
            "value": -0.9,
            "unit": "z-score",
            "source": "weather-api",
            "confidence": 0.98,
        },
        {
            "entity_id": entity_map["JSE Exchange"],
            "signal_type": "market",
            "timestamp": (now - timedelta(days=7)).isoformat(),
            "value": -0.3,
            "unit": "z-score",
            "source": "market-feed",
            "confidence": 0.9,
        },
        {
            "entity_id": entity_map["First National Bank"],
            "signal_type": "market",
            "timestamp": now.isoformat(),
            "value": -0.2,
            "unit": "z-score",
            "source": "market-feed",
            "confidence": 0.85,
        },
        {
            "entity_id": entity_map["Eskom Power Grid"],
            "signal_type": "operational",
            "timestamp": (now - timedelta(days=5)).isoformat(),
            "value": -0.5,
            "unit": "capacity-factor",
            "source": "scada",
            "confidence": 0.92,
        },
    ]

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/signals/bulk",
        json=signals_data,
        headers=headers,
        timeout=30,
    )
    signals = r.json()
    print(f"  Created {len(signals)} signals")

    print("Creating scenarios...")
    scenario_data = {
        "name": "Severe Drought Cascade",
        "description": "Severe drought triggers cross-domain cascade: water shortage -> crop failure -> food price spike -> FX stress -> bank liquidity crisis -> corporate defaults",
        "params": {
            "initial_shocks": {
                entity_map["Central Reservoir"]: 0.95,
                entity_map["Eskom Power Grid"]: 0.6,
            },
            "shock_ranges": {
                entity_map["Central Reservoir"]: [0.7, 1.0],
                entity_map["Eskom Power Grid"]: [0.3, 0.8],
            },
            "max_steps": 30,
            "monte_carlo_iterations": 200,
        },
    }

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/scenarios/",
        json=scenario_data,
        headers=headers,
    )
    scenario = r.json()
    print(f"  Created scenario: {scenario['id']}")

    mild_scenario = {
        "name": "Mild Market Stress",
        "description": "Moderate market downturn affecting financial entities",
        "params": {
            "initial_shocks": {
                entity_map["JSE Exchange"]: 0.6,
            },
            "shock_ranges": {
                entity_map["JSE Exchange"]: [0.3, 0.7],
            },
            "max_steps": 20,
            "monte_carlo_iterations": 100,
        },
    }

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/scenarios/",
        json=mild_scenario,
        headers=headers,
    )
    print(f"  Created scenario: {r.json()['id']}")

    print("\n=== Seed Complete ===")
    print(f"Project ID: {project_id}")
    print(f"Entities: {len(entities)}")
    print(f"Dependencies: {len(deps)}")
    print(f"Signals: {len(signals)}")
    print(f"Scenarios: 2")
    print(f"\nLogin: admin / admin123")
    print(f"API: {API_URL}/docs")


if __name__ == "__main__":
    main()
=======
#!/usr/bin/env python3
"""Seed demo data for ESSL - creates a cross-domain cascade example.

Scenario: Drought -> crop failure -> food inflation -> FX stress ->
          bank liquidity -> corporate defaults
"""

from __future__ import annotations

import os
import sys
import time

import httpx

API_URL = os.environ.get("API_GATEWAY_URL", "http://localhost:8000")


def wait_for_api(max_retries: int = 30) -> None:
    for i in range(max_retries):
        try:
            r = httpx.get(f"{API_URL}/health", timeout=5)
            if r.status_code == 200:
                print(f"API Gateway is ready")
                return
        except Exception:
            pass
        print(f"Waiting for API Gateway... ({i+1}/{max_retries})")
        time.sleep(2)
    print("ERROR: API Gateway not ready")
    sys.exit(1)


def main() -> None:
    wait_for_api()

    print("Registering admin user...")
    r = httpx.post(
        f"{API_URL}/auth/register",
        json={
            "username": "admin",
            "email": "admin@essl.dev",
            "password": "REDACTED_ROTATE",
            "tenant_name": "essl-demo",
        },
    )
    if r.status_code in (201, 409):
        if r.status_code == 409:
            r = httpx.post(
                f"{API_URL}/auth/login",
                json={
                    "username": "admin",
                    "password": "REDACTED_ROTATE",
                },
            )
        auth = r.json()
        token = auth["access_token"]
    else:
        print(f"Auth failed: {r.status_code} {r.text}")
        sys.exit(1)

    headers = {"Authorization": f"Bearer {token}"}

    print("Creating demo project...")
    r = httpx.post(
        f"{API_URL}/projects/",
        json={
            "name": "Cross-Domain Cascade Demo",
            "description": "Drought -> crop failure -> food inflation -> FX stress -> bank liquidity -> corporate defaults",
        },
        headers=headers,
    )
    project = r.json()
    project_id = project["id"]
    print(f"  Project: {project_id}")

    print("Creating entities...")
    entities_data = [
        {
            "type": "reservoir",
            "name": "Central Reservoir",
            "region": "Southern Africa",
            "buffer_capacity": 0.6,
            "failure_threshold": 0.8,
        },
        {
            "type": "farm",
            "name": "AgriCorp Farms",
            "region": "Southern Africa",
            "buffer_capacity": 0.3,
            "failure_threshold": 0.7,
        },
        {
            "type": "supplier",
            "name": "FoodCo Supply Chain",
            "region": "Southern Africa",
            "buffer_capacity": 0.4,
            "failure_threshold": 0.8,
        },
        {
            "type": "exchange",
            "name": "JSE Exchange",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.9,
        },
        {
            "type": "bank",
            "name": "First National Bank",
            "region": "Southern Africa",
            "buffer_capacity": 0.6,
            "failure_threshold": 0.85,
        },
        {
            "type": "bank",
            "name": "Standard Bank",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.8,
        },
        {
            "type": "corporation",
            "name": "MiningCorp Ltd",
            "region": "Southern Africa",
            "buffer_capacity": 0.4,
            "failure_threshold": 0.75,
        },
        {
            "type": "corporation",
            "name": "TechVentures Inc",
            "region": "Southern Africa",
            "buffer_capacity": 0.3,
            "failure_threshold": 0.7,
        },
        {
            "type": "grid",
            "name": "Eskom Power Grid",
            "region": "Southern Africa",
            "buffer_capacity": 0.4,
            "failure_threshold": 0.85,
        },
        {
            "type": "utility",
            "name": "WaterWorks Utility",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.8,
        },
        {
            "type": "insurer",
            "name": "SafeGuard Insurance",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.9,
        },
        {
            "type": "government",
            "name": "Reserve Bank",
            "region": "Southern Africa",
            "buffer_capacity": 0.7,
            "failure_threshold": 0.95,
        },
        {
            "type": "port",
            "name": "Durban Port Authority",
            "region": "Southern Africa",
            "buffer_capacity": 0.4,
            "failure_threshold": 0.8,
        },
        {
            "type": "datacenter",
            "name": "CloudAfrica DC",
            "region": "Southern Africa",
            "buffer_capacity": 0.5,
            "failure_threshold": 0.85,
        },
        {
            "type": "hospital",
            "name": "Central Hospital",
            "region": "Southern Africa",
            "buffer_capacity": 0.6,
            "failure_threshold": 0.9,
        },
    ]

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/entities/bulk",
        json=entities_data,
        headers=headers,
        timeout=30,
    )
    entities = r.json()
    entity_map = {e["name"]: e["id"] for e in entities}
    print(f"  Created {len(entities)} entities")

    print("Creating dependencies...")
    dependencies_data = [
        {
            "source_entity_id": entity_map["Central Reservoir"],
            "target_entity_id": entity_map["AgriCorp Farms"],
            "dependency_type": "water_dependency",
            "strength": 0.9,
            "lag_time": 1,
            "substitutability": 0.2,
        },
        {
            "source_entity_id": entity_map["Central Reservoir"],
            "target_entity_id": entity_map["WaterWorks Utility"],
            "dependency_type": "water_dependency",
            "strength": 0.8,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["AgriCorp Farms"],
            "target_entity_id": entity_map["FoodCo Supply Chain"],
            "dependency_type": "supply_reliance",
            "strength": 0.85,
            "lag_time": 2,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["FoodCo Supply Chain"],
            "target_entity_id": entity_map["JSE Exchange"],
            "dependency_type": "financial_flow",
            "strength": 0.6,
            "lag_time": 1,
            "substitutability": 0.4,
        },
        {
            "source_entity_id": entity_map["JSE Exchange"],
            "target_entity_id": entity_map["First National Bank"],
            "dependency_type": "credit_exposure",
            "strength": 0.7,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["JSE Exchange"],
            "target_entity_id": entity_map["Standard Bank"],
            "dependency_type": "credit_exposure",
            "strength": 0.65,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["First National Bank"],
            "target_entity_id": entity_map["MiningCorp Ltd"],
            "dependency_type": "credit_exposure",
            "strength": 0.7,
            "lag_time": 2,
            "substitutability": 0.4,
        },
        {
            "source_entity_id": entity_map["Standard Bank"],
            "target_entity_id": entity_map["TechVentures Inc"],
            "dependency_type": "credit_exposure",
            "strength": 0.6,
            "lag_time": 2,
            "substitutability": 0.4,
        },
        {
            "source_entity_id": entity_map["Eskom Power Grid"],
            "target_entity_id": entity_map["MiningCorp Ltd"],
            "dependency_type": "energy_dependency",
            "strength": 0.8,
            "lag_time": 1,
            "substitutability": 0.2,
        },
        {
            "source_entity_id": entity_map["Eskom Power Grid"],
            "target_entity_id": entity_map["CloudAfrica DC"],
            "dependency_type": "energy_dependency",
            "strength": 0.9,
            "lag_time": 1,
            "substitutability": 0.1,
        },
        {
            "source_entity_id": entity_map["Eskom Power Grid"],
            "target_entity_id": entity_map["Central Hospital"],
            "dependency_type": "energy_dependency",
            "strength": 0.7,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["WaterWorks Utility"],
            "target_entity_id": entity_map["Central Hospital"],
            "dependency_type": "water_dependency",
            "strength": 0.6,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["MiningCorp Ltd"],
            "target_entity_id": entity_map["Durban Port Authority"],
            "dependency_type": "logistics",
            "strength": 0.5,
            "lag_time": 3,
            "substitutability": 0.5,
        },
        {
            "source_entity_id": entity_map["SafeGuard Insurance"],
            "target_entity_id": entity_map["First National Bank"],
            "dependency_type": "financial_flow",
            "strength": 0.5,
            "lag_time": 2,
            "substitutability": 0.5,
        },
        {
            "source_entity_id": entity_map["Reserve Bank"],
            "target_entity_id": entity_map["First National Bank"],
            "dependency_type": "regulatory",
            "strength": 0.4,
            "lag_time": 1,
            "substitutability": 0.1,
        },
        {
            "source_entity_id": entity_map["Reserve Bank"],
            "target_entity_id": entity_map["Standard Bank"],
            "dependency_type": "regulatory",
            "strength": 0.4,
            "lag_time": 1,
            "substitutability": 0.1,
        },
        {
            "source_entity_id": entity_map["CloudAfrica DC"],
            "target_entity_id": entity_map["TechVentures Inc"],
            "dependency_type": "data_dependency",
            "strength": 0.75,
            "lag_time": 1,
            "substitutability": 0.3,
        },
        {
            "source_entity_id": entity_map["FoodCo Supply Chain"],
            "target_entity_id": entity_map["Durban Port Authority"],
            "dependency_type": "logistics",
            "strength": 0.6,
            "lag_time": 2,
            "substitutability": 0.4,
        },
    ]

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/dependencies/bulk",
        json=dependencies_data,
        headers=headers,
        timeout=30,
    )
    deps = r.json()
    print(f"  Created {len(deps)} dependencies")

    print("Creating signals...")
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    signals_data = [
        {
            "entity_id": entity_map["Central Reservoir"],
            "signal_type": "climate",
            "timestamp": (now - timedelta(days=30)).isoformat(),
            "value": -0.4,
            "unit": "z-score",
            "source": "weather-api",
            "confidence": 0.9,
        },
        {
            "entity_id": entity_map["Central Reservoir"],
            "signal_type": "climate",
            "timestamp": (now - timedelta(days=15)).isoformat(),
            "value": -0.7,
            "unit": "z-score",
            "source": "weather-api",
            "confidence": 0.95,
        },
        {
            "entity_id": entity_map["Central Reservoir"],
            "signal_type": "climate",
            "timestamp": now.isoformat(),
            "value": -0.9,
            "unit": "z-score",
            "source": "weather-api",
            "confidence": 0.98,
        },
        {
            "entity_id": entity_map["JSE Exchange"],
            "signal_type": "market",
            "timestamp": (now - timedelta(days=7)).isoformat(),
            "value": -0.3,
            "unit": "z-score",
            "source": "market-feed",
            "confidence": 0.9,
        },
        {
            "entity_id": entity_map["First National Bank"],
            "signal_type": "market",
            "timestamp": now.isoformat(),
            "value": -0.2,
            "unit": "z-score",
            "source": "market-feed",
            "confidence": 0.85,
        },
        {
            "entity_id": entity_map["Eskom Power Grid"],
            "signal_type": "operational",
            "timestamp": (now - timedelta(days=5)).isoformat(),
            "value": -0.5,
            "unit": "capacity-factor",
            "source": "scada",
            "confidence": 0.92,
        },
    ]

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/signals/bulk",
        json=signals_data,
        headers=headers,
        timeout=30,
    )
    signals = r.json()
    print(f"  Created {len(signals)} signals")

    print("Creating scenarios...")
    scenario_data = {
        "name": "Severe Drought Cascade",
        "description": "Severe drought triggers cross-domain cascade: water shortage -> crop failure -> food price spike -> FX stress -> bank liquidity crisis -> corporate defaults",
        "params": {
            "initial_shocks": {
                entity_map["Central Reservoir"]: 0.95,
                entity_map["Eskom Power Grid"]: 0.6,
            },
            "shock_ranges": {
                entity_map["Central Reservoir"]: [0.7, 1.0],
                entity_map["Eskom Power Grid"]: [0.3, 0.8],
            },
            "max_steps": 30,
            "monte_carlo_iterations": 200,
        },
    }

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/scenarios/",
        json=scenario_data,
        headers=headers,
    )
    scenario = r.json()
    print(f"  Created scenario: {scenario['id']}")

    mild_scenario = {
        "name": "Mild Market Stress",
        "description": "Moderate market downturn affecting financial entities",
        "params": {
            "initial_shocks": {
                entity_map["JSE Exchange"]: 0.6,
            },
            "shock_ranges": {
                entity_map["JSE Exchange"]: [0.3, 0.7],
            },
            "max_steps": 20,
            "monte_carlo_iterations": 100,
        },
    }

    r = httpx.post(
        f"{API_URL}/projects/{project_id}/scenarios/",
        json=mild_scenario,
        headers=headers,
    )
    print(f"  Created scenario: {r.json()['id']}")

    print("\n=== Seed Complete ===")
    print(f"Project ID: {project_id}")
    print(f"Entities: {len(entities)}")
    print(f"Dependencies: {len(deps)}")
    print(f"Signals: {len(signals)}")
    print(f"Scenarios: 2")
    print(f"\nLogin: admin / admin123")
    print(f"API: {API_URL}/docs")


if __name__ == "__main__":
    main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
