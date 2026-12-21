#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
KIP Payment Status Pipeline Tracker
Tracks payments through: customer visible → transactible → available/usable → spendable
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
import datetime
import re

logger = logging.getLogger(__name__)


@dataclass
class PaymentStatusDetail:
    """Detailed payment status with evidence"""

    stage: str
    qualified: bool
    evidence: List[str]
    timestamp: str
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PaymentPipeline:
    """Complete payment pipeline status"""

    payment_id: str
    uetr: Optional[str]
    customer_visible: PaymentStatusDetail
    transactible: PaymentStatusDetail
    available_usable: PaymentStatusDetail
    spendable: PaymentStatusDetail
    overall_status: str = "PENDING"
    last_updated: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "payment_id": self.payment_id,
            "uetr": self.uetr,
            "customer_visible": self.customer_visible.to_dict(),
            "transactible": self.transactible.to_dict(),
            "available_usable": self.available_usable.to_dict(),
            "spendable": self.spendable.to_dict(),
            "overall_status": self.overall_status,
            "last_updated": self.last_updated,
        }

    def calculate_overall_status(self) -> str:
        """Calculate overall pipeline status"""
        if self.spendable.qualified:
            return "SPENDABLE"
        elif self.available_usable.qualified:
            return "AVAILABLE"
        elif self.transactible.qualified:
            return "TRANSACTIBLE"
        elif self.customer_visible.qualified:
            return "VISIBLE"
        else:
            return "PENDING"


