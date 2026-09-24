"""
Transaction Enrichment Engine - Round 17 Feature 5.
Enrich transactions with metadata (BIC lookup, geo, risk).
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class EnrichmentResult:
    enrichment_id: str = field(default_factory=lambda: f"ENR-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    enrichments: Dict[str, Any] = field(default_factory=dict)
    sources_queried: List[str] = field(default_factory=list)
    duration_ms: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"enrichment_id": self.enrichment_id, "kore_id": self.kore_id, "enrichment_count": len(self.enrichments), "sources_queried": self.sources_queried, "duration_ms": round(self.duration_ms, 2), "created_at": self.created_at}

BIC_DATABASE = {"SBZAZAJJ": {"bank": "Standard Bank", "country": "ZA", "city": "Johannesburg"}, "ABORJHJ0": {"bank": "Absa Bank", "country": "ZA", "city": "Johannesburg"}, "FIRNZAJJ": {"bank": "First National Bank", "country": "ZA", "city": "Johannesburg"}, "NEDSZAJJ": {"bank": "Nedbank", "country": "ZA", "city": "Johannesburg"}, "CABORJHJ": {"bank": "Capitec Bank", "country": "ZA", "city": "Stellenbosch"}, "IVESZAJJ": {"bank": "Investec", "country": "ZA", "city": "Johannesburg"}}

class TransactionEnrichmentEngine:
    """Enrich transactions with metadata."""
    def __init__(self) -> None:
        self._results: List[EnrichmentResult] = []
        self._enrichment_rules: Dict[str, Dict[str, Any]] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def add_enrichment_rule(self, name: str, source: str, config: Optional[Dict[str, Any]] = None) -> None:
        self._enrichment_rules[name] = {"source": source, "config": config or {}}

    def enrich(self, kore_id: str, payment_data: Dict[str, Any]) -> EnrichmentResult:
        result = EnrichmentResult(kore_id=kore_id)
        sources = []
        sender_bic = payment_data.get("sender_bic", "")
        if sender_bic and sender_bic in BIC_DATABASE:
            result.enrichments["sender_bank"] = BIC_DATABASE[sender_bic]
            sources.append("BIC_DATABASE")
        receiver_bic = payment_data.get("receiver_bic", "")
        if receiver_bic and receiver_bic in BIC_DATABASE:
            result.enrichments["receiver_bank"] = BIC_DATABASE[receiver_bic]
            sources.append("BIC_DATABASE")
        amount = float(payment_data.get("amount_zar", 0))
        if amount > 100000:
            result.enrichments["risk_level"] = "HIGH"
        elif amount > 10000:
            result.enrichments["risk_level"] = "MEDIUM"
        else:
            result.enrichments["risk_level"] = "LOW"
        sources.append("RISK_ENGINE")
        result.enrichments["currency_info"] = {"code": "ZAR", "name": "South African Rand", "symbol": "R", "decimal_places": 2}
        sources.append("CURRENCY_DB")
        result.sources_queried = sources
        result.duration_ms = 2.5
        self._results.append(result)
        return result

    def get_enrichment(self, kore_id: str) -> Optional[EnrichmentResult]:
        return next((r for r in self._results if r.kore_id == kore_id), None)

    def list_enrichments(self, limit: int = 100) -> List[EnrichmentResult]:
        return self._results[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_enrichments": len(self._results), "avg_duration_ms": round(sum(r.duration_ms for r in self._results) / max(len(self._results), 1), 2), "enrichment_rules": len(self._enrichment_rules), "initialized_at": self._initialized_at}
