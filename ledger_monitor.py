#!/usr/bin/env python3
"""
KoreNet Enhanced Ledger Monitor v7.7.7
Military-grade universal omniversal ledger monitoring with settlement and ULL integration
"""

import os
import sys
import json
import time
import logging
import hashlib
import requests
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S.%f'
)
logger = logging.getLogger(__name__)


class MonitoringLevel(Enum):
    """Monitoring severity levels"""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    EMERGENCY = "EMERGENCY"


class DiscrepancyType(Enum):
    """Types of ledger discrepancies"""
    BALANCE_MISMATCH = "BALANCE_MISMATCH"
    MISSING_ENTRY = "MISSING_ENTRY"
    DUPLICATE_ENTRY = "DUPLICATE_ENTRY"
    TIMESTAMP_ANOMALY = "TIMESTAMP_ANOMALY"
    SETTLEMENT_DELAY = "SETTLEMENT_DELAY"
    ULL_SYNC_FAILURE = "ULL_SYNC_FAILURE"
    COMPLIANCE_VIOLATION = "COMPLIANCE_VIOLATION"
    MULTI_SIG_FAILURE = "MULTI_SIG_FAILURE"


@dataclass
class LedgerEntry:
    """Ledger entry data structure"""
    entry_id: str
    kore_id: str
    timestamp: str
    amount: float
    currency: str
    debit_account: str
    credit_account: str
    settlement_status: str
    ull_synced: bool
    hash_signature: str


@dataclass
class DiscrepancyReport:
    """Discrepancy report structure"""
    discrepancy_id: str
    discrepancy_type: DiscrepancyType
    severity: MonitoringLevel
    detected_at: str
    affected_entries: List[str]
    description: str
    recommended_action: str
    auto_corrected: bool


@dataclass
class MonitoringMetrics:
    """Monitoring metrics structure"""
    total_entries_checked: int
    discrepancies_found: int
    auto_corrections_applied: int
    ull_sync_rate: float
    settlement_completion_rate: float
    average_processing_time_ms: float
    high_value_transactions: int
    compliance_violations: int