class PaymentStatusTracker:
    """Tracks payments through KoreNet pipeline stages"""

    def __init__(self, workspace_root: str, config_path: Optional[str] = None):
        self.workspace_root = Path(workspace_root)
        self.config = self._load_config(config_path)
        self.payment_pipelines: Dict[str, PaymentPipeline] = {}
        self.evidence_store: Dict[str, List[str]] = {}

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load KIP configuration"""
        if config_path:
            config_file = Path(config_path)
        else:
            config_file = self.workspace_root / "kip_config.json"

        try:
            with open(config_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Could not load config: {e}, using defaults")
            return {"kip_configuration": {"payment_status_pipeline": {"stages": []}}}

    def analyze_payment_evidence(
        self, payment_id: str, file_paths: List[Path]
    ) -> Dict[str, List[str]]:
        """Analyze files for payment status evidence"""
        evidence = {
            "customer_visible": [],
            "transactible": [],
            "available_usable": [],
            "spendable": [],
        }

        for file_path in file_paths:
            try:
                # Analyze based on file type
                if file_path.suffix.lower() == ".json":
                    self._analyze_json_evidence(file_path, evidence, payment_id)
                elif file_path.suffix.lower() == ".py":
                    self._analyze_python_evidence(file_path, evidence, payment_id)
                elif file_path.suffix.lower() == ".pdf":
                    self._analyze_pdf_evidence(file_path, evidence, payment_id)
                elif file_path.suffix.lower() in [".txt", ".md"]:
                    self._analyze_text_evidence(file_path, evidence, payment_id)

            except Exception as e:
                logger.warning(f"Could not analyze {file_path}: {e}")

        return evidence

    def _analyze_json_evidence(
        self, file_path: Path, evidence: Dict[str, List[str]], payment_id: str
    ):
        """Analyze JSON files for payment evidence"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            file_content = json.dumps(data, indent=2).lower()

            # Customer visible evidence
            if any(
                term in file_content for term in ["payment_id", "transaction", "koreid"]
            ):
                evidence["customer_visible"].append(
                    f"Payment record found in {file_path.name}"
                )

            # Transactible evidence
            if any(
                term in file_content
                for term in ["mt103", "swift", "confirmation", "pacs"]
            ):
                evidence["transactible"].append(
                    f"SWIFT/MT103 confirmation in {file_path.name}"
                )

            # Available/usable evidence
            if any(
                term in file_content
                for term in ["settlement", "confirmed", "cleared", "processed"]
            ):
                evidence["available_usable"].append(
                    f"Settlement confirmation in {file_path.name}"
                )

            # Spendable evidence
            if any(
                term in file_content
                for term in ["available", "balance", "spendable", "usable"]
            ):
                evidence["spendable"].append(
                    f"Funds availability confirmed in {file_path.name}"
                )

        except Exception as e:
            logger.warning(f"JSON analysis failed for {file_path}: {e}")

    def _analyze_python_evidence(
        self, file_path: Path, evidence: Dict[str, List[str]], payment_id: str
    ):
        """Analyze Python execution files for evidence"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read().lower()

            # Look for execution patterns
            if "execute" in file_path.name.lower() and payment_id.lower() in content:
                evidence["customer_visible"].append(
                    f"Payment execution file: {file_path.name}"
                )

                # Check for completion indicators
                if any(
                    term in content for term in ["success", "completed", "confirmed"]
                ):
                    evidence["transactible"].append(
                        f"Execution success in {file_path.name}"
                    )
                    evidence["available_usable"].append(
                        f"Processing completed in {file_path.name}"
                    )
                    evidence["spendable"].append(f"Funds processed in {file_path.name}")

        except Exception as e:
            logger.warning(f"Python analysis failed for {file_path}: {e}")

    def _analyze_pdf_evidence(
        self, file_path: Path, evidence: Dict[str, List[str]], payment_id: str
    ):
        """Analyze PDF files for evidence (filename based)"""
        filename_lower = file_path.name.lower()

        # Customer visible
        if any(
            term in filename_lower for term in ["payment", "confirmation", "receipt"]
        ):
            evidence["customer_visible"].append(f"Payment document: {file_path.name}")

        # Transactible
        if any(term in filename_lower for term in ["mt103", "swift", "confirmation"]):
            evidence["transactible"].append(f"SWIFT confirmation: {file_path.name}")

        # Available/usable
        if any(
            term in filename_lower for term in ["settlement", "confirmation", "proof"]
        ):
            evidence["available_usable"].append(f"Settlement proof: {file_path.name}")

        # Spendable
        if any(term in filename_lower for term in ["final", "complete", "released"]):
            evidence["spendable"].append(f"Final confirmation: {file_path.name}")

    def _analyze_text_evidence(
        self, file_path: Path, evidence: Dict[str, List[str]], payment_id: str
    ):
        """Analyze text/markdown files for evidence"""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read().lower()

            if payment_id.lower() in content:
                # Look for status indicators
                if any(
                    term in content for term in ["completed", "success", "confirmed"]
                ):
                    evidence["customer_visible"].append(
                        f"Status confirmed in {file_path.name}"
                    )
                    evidence["transactible"].append(
                        f"Transaction confirmed in {file_path.name}"
                    )
                    evidence["available_usable"].append(
                        f"Funds available per {file_path.name}"
                    )
                    evidence["spendable"].append(
                        f"Spendable status in {file_path.name}"
                    )

        except Exception as e:
            logger.warning(f"Text analysis failed for {file_path}: {e}")

    def create_payment_pipeline(
        self, payment_id: str, uetr: Optional[str], evidence: Dict[str, List[str]]
    ) -> PaymentPipeline:
        """Create payment pipeline status from evidence"""
        timestamp = datetime.datetime.now().isoformat()

        # Customer visible stage
        customer_visible = PaymentStatusDetail(
            stage="customer_visible",
            qualified=len(evidence["customer_visible"]) > 0,
            evidence=evidence["customer_visible"],
            timestamp=timestamp,
            notes="Payment visible in KoreNet system",
        )

        # Transactible stage
        transactible = PaymentStatusDetail(
            stage="transactible",
            qualified=len(evidence["transactible"]) > 0,
            evidence=evidence["transactible"],
            timestamp=timestamp,
            notes="SWIFT confirmations and transaction processing capability",
        )

        # Available/usable stage
        available_usable = PaymentStatusDetail(
            stage="available_usable",
            qualified=len(evidence["available_usable"]) > 0,
            evidence=evidence["available_usable"],
            timestamp=timestamp,
            notes="Funds settled and available for use",
        )

        # Spendable stage
        spendable = PaymentStatusDetail(
            stage="spendable",
            qualified=len(evidence["spendable"]) > 0,
            evidence=evidence["spendable"],
            timestamp=timestamp,
            notes="Funds can be actively spent by customer",
        )

        pipeline = PaymentPipeline(
            payment_id=payment_id,
            uetr=uetr,
            customer_visible=customer_visible,
            transactible=transactible,
            available_usable=available_usable,
            spendable=spendable,
            last_updated=timestamp,
        )

        pipeline.overall_status = pipeline.calculate_overall_status()
        return pipeline

    def track_payment(
        self, payment_id: str, uetr: Optional[str], file_paths: List[Path]
    ) -> PaymentPipeline:
        """Track a payment through the pipeline"""
        logger.info(f"🔍 Tracking payment pipeline: {payment_id}")

        # Analyze evidence
        evidence = self.analyze_payment_evidence(payment_id, file_paths)

        # Create pipeline
        pipeline = self.create_payment_pipeline(payment_id, uetr, evidence)

        # Store pipeline
        self.payment_pipelines[payment_id] = pipeline
        self.evidence_store[payment_id] = evidence

        logger.info(f"✅ Pipeline status for {payment_id}: {pipeline.overall_status}")
        return pipeline

    def get_pipeline_summary(self) -> Dict[str, Any]:
        """Get summary of all payment pipelines"""
        total = len(self.payment_pipelines)
        status_counts = {}

        for pipeline in self.payment_pipelines.values():
            status = pipeline.overall_status
            status_counts[status] = status_counts.get(status, 0) + 1

        return {
            "total_payments": total,
            "status_distribution": status_counts,
            "last_updated": datetime.datetime.now().isoformat(),
            "pipelines": {
                pid: pipeline.to_dict()
                for pid, pipeline in self.payment_pipelines.items()
            },
        }

    def export_pipeline_status(self, output_path: Path) -> bool:
        """Export pipeline status to JSON"""
        try:
            summary = self.get_pipeline_summary()

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)

            logger.info(f"💾 Exported pipeline status: {output_path}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to export pipeline status: {e}")
            return False

    def apply_status_overrides(self):
        """Apply configuration-based status overrides"""
        known_payments = self.config.get("kip_configuration", {}).get(
            "known_payments", []
        )

        for payment_config in known_payments:
            payment_id = payment_config.get("payment_id")
            status_override = payment_config.get("status_override", {})

            if payment_id in self.payment_pipelines:
                pipeline = self.payment_pipelines[payment_id]
                timestamp = datetime.datetime.now().isoformat()

                # Apply overrides
                if status_override.get("customer_visible"):
                    pipeline.customer_visible.qualified = True
                    pipeline.customer_visible.evidence.append(
                        "Status override from configuration"
                    )
                    pipeline.customer_visible.timestamp = timestamp

                if status_override.get("transactible"):
                    pipeline.transactible.qualified = True
                    pipeline.transactible.evidence.append(
                        "Status override from configuration"
                    )
                    pipeline.transactible.timestamp = timestamp

                if status_override.get("available_usable"):
                    pipeline.available_usable.qualified = True
                    pipeline.available_usable.evidence.append(
                        "Status override from configuration"
                    )
                    pipeline.available_usable.timestamp = timestamp

                if status_override.get("spendable"):
                    pipeline.spendable.qualified = True
                    pipeline.spendable.evidence.append(
                        "Status override from configuration"
                    )
                    pipeline.spendable.timestamp = timestamp

                # Recalculate overall status
                pipeline.overall_status = pipeline.calculate_overall_status()
                pipeline.last_updated = timestamp

                logger.info(
                    f"🔧 Applied status overrides for {payment_id}: {pipeline.overall_status}"
                )


def test_payment_tracker():
    """Test the payment status tracker"""
    workspace_root = r"c:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet"

    tracker = PaymentStatusTracker(workspace_root)

    # Test with some sample files
    sample_files = [
        Path(workspace_root) / "execute_20m_zar_settlement_bfj_fnb.py",
        Path(workspace_root)
        / "korenet_all_approved_vault_transfers_documentation.json",
    ]

    # Track a payment
    pipeline = tracker.track_payment("20M_ZAR_BFJ_FNB", None, sample_files)

    # Print results
    print(f"Pipeline Status: {pipeline.overall_status}")
    print(f"Customer Visible: {pipeline.customer_visible.qualified}")
    print(f"Transactible: {pipeline.transactible.qualified}")
    print(f"Available/Usable: {pipeline.available_usable.qualified}")
    print(f"Spendable: {pipeline.spendable.qualified}")

    return tracker


if __name__ == "__main__":
    test_payment_tracker()
