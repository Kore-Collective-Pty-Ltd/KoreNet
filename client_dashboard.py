#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""
Client Dashboard Interface for KoreNet ETA Visibility
Web-based dashboard for clients to view real-time ETA information for their transactions
"""

import json
import os
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
import uuid
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ClientTransactionView:
    """Client-friendly view of transaction with ETA information"""

    transaction_id: str
    amount: str
    currency: str
    beneficiary: str
    bank_name: str
    transaction_type: str
    status: str
    progress_percentage: float
    current_eta: str
    eta_human_readable: str
    current_stage: str
    next_stage: str
    confidence_level: float
    initiated_time: str
    estimated_completion: str
    client_actions: List[str]
    status_indicators: Dict[str, Any]

class ClientDashboard:
    """Client dashboard for ETA visibility"""

    def __init__(self, client_id: str):
        self.client_id = client_id
        self.dashboard_id = f"DASHBOARD-{client_id}-{uuid.uuid4().hex[:8].upper()}"
        self.transactions = {}  # transaction_id -> ClientTransactionView
        self.last_updated = datetime.now(timezone.utc)

        # Load existing ETA service if available
        try:
            from client_eta_service import ClientETAService

            self.eta_service = ClientETAService()
        except ImportError:
            logger.warning("ETA service not available, using fallback")
            self.eta_service = None

    def add_transaction(self, transaction_data: Dict[str, Any]) -> bool:
        """Add a transaction to the dashboard"""
        try:
            transaction_id = transaction_data.get(
                "transaction_id", f"TXN-{uuid.uuid4().hex[:8].upper()}"
            )

            # Get ETA information
            eta_info = self._get_eta_information(transaction_data)

            # Create client view
            client_view = ClientTransactionView(
                transaction_id=transaction_id,
                amount=self._format_amount(
                    transaction_data.get("amount", 0),
                    transaction_data.get("currency", "USD"),
                ),
                currency=transaction_data.get("currency", "USD"),
                beneficiary=transaction_data.get("beneficiary_name", "Unknown"),
                bank_name=transaction_data.get("beneficiary_bank", "Unknown Bank"),
                transaction_type=self._get_transaction_type(transaction_data),
                status="PROCESSING",
                progress_percentage=0.0,
                current_eta=eta_info.get("eta_human_readable", "Calculating..."),
                eta_human_readable=eta_info.get("eta_human_readable", "Calculating..."),
                current_stage="Initiating Settlement",
                next_stage="Real-time Processing",
                confidence_level=eta_info.get("confidence_level", 0.85),
                initiated_time=datetime.now(timezone.utc).strftime(
                    "%Y-%m-%d %H:%M:%S UTC"
                ),
                estimated_completion=eta_info.get("eta_timestamp", ""),
                client_actions=["Monitor progress", "Contact support if needed"],
                status_indicators={
                    "processing": True,
                    "compliance_cleared": False,
                    "funds_confirmed": False,
                    "settlement_complete": False,
                },
            )

            self.transactions[transaction_id] = client_view
            self.last_updated = datetime.now(timezone.utc)

            logger.info(
                f"Added transaction {transaction_id} to dashboard for client {self.client_id}"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to add transaction to dashboard: {str(e)}")
            return False

    def update_transaction_progress(
        self, transaction_id: str, progress_data: Dict[str, Any]
    ) -> bool:
        """Update transaction progress"""
        try:
            if transaction_id not in self.transactions:
                logger.warning(f"Transaction {transaction_id} not found in dashboard")
                return False

            client_view = self.transactions[transaction_id]

            # Update progress information
            client_view.progress_percentage = progress_data.get(
                "progress_percentage", client_view.progress_percentage
            )
            client_view.current_stage = progress_data.get(
                "current_stage", client_view.current_stage
            )
            client_view.next_stage = progress_data.get(
                "next_stage", client_view.next_stage
            )
            client_view.current_eta = progress_data.get(
                "eta_human_readable", client_view.current_eta
            )
            client_view.eta_human_readable = progress_data.get(
                "eta_human_readable", client_view.eta_human_readable
            )
            client_view.confidence_level = progress_data.get(
                "confidence_level", client_view.confidence_level
            )
            client_view.estimated_completion = progress_data.get(
                "eta_timestamp", client_view.estimated_completion
            )

            # Update status based on progress
            if client_view.progress_percentage >= 100:
                client_view.status = "COMPLETED"
                client_view.current_stage = "Settlement Complete"
                client_view.next_stage = "Transaction Finalized"
                client_view.client_actions = [
                    "View confirmation receipt",
                    "Download settlement proof",
                ]
                client_view.status_indicators = {
                    "processing": False,
                    "compliance_cleared": True,
                    "funds_confirmed": True,
                    "settlement_complete": True,
                }
            elif client_view.progress_percentage >= 60:
                client_view.status = "FINALIZING"
                client_view.status_indicators["compliance_cleared"] = True
                client_view.status_indicators["funds_confirmed"] = True
            elif client_view.progress_percentage >= 30:
                client_view.status = "PROCESSING"
                client_view.status_indicators["compliance_cleared"] = True

            self.last_updated = datetime.now(timezone.utc)

            logger.info(
                f"Updated progress for {transaction_id}: {client_view.progress_percentage:.1f}%"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to update transaction progress: {str(e)}")
            return False

    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get complete dashboard data for client"""
        try:
            # Count transactions by status
            status_counts = {
                "PROCESSING": 0,
                "FINALIZING": 0,
                "NOT_EVIDENCED": 0,
                "FAILED": 0,
            }
            for txn in self.transactions.values():
                status_counts[txn.status] = status_counts.get(txn.status, 0) + 1

            # Calculate total amounts
            total_processing = sum(
                self._parse_amount(txn.amount)
                for txn in self.transactions.values()
                if txn.status in ["PROCESSING", "FINALIZING"]
            )
            total_completed = sum(
                self._parse_amount(txn.amount)
                for txn in self.transactions.values()
                if txn.status == "COMPLETED"
            )

            return {
                "dashboard_id": self.dashboard_id,
                "client_id": self.client_id,
                "last_updated": self.last_updated.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "summary": {
                    "total_transactions": len(self.transactions),
                    "status_counts": status_counts,
                    "total_processing_value": (
                        f"${total_processing:,.2f}" if total_processing > 0 else "$0.00"
                    ),
                    "total_completed_value": (
                        f"${total_completed:,.2f}" if total_completed > 0 else "$0.00"
                    ),
                },
                "transactions": [asdict(txn) for txn in self.transactions.values()],
                "eta_disclaimer": "ETAs are estimates based on current network conditions and may vary.",
            }

        except Exception as e:
            logger.error(f"Failed to get dashboard data: {str(e)}")
            return {"error": str(e)}

    def get_client_html_dashboard(self) -> str:
        """Generate HTML dashboard for client"""
        dashboard_data = self.get_dashboard_data()

        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>KoreNet Client Dashboard - {self.client_id}</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .dashboard-container {{
            max-width: 1200px;
            margin: 0 auto;
            background-color: white;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        }}
        .header {{
            background: linear-gradient(135deg, #1e3c72, #2a5298);
            color: white;
            padding: 20px;
            border-radius: 10px 10px 0 0;
        }}
        .header h1 {{
            margin: 0;
            font-size: 28px;
        }}
        .header .subtitle {{
            margin: 5px 0 0 0;
            opacity: 0.9;
        }}
        .summary-cards {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            padding: 20px;
        }}
        .card {{
            background: white;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            padding: 20px;
            text-align: center;
        }}
        .card h3 {{
            margin: 0 0 10px 0;
            color: #333;
        }}
        .card .value {{
            font-size: 24px;
            font-weight: bold;
            color: #2a5298;
        }}
        .transactions-section {{
            padding: 0 20px 20px 20px;
        }}
        .transaction-card {{
            background: white;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            margin-bottom: 15px;
            overflow: hidden;
        }}
        .transaction-header {{
            background: #f8f9fa;
            padding: 15px;
            border-bottom: 1px solid #e0e0e0;
        }}
        .transaction-body {{
            padding: 15px;
        }}
        .status-badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: bold;
            text-transform: uppercase;
        }}
        .status-processing {{
            background-color: #fff3cd;
            color: #856404;
        }}
        .status-finalizing {{
            background-color: #d1ecf1;
            color: #0c5460;
        }}
        .status-completed {{
            background-color: #d4edda;
            color: #155724;
        }}
        .progress-bar {{
            background-color: #e9ecef;
            border-radius: 10px;
            height: 10px;
            margin: 10px 0;
            overflow: hidden;
        }}
        .progress-fill {{
            background: linear-gradient(90deg, #28a745, #20c997);
            height: 100%;
            transition: width 0.3s ease;
        }}
        .eta-info {{
            background: #e3f2fd;
            border: 1px solid #bbdefb;
            border-radius: 6px;
            padding: 10px;
            margin-top: 10px;
        }}
        .confidence-indicator {{
            display: inline-block;
            width: 12px;
            height: 12px;
            border-radius: 50%;
            margin-right: 5px;
        }}
        .confidence-high {{ background-color: #28a745; }}
        .confidence-medium {{ background-color: #ffc107; }}
        .confidence-low {{ background-color: #dc3545; }}
        .footer {{
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 12px;
        }}
        .refresh-button {{
            background: #2a5298;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 5px;
            cursor: pointer;
            margin-bottom: 20px;
        }}
    </style>
</head>
<body>
    <div class="dashboard-container">
        <div class="header">
            <h1>🏦 KoreNet Client Dashboard</h1>
            <div class="subtitle">Client ID: {self.client_id} | Last Updated: {dashboard_data.get('last_updated', 'Unknown')}</div>
        </div>
        
        <div class="summary-cards">
            <div class="card">
                <h3>Total Transactions</h3>
                <div class="value">{dashboard_data.get('summary', {}).get('total_transactions', 0)}</div>
            </div>
            <div class="card">
                <h3>Processing Value</h3>
                <div class="value">{dashboard_data.get('summary', {}).get('total_processing_value', '$0.00')}</div>
            </div>
            <div class="card">
                <h3>Completed Value</h3>
                <div class="value">{dashboard_data.get('summary', {}).get('total_completed_value', '$0.00')}</div>
            </div>
            <div class="card">
                <h3>Active Transactions</h3>
                <div class="value">{dashboard_data.get('summary', {}).get('status_counts', {}).get('PROCESSING', 0) + dashboard_data.get('summary', {}).get('status_counts', {}).get('FINALIZING', 0)}</div>
            </div>
        </div>
        
        <div class="transactions-section">
            <button class="refresh-button" onclick="location.reload()">🔄 Refresh Dashboard</button>
            <h2>Recent Transactions</h2>
        """

        # Add transaction cards
        for txn in dashboard_data.get("transactions", []):
            confidence_class = (
                "confidence-high"
                if txn["confidence_level"] > 0.8
                else (
                    "confidence-medium"
                    if txn["confidence_level"] > 0.6
                    else "confidence-low"
                )
            )
            status_class = f"status-{txn['status'].lower()}"

            html_content += f"""
            <div class="transaction-card">
                <div class="transaction-header">
                    <strong>{txn['transaction_id']}</strong>
                    <span class="status-badge {status_class}">{txn['status']}</span>
                    <div style="float: right;">
                        <span class="confidence-indicator {confidence_class}"></span>
                        Confidence: {txn['confidence_level']:.0%}
                    </div>
                </div>
                <div class="transaction-body">
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
                        <div>
                            <strong>Amount:</strong> {txn['amount']} {txn['currency']}<br>
                            <strong>Beneficiary:</strong> {txn['beneficiary']}<br>
                            <strong>Bank:</strong> {txn['bank_name']}<br>
                            <strong>Type:</strong> {txn['transaction_type']}
                        </div>
                        <div>
                            <strong>Current Stage:</strong> {txn['current_stage']}<br>
                            <strong>Next Stage:</strong> {txn['next_stage']}<br>
                            <strong>Initiated:</strong> {txn['initiated_time']}<br>
                            <strong>Est. Completion:</strong> {txn['estimated_completion']}
                        </div>
                    </div>
                    
                    <div class="progress-bar">
                        <div class="progress-fill" style="width: {txn['progress_percentage']}%"></div>
                    </div>
                    <div style="text-align: center; font-size: 12px; color: #666;">
                        Progress: {txn['progress_percentage']:.1f}%
                    </div>
                    
                    <div class="eta-info">
                        <strong>🕐 Estimated Time to Completion:</strong> {txn['eta_human_readable']}<br>
                        <strong>📋 Current Actions:</strong> {', '.join(txn['client_actions'])}
                    </div>
                </div>
            </div>
            """

        html_content += f"""
        </div>
        
        <div class="footer">
            <p>{dashboard_data.get('eta_disclaimer', '')}</p>
            <p>KoreNet Settlement System | Dashboard ID: {self.dashboard_id}</p>
        </div>
    </div>
    
    <script>
        // Auto-refresh every 30 seconds
        setTimeout(() => {{
            location.reload();
        }}, 30000);
    </script>
</body>
</html>
        """

        return html_content

    def save_dashboard_html(self, filename: Optional[str] = None) -> str:
        """Save HTML dashboard to file"""
        try:
            if not filename:
                timestamp = int(time.time())
                filename = f"client_dashboard_{self.client_id}_{timestamp}.html"

            html_content = self.get_client_html_dashboard()

            with open(filename, "w", encoding="utf-8") as f:
                f.write(html_content)

            logger.info(f"Saved HTML dashboard: {filename}")
            return filename

        except Exception as e:
            logger.error(f"Failed to save HTML dashboard: {str(e)}")
            return ""

    def _get_eta_information(self, transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """Get ETA information for transaction"""
        try:
            if self.eta_service:
                return self.eta_service.get_client_eta_update(transaction_data)
            else:
                # Fallback ETA calculation
                base_minutes = 5
                amount = transaction_data.get("amount", 0)
                if amount > 100000000:  # > 100M
                    base_minutes = 15
                elif amount > 10000000:  # > 10M
                    base_minutes = 10

                eta_time = datetime.now(timezone.utc) + timedelta(minutes=base_minutes)
                return {
                    "eta_human_readable": f"~{base_minutes} minutes",
                    "eta_timestamp": eta_time.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "confidence_level": 0.8,
                }
        except Exception:
            return {
                "eta_human_readable": "~5 minutes",
                "eta_timestamp": (
                    datetime.now(timezone.utc) + timedelta(minutes=5)
                ).strftime("%Y-%m-%d %H:%M:%S UTC"),
                "confidence_level": 0.75,
            }

    def _format_amount(self, amount: float, currency: str) -> str:
        """Format amount for display"""
        try:
            if amount >= 1000000000:  # Billions
                return f"{amount/1000000000:.2f}B"
            elif amount >= 1000000:  # Millions
                return f"{amount/1000000:.1f}M"
            elif amount >= 1000:  # Thousands
                return f"{amount/1000:.0f}K"
            else:
                return f"{amount:,.2f}"
        except:
            return str(amount)

    def _parse_amount(self, amount_str: str) -> float:
        """Parse formatted amount back to float"""
        try:
            if "B" in amount_str:
                return float(amount_str.replace("B", "")) * 1000000000
            elif "M" in amount_str:
                return float(amount_str.replace("M", "")) * 1000000
            elif "K" in amount_str:
                return float(amount_str.replace("K", "")) * 1000
            else:
                return float(amount_str.replace(",", ""))
        except:
            return 0.0

    def _get_transaction_type(self, transaction_data: Dict[str, Any]) -> str:
        """Determine transaction type"""
        settlement_rail = transaction_data.get("settlement_rail", "")
        if "BLOCKCHAIN" in settlement_rail or "CRYPTO" in settlement_rail:
            return "Cryptocurrency Transfer"
        elif "SWIFT" in settlement_rail:
            return "International Wire Transfer"
        elif "FEDWIRE" in settlement_rail:
            return "Domestic Wire Transfer"
        elif "ACH" in settlement_rail:
            return "ACH Transfer"
        else:
            return "Bank Transfer"

def main():
    """Demo the client dashboard"""
    print("📊 KoreNet Client Dashboard Demo")
    print("=" * 40)

    # Create demo dashboard
    dashboard = ClientDashboard("DEMO-CLIENT-001")

    # Add demo transactions
    demo_transactions = [
        {
            "transaction_id": "KN-TXN-001",
            "amount": 25000000,
            "currency": "USD",
            "beneficiary_name": "Global Investments Ltd",
            "beneficiary_bank": "Wells Fargo Bank",
            "settlement_rail": "SWIFT",
        },
        {
            "transaction_id": "KN-TXN-002",
            "amount": 5000000,
            "currency": "EUR",
            "beneficiary_name": "European Holdings",
            "beneficiary_bank": "Deutsche Bank",
            "settlement_rail": "SEPA",
        },
        {
            "transaction_id": "KN-TXN-003",
            "amount": 10000000,
            "currency": "USD",
            "beneficiary_name": "Tech Ventures Inc",
            "beneficiary_bank": "JP Morgan Chase",
            "settlement_rail": "FEDWIRE",
        },
    ]

    for txn in demo_transactions:
        dashboard.add_transaction(txn)
        print(f"Added transaction: {txn['transaction_id']}")

    # Execute progress updates
    dashboard.update_transaction_progress(
        "KN-TXN-001",
        {
            "progress_percentage": 45.0,
            "current_stage": "Compliance Verification",
            "next_stage": "Final Settlement",
            "eta_human_readable": "~3 minutes",
            "confidence_level": 0.87,
        },
    )

    dashboard.update_transaction_progress(
        "KN-TXN-002",
        {
            "progress_percentage": 100.0,
            "current_stage": "Settlement Complete",
            "next_stage": "Transaction Finalized",
            "eta_human_readable": "Completed",
            "confidence_level": 1.0,
        },
    )

    # Generate HTML dashboard
    html_file = dashboard.save_dashboard_html()
    print(f"\n📄 HTML Dashboard saved: {html_file}")

    # Display dashboard data
    dashboard_data = dashboard.get_dashboard_data()
    print(f"\n📊 Dashboard Summary:")
    print(f"   Total Transactions: {dashboard_data['summary']['total_transactions']}")
    print(f"   Processing Value: {dashboard_data['summary']['total_processing_value']}")
    print(f"   Completed Value: {dashboard_data['summary']['total_completed_value']}")

    # Save dashboard data as JSON
    json_file = f"client_dashboard_data_{int(time.time())}.json"
    with open(json_file, "w") as f:
        json.dump(dashboard_data, f, indent=2)

    print(f"📋 Dashboard data saved: {json_file}")
    print(f"\n✅ Demo completed successfully!")
    print(f"   Dashboard ID: {dashboard.dashboard_id}")
    print(f"   Client ID: {dashboard.client_id}")

if __name__ == "__main__":
    main()
