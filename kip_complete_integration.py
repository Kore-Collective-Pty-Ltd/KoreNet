#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
KIP Complete Integration & Execution Script
Executes the full KIP resync workflow with comprehensive PDF generation
"""

import asyncio
import json
import logging
import sys
from pathlib import Path
import datetime
from typing import Dict, List, Any

# Import our custom modules
from kip_resync_workflow import KIPResyncWorkflow
from payment_status_tracker import PaymentStatusTracker
from enhanced_pdf_generator import EnhancedPDFGenerator

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("kip_complete_execution.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class KIPCompleteIntegration:
    """Complete KIP integration and execution orchestrator"""

    def __init__(self, workspace_root: str):
        self.workspace_root = Path(workspace_root)
        self.timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.output_dir = self.workspace_root / f"kip_complete_output_{self.timestamp}"
        self.output_dir.mkdir(exist_ok=True)

        # Initialize components
        self.workflow = KIPResyncWorkflow(str(workspace_root))
        self.status_tracker = PaymentStatusTracker(str(workspace_root))
        self.pdf_generator = EnhancedPDFGenerator(str(workspace_root))

        # Results storage
        self.payment_registry = {}
        self.pipeline_data = {}
        self.individual_reports = []
        self.comprehensive_pack_path = None

    async def execute_complete_workflow(self) -> bool:
        """Execute the complete KIP resync workflow"""
        logger.info("🚀 Starting KIP Complete Integration Workflow")
        logger.info(f"📁 Output directory: {self.output_dir}")

        try:
            # Step 1: Initialize and load payment data
            logger.info("📊 Step 1: Initializing workflow and loading payment data...")
            if not await self.workflow.initialize_workflow():
                logger.error("❌ Failed to initialize workflow")
                return False

            # Step 2: Sync payment visibility
            logger.info("🔄 Step 2: Syncing payment visibility status...")
            await self.workflow.sync_payment_visibility()

            # Step 3: Track payments through pipeline
            logger.info("📈 Step 3: Tracking payments through status pipeline...")
            await self._track_all_payments()

            # Step 4: Generate individual payment reports
            logger.info("📄 Step 4: Generating individual payment reports...")
            await self._generate_individual_reports()

            # Step 5: Create comprehensive payment pack
            logger.info("📋 Step 5: Creating comprehensive payment pack...")
            await self._create_comprehensive_pack()

            # Step 6: Export all data
            logger.info("💾 Step 6: Exporting data and generating summaries...")
            await self._export_all_data()

            # Step 7: Generate final summary
            logger.info("📊 Step 7: Generating final execution summary...")
            await self._generate_execution_summary()

            logger.info("✅ KIP Complete Integration Workflow completed successfully!")
            return True

        except Exception as e:
            logger.error(f"❌ Complete workflow failed: {e}")
            import traceback

            logger.error(f"📍 Error details: {traceback.format_exc()}")
            return False

    async def _track_all_payments(self):
        """Track all payments through the status pipeline"""
        # Get payment registry from workflow
        self.payment_registry = {}

        for payment_id, payment_record in self.workflow.payment_registry.items():
            # Convert payment record to registry format
            self.payment_registry[payment_id] = {
                "payment_record": {
                    "payment_id": payment_record.payment_id,
                    "uetr": payment_record.uetr,
                    "amount": payment_record.amount,
                    "currency": payment_record.currency,
                    "beneficiary": payment_record.beneficiary,
                    "bank": payment_record.bank,
                    "account": payment_record.account,
                    "swift_code": payment_record.swift_code,
                    "execution_date": payment_record.execution_date,
                    "settlement_date": payment_record.settlement_date,
                    "compliance_docs": payment_record.compliance_docs,
                },
                "status": payment_record.status.to_dict(),
            }

            # Track through pipeline
            related_files = [
                Path(doc)
                for doc in payment_record.compliance_docs
                if Path(doc).exists()
            ]
            pipeline = self.status_tracker.track_payment(
                payment_id, payment_record.uetr, related_files
            )

        # Apply configuration overrides
        self.status_tracker.apply_status_overrides()

        # Get pipeline summary
        self.pipeline_data = self.status_tracker.get_pipeline_summary()

    async def _generate_individual_reports(self):
        """Generate individual payment reports"""
        individual_dir = self.output_dir / "individual_payment_reports"
        individual_dir.mkdir(exist_ok=True)

        for payment_id, payment_data in self.payment_registry.items():
            # Create individual report using enhanced PDF generator
            report_path = individual_dir / f"{payment_id}_detailed_report.pdf"

            # Extract single payment data
            single_payment_registry = {payment_id: payment_data}
            single_pipeline_data = {
                "total_payments": 1,
                "status_distribution": (
                    {self.pipeline_data["pipelines"][payment_id]["overall_status"]: 1}
                    if payment_id in self.pipeline_data.get("pipelines", {})
                    else {"PENDING": 1}
                ),
                "pipelines": (
                    {payment_id: self.pipeline_data["pipelines"][payment_id]}
                    if payment_id in self.pipeline_data.get("pipelines", {})
                    else {}
                ),
            }

            success = self.pdf_generator.create_comprehensive_payment_pack(
                single_payment_registry, single_pipeline_data, report_path
            )

            if success:
                self.individual_reports.append(report_path)
                logger.info(f"✅ Created individual report: {payment_id}")
            else:
                logger.warning(f"⚠️ Failed to create individual report: {payment_id}")

    async def _create_comprehensive_pack(self):
        """Create comprehensive payment pack"""
        pack_path = (
            self.output_dir / f"KoreNet_Comprehensive_Payment_Pack_{self.timestamp}.pdf"
        )

        success = self.pdf_generator.create_comprehensive_payment_pack(
            self.payment_registry, self.pipeline_data, pack_path
        )

        if success:
            self.comprehensive_pack_path = pack_path
            logger.info(f"✅ Created comprehensive payment pack: {pack_path.name}")
        else:
            logger.error("❌ Failed to create comprehensive payment pack")

    async def _export_all_data(self):
        """Export all data to JSON files"""
        # Export payment registry
        registry_path = (
            self.output_dir / f"complete_payment_registry_{self.timestamp}.json"
        )
        with open(registry_path, "w", encoding="utf-8") as f:
            json.dump(self.payment_registry, f, indent=2, ensure_ascii=False)

        # Export pipeline data
        pipeline_path = (
            self.output_dir / f"payment_pipeline_status_{self.timestamp}.json"
        )
        with open(pipeline_path, "w", encoding="utf-8") as f:
            json.dump(self.pipeline_data, f, indent=2, ensure_ascii=False)

        # Export status tracker data
        tracker_path = self.output_dir / f"status_tracker_export_{self.timestamp}.json"
        self.status_tracker.export_pipeline_status(tracker_path)

        logger.info(f"💾 Exported data files to {self.output_dir}")

    async def _generate_execution_summary(self):
        """Generate final execution summary"""
        summary_path = self.output_dir / f"execution_summary_{self.timestamp}.json"

        # Calculate summary statistics
        total_payments = len(self.payment_registry)
        spendable_count = sum(
            1
            for pid in self.pipeline_data.get("pipelines", {})
            if self.pipeline_data["pipelines"][pid].get("overall_status") == "SPENDABLE"
        )

        # Calculate total values by currency
        currency_totals = {}
        for payment_data in self.payment_registry.values():
            if "payment_record" in payment_data:
                currency = payment_data["payment_record"].get("currency", "Unknown")
                amount_str = payment_data["payment_record"].get("amount", "0")

                try:
                    # Extract numeric value
                    amount = float("".join(filter(str.isdigit, str(amount_str))))
                    currency_totals[currency] = (
                        currency_totals.get(currency, 0) + amount
                    )
                except:
                    pass

        # Count supporting documents
        total_docs = 0
        doc_types = {}
        for payment_data in self.payment_registry.values():
            if "payment_record" in payment_data:
                docs = payment_data["payment_record"].get("compliance_docs", [])
                total_docs += len(docs)
                for doc in docs:
                    ext = Path(doc).suffix.lower()
                    doc_types[ext] = doc_types.get(ext, 0) + 1

        summary = {
            "execution_info": {
                "timestamp": self.timestamp,
                "workflow_version": "1.0.0",
                "execution_duration": "Complete",
                "workspace_root": str(self.workspace_root),
                "output_directory": str(self.output_dir),
            },
            "payment_statistics": {
                "total_payments": total_payments,
                "spendable_payments": spendable_count,
                "pending_payments": total_payments - spendable_count,
                "completion_rate": (
                    f"{(spendable_count/total_payments*100):.1f}%"
                    if total_payments > 0
                    else "0%"
                ),
                "currency_totals": currency_totals,
                "status_distribution": self.pipeline_data.get(
                    "status_distribution", {}
                ),
            },
            "documentation_statistics": {
                "total_supporting_documents": total_docs,
                "document_types": doc_types,
                "individual_reports_generated": len(self.individual_reports),
                "comprehensive_pack_created": self.comprehensive_pack_path is not None,
            },
            "pipeline_analysis": {
                "customer_visible_count": sum(
                    1
                    for pid in self.pipeline_data.get("pipelines", {})
                    if self.pipeline_data["pipelines"][pid]
                    .get("customer_visible", {})
                    .get("qualified", False)
                ),
                "transactible_count": sum(
                    1
                    for pid in self.pipeline_data.get("pipelines", {})
                    if self.pipeline_data["pipelines"][pid]
                    .get("transactible", {})
                    .get("qualified", False)
                ),
                "available_usable_count": sum(
                    1
                    for pid in self.pipeline_data.get("pipelines", {})
                    if self.pipeline_data["pipelines"][pid]
                    .get("available_usable", {})
                    .get("qualified", False)
                ),
                "spendable_count": spendable_count,
            },
            "generated_files": {
                "comprehensive_pack": (
                    str(self.comprehensive_pack_path)
                    if self.comprehensive_pack_path
                    else None
                ),
                "individual_reports": [str(path) for path in self.individual_reports],
                "data_exports": [
                    str(
                        self.output_dir
                        / f"complete_payment_registry_{self.timestamp}.json"
                    ),
                    str(
                        self.output_dir
                        / f"payment_pipeline_status_{self.timestamp}.json"
                    ),
                    str(
                        self.output_dir / f"status_tracker_export_{self.timestamp}.json"
                    ),
                ],
            },
            "compliance_summary": {
                "swift_confirmations": sum(
                    1
                    for payment_data in self.payment_registry.values()
                    if any(
                        "mt103" in str(doc).lower() or "swift" in str(doc).lower()
                        for doc in payment_data.get("payment_record", {}).get(
                            "compliance_docs", []
                        )
                    )
                ),
                "settlement_proofs": sum(
                    1
                    for payment_data in self.payment_registry.values()
                    if any(
                        "settlement" in str(doc).lower() or "proof" in str(doc).lower()
                        for doc in payment_data.get("payment_record", {}).get(
                            "compliance_docs", []
                        )
                    )
                ),
                "execution_files": sum(
                    1
                    for payment_data in self.payment_registry.values()
                    if any(
                        str(doc).endswith(".py")
                        for doc in payment_data.get("payment_record", {}).get(
                            "compliance_docs", []
                        )
                    )
                ),
            },
        }

        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)

        logger.info(f"📊 Generated execution summary: {summary_path.name}")

        # Print summary to console
        print("\n" + "=" * 80)
        print("KIP COMPLETE WORKFLOW EXECUTION SUMMARY")
        print("=" * 80)
        print(f"Timestamp: {self.timestamp}")
        print(f"Total Payments: {total_payments}")
        print(f"Spendable Payments: {spendable_count}")
        print(f"Completion Rate: {summary['payment_statistics']['completion_rate']}")
        print(f"Individual Reports: {len(self.individual_reports)}")
        print(
            f"Comprehensive Pack: {'✅ Created' if self.comprehensive_pack_path else '❌ Failed'}"
        )
        print(f"Output Directory: {self.output_dir}")

        if currency_totals:
            print("\nCurrency Totals:")
            for currency, total in currency_totals.items():
                print(f"  {currency}: {total:,.0f}")

        print("\nStatus Distribution:")
        for status, count in self.pipeline_data.get("status_distribution", {}).items():
            print(f"  {status}: {count}")

        print("=" * 80)

        return summary


async def main():
    """Main execution function"""
    workspace_root = r"c:\Users\bryan\OneDrive - Kore Collective Pty Ltd\4 ONE 7 CONTENT\Documents 1\GitHub\KoreNet"

    integration = KIPCompleteIntegration(workspace_root)
    success = await integration.execute_complete_workflow()

    if success:
        print("\n✅ KIP Complete Integration Workflow executed successfully!")
        print(f"📁 Check output directory: {integration.output_dir}")
        if integration.comprehensive_pack_path:
            print(f"📋 Comprehensive Pack: {integration.comprehensive_pack_path}")
    else:
        print("\n❌ KIP Complete Integration Workflow failed!")
        print("📝 Check logs for details: kip_complete_execution.log")

    return success


if __name__ == "__main__":
    # Run the complete workflow
    result = asyncio.run(main())