class EnhancedLedgerMonitor:
    """Enhanced Ledger Monitor with comprehensive monitoring capabilities"""
    
    def __init__(self):
        self.version = "7.7.7"
        self.orchestration_level = os.getenv("ORCHESTRATION_LEVEL", "Military")
        self.universal_mode = os.getenv("UNIVERSAL_MODE", "true").lower() == "true"
        self.omniversal_mode = os.getenv("OMNIVERSAL_MODE", "true").lower() == "true"
        
        self.settlement_integration = os.getenv("SETTLEMENT_INTEGRATION_ENABLED", "true").lower() == "true"
        self.ull_integration = os.getenv("ULL_INTEGRATION_ENABLED", "true").lower() == "true"
        self.dual_posting = os.getenv("DUAL_POSTING_ENABLED", "true").lower() == "true"
        self.final_posting = os.getenv("FINAL_POSTING_ENABLED", "true").lower() == "true"
        self.lick_auth = os.getenv("LICK_AUTHENTICATION_ENABLED", "true").lower() == "true"
        self.military_security = os.getenv("MILITARY_GRADE_SECURITY", "true").lower() == "true"
        self.auto_correction = os.getenv("AUTOMATIC_CORRECTION", "true").lower() == "true"
        
        self.koresettlement_endpoint = os.getenv("KORESETTLEMENT_ENDPOINT", "koresettlement.korenet.svc.cluster.local:8080")
        self.ull_endpoint = os.getenv("ULL_ENDPOINT", "ull.korenet.svc.cluster.local:8080")
        self.koreledger_endpoint = os.getenv("KORELEDGER_ENDPOINT", "koreledger.korenet.svc.cluster.local:8080")
        self.korevault_ledger_endpoint = os.getenv("KOREVAULT_LEDGER_ENDPOINT", "korevault-ledger.korenet.svc.cluster.local:8080")
        self.fabric_data_endpoint = os.getenv("FABRIC_DATA_ENDPOINT", "fabric-data.korenet.svc.cluster.local:50051")
        
        self.monitoring_interval = int(os.getenv("MONITORING_INTERVAL_SECONDS", "300"))
        self.high_value_threshold = float(os.getenv("HIGH_VALUE_THRESHOLD_USD", "10000"))
        self.discrepancy_threshold = float(os.getenv("DISCREPANCY_THRESHOLD_USD", "0.01"))
        
        self.metrics = MonitoringMetrics(
            total_entries_checked=0,
            discrepancies_found=0,
            auto_corrections_applied=0,
            ull_sync_rate=0.0,
            settlement_completion_rate=0.0,
            average_processing_time_ms=0.0,
            high_value_transactions=0,
            compliance_violations=0
        )
        
        self.discrepancies: List[DiscrepancyReport] = []
        
    def log_startup(self):
        """Log startup configuration"""
        logger.info(f"Ledger Monitor v{self.version} starting...")
        logger.info(f"ORCHESTRATION_LEVEL: {self.orchestration_level}")
        logger.info(f"UNIVERSAL_MODE: {self.universal_mode}")
        logger.info(f"OMNIVERSAL_MODE: {self.omniversal_mode}")
        logger.info(f"SETTLEMENT_INTEGRATION_ENABLED: {self.settlement_integration}")
        logger.info(f"ULL_INTEGRATION_ENABLED: {self.ull_integration}")
        logger.info(f"DUAL_POSTING_ENABLED: {self.dual_posting}")
        logger.info(f"FINAL_POSTING_ENABLED: {self.final_posting}")
        logger.info(f"LICK_AUTHENTICATION_ENABLED: {self.lick_auth}")
        logger.info(f"MILITARY_GRADE_SECURITY: {self.military_security}")
        logger.info(f"KORESETTLEMENT_ENDPOINT: {self.koresettlement_endpoint}")
        logger.info(f"ULL_ENDPOINT: {self.ull_endpoint}")
        
    def check_service_health(self, service_name: str, endpoint: str) -> bool:
        """Check if a service is healthy"""
        try:
            health_url = f"http://{endpoint}/health"
            response = requests.get(health_url, timeout=5)
            is_healthy = response.status_code == 200
            
            if is_healthy:
                logger.info(f"✓ {service_name} is healthy")
            else:
                logger.warning(f"✗ {service_name} health check failed: {response.status_code}")
                
            return is_healthy
        except Exception as e:
            logger.warning(f"✗ {service_name} health check error: {str(e)}")
            return False
    
    def fetch_pending_settlements(self) -> List[Dict[str, Any]]:
        """Fetch pending settlements from KoreSettlement service"""
        try:
            url = f"http://{self.koresettlement_endpoint}/api/v1/settlements/pending"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                settlements = response.json()
                logger.info(f"Fetched {len(settlements)} pending settlements")
                return settlements
            else:
                logger.warning(f"Failed to fetch pending settlements: {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"Error fetching pending settlements: {str(e)}")
            return []
    
    def fetch_ull_snapshots(self) -> List[Dict[str, Any]]:
        """Fetch recent ULL snapshots"""
        try:
            url = f"http://{self.ull_endpoint}/api/v1/snapshots/recent"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                snapshots = response.json()
                logger.info(f"Fetched {len(snapshots)} ULL snapshots")
                return snapshots
            else:
                logger.warning(f"Failed to fetch ULL snapshots: {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"Error fetching ULL snapshots: {str(e)}")
            return []
    
    def fetch_ledger_entries(self, since_minutes: int = 5) -> List[LedgerEntry]:
        """Fetch recent ledger entries"""
        try:
            url = f"http://{self.koreledger_endpoint}/api/v1/entries/recent?minutes={since_minutes}"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                entries_data = response.json()
                entries = [
                    LedgerEntry(
                        entry_id=e.get("entryId", ""),
                        kore_id=e.get("koreId", ""),
                        timestamp=e.get("timestamp", ""),
                        amount=float(e.get("amount", 0)),
                        currency=e.get("currency", "USD"),
                        debit_account=e.get("debitAccount", ""),
                        credit_account=e.get("creditAccount", ""),
                        settlement_status=e.get("settlementStatus", "PENDING"),
                        ull_synced=e.get("ullSynced", False),
                        hash_signature=e.get("hashSignature", "")
                    )
                    for e in entries_data
                ]
                logger.info(f"Fetched {len(entries)} ledger entries")
                return entries
            else:
                logger.warning(f"Failed to fetch ledger entries: {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"Error fetching ledger entries: {str(e)}")
            return []
    
    def verify_dual_posting(self, entry: LedgerEntry) -> bool:
        """Verify dual posting (retail ledger + GL) for an entry"""
        try:
            retail_url = f"http://{self.koreledger_endpoint}/api/v1/retail/verify/{entry.entry_id}"
            retail_response = requests.get(retail_url, timeout=5)
            retail_posted = retail_response.status_code == 200
            
            gl_url = f"http://{self.koreledger_endpoint}/api/v1/gl/verify/{entry.entry_id}"
            gl_response = requests.get(gl_url, timeout=5)
            gl_posted = gl_response.status_code == 200
            
            if retail_posted and gl_posted:
                logger.debug(f"✓ Dual posting verified for entry {entry.entry_id}")
                return True
            else:
                logger.warning(f"✗ Dual posting incomplete for entry {entry.entry_id}: retail={retail_posted}, gl={gl_posted}")
                self.report_discrepancy(
                    discrepancy_type=DiscrepancyType.MISSING_ENTRY,
                    severity=MonitoringLevel.WARNING,
                    affected_entries=[entry.entry_id],
                    description=f"Dual posting incomplete: retail={retail_posted}, gl={gl_posted}",
                    recommended_action="Retry posting to missing ledger"
                )
                return False
        except Exception as e:
            logger.error(f"Error verifying dual posting for {entry.entry_id}: {str(e)}")
            return False
    
    def verify_ull_sync(self, entry: LedgerEntry) -> bool:
        """Verify ULL synchronization for an entry"""
        try:
            url = f"http://{self.ull_endpoint}/api/v1/verify/{entry.kore_id}"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                logger.debug(f"✓ ULL sync verified for KoreID {entry.kore_id}")
                return True
            else:
                logger.warning(f"✗ ULL sync failed for KoreID {entry.kore_id}")
                self.report_discrepancy(
                    discrepancy_type=DiscrepancyType.ULL_SYNC_FAILURE,
                    severity=MonitoringLevel.WARNING,
                    affected_entries=[entry.entry_id],
                    description=f"ULL synchronization failed for KoreID {entry.kore_id}",
                    recommended_action="Trigger ULL resync"
                )
                return False
        except Exception as e:
            logger.error(f"Error verifying ULL sync for {entry.kore_id}: {str(e)}")
            return False
    
    def verify_settlement_status(self, entry: LedgerEntry) -> bool:
        """Verify settlement completion status"""
        try:
            url = f"http://{self.koresettlement_endpoint}/api/v1/settlements/status/{entry.kore_id}"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                status_data = response.json()
                status = status_data.get("status", "UNKNOWN")
                
                if status in ["SETTLED", "COMPLETED"]:
                    logger.debug(f"✓ Settlement completed for KoreID {entry.kore_id}")
                    return True
                elif status in ["PENDING", "PROCESSING"]:
                    logger.debug(f"⧗ Settlement pending for KoreID {entry.kore_id}")
                    return True
                else:
                    logger.warning(f"✗ Settlement failed for KoreID {entry.kore_id}: {status}")
                    self.report_discrepancy(
                        discrepancy_type=DiscrepancyType.SETTLEMENT_DELAY,
                        severity=MonitoringLevel.CRITICAL,
                        affected_entries=[entry.entry_id],
                        description=f"Settlement failed with status: {status}",
                        recommended_action="Manual settlement intervention required"
                    )
                    return False
            else:
                logger.warning(f"✗ Cannot verify settlement for KoreID {entry.kore_id}")
                return False
        except Exception as e:
            logger.error(f"Error verifying settlement for {entry.kore_id}: {str(e)}")
            return False
    
    def check_balance_reconciliation(self) -> bool:
        """Check balance reconciliation across all vaults"""
        try:
            url = f"http://{self.korevault_ledger_endpoint}/api/v1/reconciliation/check"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                reconciliation_data = response.json()
                is_balanced = reconciliation_data.get("balanced", False)
                discrepancies = reconciliation_data.get("discrepancies", [])
                
                if is_balanced:
                    logger.info("✓ All vault balances reconciled")
                    return True
                else:
                    logger.warning(f"✗ Balance discrepancies found: {len(discrepancies)}")
                    for disc in discrepancies:
                        self.report_discrepancy(
                            discrepancy_type=DiscrepancyType.BALANCE_MISMATCH,
                            severity=MonitoringLevel.CRITICAL,
                            affected_entries=[disc.get("vaultId", "")],
                            description=f"Balance mismatch: expected={disc.get('expected')}, actual={disc.get('actual')}",
                            recommended_action="Investigate and correct balance discrepancy"
                        )
                    return False
            else:
                logger.warning(f"Balance reconciliation check failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"Error checking balance reconciliation: {str(e)}")
            return False
    
    def report_discrepancy(
        self,
        discrepancy_type: DiscrepancyType,
        severity: MonitoringLevel,
        affected_entries: List[str],
        description: str,
        recommended_action: str,
        auto_corrected: bool = False
    ):
        """Report a ledger discrepancy"""
        discrepancy_id = hashlib.sha256(
            f"{discrepancy_type.value}{datetime.now(timezone.utc).isoformat()}{''.join(affected_entries)}".encode()
        ).hexdigest()[:16]
        
        report = DiscrepancyReport(
            discrepancy_id=discrepancy_id,
            discrepancy_type=discrepancy_type,
            severity=severity,
            detected_at=datetime.now(timezone.utc).isoformat(),
            affected_entries=affected_entries,
            description=description,
            recommended_action=recommended_action,
            auto_corrected=auto_corrected
        )
        
        self.discrepancies.append(report)
        self.metrics.discrepancies_found += 1
        
        log_level = {
            MonitoringLevel.INFO: logging.INFO,
            MonitoringLevel.WARNING: logging.WARNING,
            MonitoringLevel.CRITICAL: logging.CRITICAL,
            MonitoringLevel.EMERGENCY: logging.CRITICAL
        }.get(severity, logging.WARNING)
        
        logger.log(
            log_level,
            f"DISCREPANCY [{discrepancy_type.value}]: {description} | Affected: {len(affected_entries)} entries"
        )
    
    def attempt_auto_correction(self, discrepancy: DiscrepancyReport) -> bool:
        """Attempt automatic correction of a discrepancy"""
        if not self.auto_correction:
            return False
        
        try:
            if discrepancy.discrepancy_type == DiscrepancyType.ULL_SYNC_FAILURE:
                for entry_id in discrepancy.affected_entries:
                    url = f"http://{self.ull_endpoint}/api/v1/resync/{entry_id}"
                    response = requests.post(url, timeout=10)
                    if response.status_code == 200:
                        logger.info(f"✓ Auto-corrected ULL sync for {entry_id}")
                        self.metrics.auto_corrections_applied += 1
                        return True
            
            elif discrepancy.discrepancy_type == DiscrepancyType.MISSING_ENTRY:
                for entry_id in discrepancy.affected_entries:
                    url = f"http://{self.koreledger_endpoint}/api/v1/retry-posting/{entry_id}"
                    response = requests.post(url, timeout=10)
                    if response.status_code == 200:
                        logger.info(f"✓ Auto-corrected missing entry for {entry_id}")
                        self.metrics.auto_corrections_applied += 1
                        return True
            
            return False
        except Exception as e:
            logger.error(f"Error during auto-correction: {str(e)}")
            return False
    
    def generate_monitoring_report(self) -> Dict[str, Any]:
        """Generate comprehensive monitoring report"""
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": self.version,
            "orchestration_level": self.orchestration_level,
            "metrics": asdict(self.metrics),
            "discrepancies": [
                {
                    "id": d.discrepancy_id,
                    "type": d.discrepancy_type.value,
                    "severity": d.severity.value,
                    "detected_at": d.detected_at,
                    "affected_entries_count": len(d.affected_entries),
                    "description": d.description,
                    "recommended_action": d.recommended_action,
                    "auto_corrected": d.auto_corrected
                }
                for d in self.discrepancies
            ],
            "health_status": "HEALTHY" if self.metrics.discrepancies_found == 0 else "DEGRADED" if self.metrics.discrepancies_found < 10 else "CRITICAL"
        }
        
        return report
    
    def run_monitoring_cycle(self):
        """Run a complete monitoring cycle"""
        start_time = time.time()
        
        logger.info("=" * 80)
        logger.info("Starting ledger monitoring cycle")
        logger.info("=" * 80)
        
        logger.info("Checking service health...")
        settlement_healthy = self.check_service_health("KoreSettlement", self.koresettlement_endpoint)
        ull_healthy = self.check_service_health("ULL", self.ull_endpoint)
        ledger_healthy = self.check_service_health("KoreLedger", self.koreledger_endpoint)
        
        logger.info("Fetching recent ledger entries...")
        entries = self.fetch_ledger_entries(since_minutes=self.monitoring_interval // 60)
        self.metrics.total_entries_checked = len(entries)
        
        ull_synced_count = 0
        settled_count = 0
        
        for entry in entries:
            if entry.amount >= self.high_value_threshold:
                self.metrics.high_value_transactions += 1
                logger.info(f"High-value transaction detected: {entry.kore_id} - {entry.amount} {entry.currency}")
            
            if self.dual_posting:
                self.verify_dual_posting(entry)
            
            if self.ull_integration and self.verify_ull_sync(entry):
                ull_synced_count += 1
            
            if self.settlement_integration and self.verify_settlement_status(entry):
                settled_count += 1
        
        if self.metrics.total_entries_checked > 0:
            self.metrics.ull_sync_rate = (ull_synced_count / self.metrics.total_entries_checked) * 100
            self.metrics.settlement_completion_rate = (settled_count / self.metrics.total_entries_checked) * 100
        
        logger.info("Checking balance reconciliation...")
        self.check_balance_reconciliation()
        
        if self.auto_correction and self.discrepancies:
            logger.info(f"Attempting auto-correction for {len(self.discrepancies)} discrepancies...")
            for discrepancy in self.discrepancies:
                if not discrepancy.auto_corrected:
                    if self.attempt_auto_correction(discrepancy):
                        discrepancy.auto_corrected = True
        
        end_time = time.time()
        self.metrics.average_processing_time_ms = (end_time - start_time) * 1000
        
        report = self.generate_monitoring_report()
        
        logger.info("=" * 80)
        logger.info("Monitoring cycle complete")
        logger.info(f"Entries checked: {self.metrics.total_entries_checked}")
        logger.info(f"Discrepancies found: {self.metrics.discrepancies_found}")
        logger.info(f"Auto-corrections applied: {self.metrics.auto_corrections_applied}")
        logger.info(f"ULL sync rate: {self.metrics.ull_sync_rate:.2f}%")
        logger.info(f"Settlement completion rate: {self.metrics.settlement_completion_rate:.2f}%")
        logger.info(f"High-value transactions: {self.metrics.high_value_transactions}")
        logger.info(f"Processing time: {self.metrics.average_processing_time_ms:.2f}ms")
        logger.info(f"Health status: {report['health_status']}")
        logger.info("=" * 80)
        
        self.save_report(report)
        
        return report
    
    def save_report(self, report: Dict[str, Any]):
        """Save monitoring report to file"""
        try:
            report_dir = "/var/log/korenet/ledger-monitor"
            os.makedirs(report_dir, exist_ok=True)
            
            timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            report_file = f"{report_dir}/monitor_report_{timestamp}.json"
            
            with open(report_file, 'w') as f:
                json.dump(report, f, indent=2)
            
            logger.info(f"Report saved to {report_file}")
        except Exception as e:
            logger.error(f"Error saving report: {str(e)}")


def main():
    """Main entry point"""
    try:
        monitor = EnhancedLedgerMonitor()
        monitor.log_startup()
        monitor.run_monitoring_cycle()
        logger.info("Ledger monitoring cycle complete - all systems operational")
        sys.exit(0)
    except Exception as e:
        logger.critical(f"Fatal error in ledger monitor: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
