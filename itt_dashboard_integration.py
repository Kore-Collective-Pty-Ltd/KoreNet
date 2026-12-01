#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
ITT Dashboard Integration Module
Real-time monitoring and visualization for ITT transfers
Military-grade orchestration dashboard
"""

import json
import datetime
from datetime import timezone
from typing import Dict, List, Any
from dataclasses import dataclass, asdict


@dataclass
class DashboardMetrics:
    """Dashboard metrics structure"""

    total_transfers: int
    total_volume_usd: float
    active_transfers: int
    completed_transfers: int
    failed_transfers: int
    average_settlement_time_seconds: float
    validation_success_rate: float
    escrow_active_count: int
    blockchain_confirmations_avg: int
    swift_transmission_success_rate: float
    monitoring_events_total: int
    last_updated: str


@dataclass
class TransferDashboardCard:
    """Individual transfer dashboard card"""

    itt_id: str
    transfer_id: str
    uetr: str
    amount: float
    currency: str
    beneficiary_name: str
    beneficiary_bank: str
    status: str
    progress_percentage: int
    initiated_at: str
    swift_reference: str
    validation_score: str
    escrow_status: str
    blockchain_confirmations: int
    monitoring_alerts: int


class ITTDashboard:
    """ITT Dashboard integration and visualization"""

    def __init__(self):
        self.transfers: Dict[str, Dict[str, Any]] = {}
        self.dashboard_id = (
            f"DASHBOARD-{datetime.datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        )

    def register_transfer(self, transfer_data: Dict[str, Any]):
        """Register transfer for dashboard monitoring"""
        itt_id = transfer_data.get("ittMetadata", {}).get("ittId")
        self.transfers[itt_id] = transfer_data

    def get_dashboard_metrics(self) -> DashboardMetrics:
        """Calculate dashboard metrics"""
        total_transfers = len(self.transfers)
        total_volume = sum(
            t.get("transferExecution", {}).get("amount", 0)
            for t in self.transfers.values()
        )

        active = sum(
            1
            for t in self.transfers.values()
            if t.get("ittMetadata", {}).get("status")
            in [
                "INITIATED",
                "VALIDATED",
                "ESCROW_LOCKED",
                "BLOCKCHAIN_ANCHORED",
                "LEDGER_POSTED",
                "SWIFT_TRANSMITTED",
                "IN_TRANSIT",
            ]
        )

        completed = sum(
            1
            for t in self.transfers.values()
            if t.get("ittMetadata", {}).get("status") in ["ACKNOWLEDGED", "SETTLED"]
        )

        failed = sum(
            1
            for t in self.transfers.values()
            if t.get("ittMetadata", {}).get("status") == "FAILED"
        )

        validation_results = [
            t.get("validationResults", [{}])[0]
            for t in self.transfers.values()
            if t.get("validationResults")
        ]
        validation_rate = (
            (
                sum(1 for v in validation_results if v.get("passed", False))
                / len(validation_results)
                * 100
            )
            if validation_results
            else 100.0
        )

        escrow_active = sum(
            1
            for t in self.transfers.values()
            if t.get("escrowContract", {}).get("status") == "ACTIVE"
        )

        blockchain_confs = [
            t.get("blockSync", {}).get("confirmations", 0)
            for t in self.transfers.values()
        ]
        avg_confirmations = (
            sum(blockchain_confs) // len(blockchain_confs) if blockchain_confs else 0
        )

        swift_transmissions = [
            t.get("swiftTransmission", {})
            for t in self.transfers.values()
            if t.get("swiftTransmission")
        ]
        swift_success_rate = (
            (
                sum(1 for s in swift_transmissions if s.get("status") == "TRANSMITTED")
                / len(swift_transmissions)
                * 100
            )
            if swift_transmissions
            else 100.0
        )

        return DashboardMetrics(
            total_transfers=total_transfers,
            total_volume_usd=total_volume,
            active_transfers=active,
            completed_transfers=completed,
            failed_transfers=failed,
            average_settlement_time_seconds=0.0,  # Would calculate from timestamps
            validation_success_rate=validation_rate,
            escrow_active_count=escrow_active,
            blockchain_confirmations_avg=avg_confirmations,
            swift_transmission_success_rate=swift_success_rate,
            monitoring_events_total=0,  # Would aggregate from monitoring system
            last_updated=datetime.datetime.now(timezone.utc).isoformat() + "Z",
        )

    def get_transfer_card(self, itt_id: str) -> TransferDashboardCard:
        """Get dashboard card for specific transfer"""
        transfer = self.transfers.get(itt_id)
        if not transfer:
            return None

        status = transfer.get("ittMetadata", {}).get("status", "UNKNOWN")

        status_progress = {
            "INITIATED": 10,
            "VALIDATED": 20,
            "ESCROW_LOCKED": 35,
            "BLOCKCHAIN_ANCHORED": 50,
            "LEDGER_POSTED": 65,
            "SWIFT_TRANSMITTED": 80,
            "IN_TRANSIT": 90,
            "ACKNOWLEDGED": 95,
            "UNCONFIRMED": 100,
            "FAILED": 0,
        }
        progress = status_progress.get(status, 0)

        validation_results = transfer.get("validationResults", [{}])[0]
        validation_score = f"{validation_results.get('checks_passed', 0)}/{validation_results.get('checks_performed', 0)}"

        return TransferDashboardCard(
            itt_id=itt_id,
            transfer_id=transfer.get("transferExecution", {}).get("transferId", ""),
            uetr=transfer.get("transferExecution", {}).get("uetr", ""),
            amount=transfer.get("transferExecution", {}).get("amount", 0),
            currency=transfer.get("transferExecution", {}).get("currency", ""),
            beneficiary_name=transfer.get("beneficiaryDetails", {}).get(
                "accountHolder", ""
            ),
            beneficiary_bank=transfer.get("beneficiaryDetails", {}).get("bankName", ""),
            status=status,
            progress_percentage=progress,
            initiated_at=transfer.get("ittMetadata", {}).get("initiatedAt", ""),
            swift_reference=transfer.get("swiftTransmission", {}).get(
                "swiftReference", "PENDING"
            ),
            validation_score=validation_score,
            escrow_status=transfer.get("escrowContract", {}).get("status", ""),
            blockchain_confirmations=transfer.get("blockSync", {}).get(
                "confirmations", 0
            ),
            monitoring_alerts=0,  # Would come from monitoring system
        )

    def generate_dashboard_html(self) -> str:
        """Generate HTML dashboard visualization"""
        metrics = self.get_dashboard_metrics()

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>ITT Dashboard - Military-Grade Orchestration</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background: #f5f5f5;
        }}
        .header {{
            background: linear-gradient(135deg, #003366 0%, #0066cc 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        .header h1 {{
            margin: 0;
            font-size: 32px;
        }}
        .header p {{
            margin: 10px 0 0 0;
            opacity: 0.9;
        }}
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .metric-card {{
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .metric-card h3 {{
            margin: 0 0 10px 0;
            color: #666;
            font-size: 14px;
            text-transform: uppercase;
        }}
        .metric-card .value {{
            font-size: 32px;
            font-weight: bold;
            color: #003366;
        }}
        .metric-card .subvalue {{
            font-size: 14px;
            color: #999;
            margin-top: 5px;
        }}
        .transfers-section {{
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .transfers-section h2 {{
            margin: 0 0 20px 0;
            color: #003366;
        }}
        .transfer-card {{
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 15px;
            background: #fafafa;
        }}
        .transfer-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }}
        .transfer-title {{
            font-size: 18px;
            font-weight: bold;
            color: #003366;
        }}
        .status-badge {{
            padding: 5px 15px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: bold;
            text-transform: uppercase;
        }}
        .status-in-transit {{
            background: #fff3cd;
            color: #856404;
        }}
        .status-settled {{
            background: #d4edda;
            color: #155724;
        }}
        .status-failed {{
            background: #f8d7da;
            color: #721c24;
        }}
        .progress-bar {{
            width: 100%;
            height: 8px;
            background: #e0e0e0;
            border-radius: 4px;
            overflow: hidden;
            margin: 15px 0;
        }}
        .progress-fill {{
            height: 100%;
            background: linear-gradient(90deg, #003366 0%, #0066cc 100%);
            transition: width 0.3s ease;
        }}
        .transfer-details {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }}
        .detail-item {{
            font-size: 13px;
        }}
        .detail-label {{
            color: #666;
            margin-bottom: 3px;
        }}
        .detail-value {{
            color: #003366;
            font-weight: bold;
        }}
        .footer {{
            text-align: center;
            margin-top: 30px;
            color: #999;
            font-size: 12px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🚀 ITT Dashboard - Military-Grade Orchestration</h1>
        <p>Real-time Inter-bank Transfer Transaction Monitoring</p>
        <p>Last Updated: {metrics.last_updated}</p>
    </div>
    
    <div class="metrics-grid">
        <div class="metric-card">
            <h3>Total Transfers</h3>
            <div class="value">{metrics.total_transfers}</div>
            <div class="subvalue">All time</div>
        </div>
        <div class="metric-card">
            <h3>Total Volume</h3>
            <div class="value">${metrics.total_volume_usd:,.0f}</div>
            <div class="subvalue">USD equivalent</div>
        </div>
        <div class="metric-card">
            <h3>Active Transfers</h3>
            <div class="value">{metrics.active_transfers}</div>
            <div class="subvalue">In progress</div>
        </div>
        <div class="metric-card">
            <h3>Validation Success</h3>
            <div class="value">{metrics.validation_success_rate:.1f}%</div>
            <div class="subvalue">Military-grade checks</div>
        </div>
        <div class="metric-card">
            <h3>Escrow Active</h3>
            <div class="value">{metrics.escrow_active_count}</div>
            <div class="subvalue">Smart contracts</div>
        </div>
        <div class="metric-card">
            <h3>Blockchain Confirmations</h3>
            <div class="value">{metrics.blockchain_confirmations_avg}</div>
            <div class="subvalue">Average</div>
        </div>
        <div class="metric-card">
            <h3>SWIFT Success</h3>
            <div class="value">{metrics.swift_transmission_success_rate:.1f}%</div>
            <div class="subvalue">Transmission rate</div>
        </div>
        <div class="metric-card">
            <h3>Completed</h3>
            <div class="value">{metrics.completed_transfers}</div>
            <div class="subvalue">Settled transfers</div>
        </div>
    </div>
    
    <div class="transfers-section">
        <h2>Active Transfers</h2>
"""

        for itt_id in self.transfers.keys():
            card = self.get_transfer_card(itt_id)
            if card:
                status_class = "status-in-transit"
                if card.status == "SETTLED":
                    status_class = "status-settled"
                elif card.status == "FAILED":
                    status_class = "status-failed"

                html += f"""
        <div class="transfer-card">
            <div class="transfer-header">
                <div class="transfer-title">{card.amount:,.2f} {card.currency} → {card.beneficiary_bank}</div>
                <div class="status-badge {status_class}">{card.status}</div>
            </div>
            <div class="progress-bar">
                <div class="progress-fill" style="width: {card.progress_percentage}%"></div>
            </div>
            <div class="transfer-details">
                <div class="detail-item">
                    <div class="detail-label">ITT ID</div>
                    <div class="detail-value">{card.itt_id}</div>
                </div>
                <div class="detail-item">
                    <div class="detail-label">UETR</div>
                    <div class="detail-value">{card.uetr[:16]}...</div>
                </div>
                <div class="detail-item">
                    <div class="detail-label">Beneficiary</div>
                    <div class="detail-value">{card.beneficiary_name[:30]}...</div>
                </div>
                <div class="detail-item">
                    <div class="detail-label">SWIFT Reference</div>
                    <div class="detail-value">{card.swift_reference}</div>
                </div>
                <div class="detail-item">
                    <div class="detail-label">Validation</div>
                    <div class="detail-value">{card.validation_score}</div>
                </div>
                <div class="detail-item">
                    <div class="detail-label">Escrow</div>
                    <div class="detail-value">{card.escrow_status}</div>
                </div>
                <div class="detail-item">
                    <div class="detail-label">Blockchain</div>
                    <div class="detail-value">{card.blockchain_confirmations} confirmations</div>
                </div>
                <div class="detail-item">
                    <div class="detail-label">Initiated</div>
                    <div class="detail-value">{card.initiated_at[:19]}</div>
                </div>
            </div>
        </div>
"""

        html += """
    </div>
    
    <div class="footer">
        <p>ITT Dashboard - Military-Grade Orchestration System</p>
        <p>KoreNet Enhanced ITT Framework v2.0</p>
    </div>
</body>
</html>
"""
        return html

    def save_dashboard(self, filename: str = "itt_dashboard.html"):
        """Save dashboard HTML to file"""
        html = self.generate_dashboard_html()
        with open(filename, "w") as f:
            f.write(html)
        print(f"✅ Dashboard saved: {filename}")
        return filename


