"""Fleet agent registry — durable when SQL Server is configured, in-memory otherwise.

Backs foundation capability #1: KoreNet Prime is the orchestration brain and must
know which agents exist, what they can do, and their authority tier (0/1 =
autonomous-eligible, 2 = propose-only for money/settlement/arming).
"""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional

import db


class AgentRegistry:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._mem: Dict[str, Dict[str, Any]] = {}
        self._pg = db.is_configured()
        if self._pg:
            # Fail-open: degrade to in-memory if SQL Server is unreachable rather
            # than crash-looping the service.
            try:
                db.get_pool()  # eager schema init
            except Exception:
                self._pg = False

    def register(self, agent_id: str, display_name: str,
                 capabilities: List[str], tier: int) -> None:
        if self._pg:
            import json

            pool = db.get_pool()
            capabilities_json = json.dumps(capabilities)
            with pool.connection() as conn:
                conn.execute(
                    """
                    MERGE dbo.korenet_prime_agents WITH (HOLDLOCK) AS t
                    USING (SELECT ? AS agent_id) AS s
                        ON t.agent_id = s.agent_id
                    WHEN MATCHED THEN UPDATE SET
                        display_name = ?, capabilities = ?, tier = ?,
                        updated_at = SYSUTCDATETIME()
                    WHEN NOT MATCHED THEN INSERT
                        (agent_id, display_name, capabilities, tier, updated_at)
                        VALUES (?, ?, ?, ?, SYSUTCDATETIME());
                    """,
                    (
                        agent_id,
                        display_name,
                        capabilities_json,
                        tier,
                        agent_id,
                        display_name,
                        capabilities_json,
                        tier,
                    ),
                )
            return
        with self._lock:
            self._mem[agent_id] = {
                "agentId": agent_id,
                "displayName": display_name,
                "capabilities": capabilities,
                "tier": tier,
            }

    def get(self, agent_id: str) -> Optional[Dict[str, Any]]:
        if self._pg:
            pool = db.get_pool()
            with pool.connection() as conn:
                row = conn.execute(
                    """
                    SELECT agent_id, display_name, capabilities, tier
                    FROM dbo.korenet_prime_agents WHERE agent_id = ?
                    """,
                    (agent_id,),
                ).fetchone()
            if row is None:
                return None
            return {
                "agentId": row[0],
                "displayName": row[1],
                "capabilities": row[2],
                "tier": row[3],
            }
        with self._lock:
            return self._mem.get(agent_id)

    def list(self) -> List[Dict[str, Any]]:
        if self._pg:
            pool = db.get_pool()
            with pool.connection() as conn:
                rows = conn.execute(
                    """
                    SELECT agent_id, display_name, capabilities, tier
                    FROM dbo.korenet_prime_agents ORDER BY agent_id
                    """
                ).fetchall()
            return [
                {
                    "agentId": r[0],
                    "displayName": r[1],
                    "capabilities": r[2],
                    "tier": r[3],
                }
                for r in rows
            ]
        with self._lock:
            return list(self._mem.values())

    def count(self) -> int:
        if self._pg:
            pool = db.get_pool()
            with pool.connection() as conn:
                row = conn.execute(
                    "SELECT count(*) FROM dbo.korenet_prime_agents"
                ).fetchone()
            return int(row[0])
        with self._lock:
            return len(self._mem)

    def backend(self) -> str:
        return "SqlServerBackend" if self._pg else "InMemoryBackend"