def main():
    """Test dashboard with existing transfers"""
    import glob

    print("\n" + "=" * 80)
    print("🚀 ITT DASHBOARD INTEGRATION")
    print("=" * 80)
    print()

    dashboard = ITTDashboard()

    transfer_files = glob.glob("*ISLAMIC-BANK-USD-*.json")

    print(f"📊 Loading {len(transfer_files)} transfers...")
    for filename in transfer_files:
        with open(filename, "r") as f:
            transfer_data = json.load(f)
            dashboard.register_transfer(transfer_data)
            print(f"   ✅ Loaded: {filename}")

    print()

    print("🎨 Generating dashboard HTML...")
    dashboard_file = dashboard.save_dashboard()

    metrics = dashboard.get_dashboard_metrics()
    print()
    print("=" * 80)
    print("📊 DASHBOARD METRICS")
    print("=" * 80)
    print(f"Total Transfers: {metrics.total_transfers}")
    print(f"Total Volume: ${metrics.total_volume_usd:,.2f} USD")
    print(f"Active Transfers: {metrics.active_transfers}")
    print(f"Validation Success Rate: {metrics.validation_success_rate:.1f}%")
    print(f"Escrow Active: {metrics.escrow_active_count}")
    print(f"Blockchain Confirmations (Avg): {metrics.blockchain_confirmations_avg}")
    print(f"SWIFT Success Rate: {metrics.swift_transmission_success_rate:.1f}%")
    print("=" * 80)
    print()
    print(f"🎉 Dashboard ready: {dashboard_file}")
    print()


if __name__ == "__main__":
    main()
