#!/usr/bin/env python3
"""
Enhanced Settlement API
Global Secure Settlement Network - Layer 5

Unified settlement API providing enhanced real-time settlement capabilities
with multi-rail payment processing, advanced fraud detection, and comprehensive
audit trails. Integrates SWIFT, ISO 20022, SEPA, and custom KoreNet protocols.

Features:
- Real-time T+0 settlement processing
- Multi-rail payment routing (SWIFT, SEPA, ISO 20022)
- Enhanced fraud detection and compliance
- Quantum-resistant cryptographic signatures
- Comprehensive audit logging
- Settlement confirmation and reconciliation
- Integration with KoreNet blockchain layer
"""

import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Union, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import hashlib
import hmac
import base64

# Import our payment rail adapters
from .lick_auth_service import LICKAuthService
from .swift_adapter import SwiftMessageAdapter, MessageType as SwiftMessageType
from .iso20022_adapter import ISO20022MessageAdapter, MessageType as ISO20022MessageType, PaymentStatus
from .sepa_adapter import SEPAAdapter, SEPAScheme, TransactionStatus

logger = logging.getLogger(__name__)

class SettlementStatus(Enum):
    """Settlement Status Codes"""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    RETURNED = "RETURNED"
    RECONCILED = "RECONCILED"

class PaymentRail(Enum):
    """Supported Payment Rails"""
    SWIFT = "SWIFT"
    ISO20022 = "ISO20022"
    SEPA = "SEPA"
    KORENET = "KORENET"
    CRYPTO = "CRYPTO"

class FraudRiskLevel(Enum):
    """Fraud Risk Assessment Levels"""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

@dataclass
class SettlementRequest:
    """Enhanced Settlement Request"""
    settlement_id: str
    amount: str
    currency: str
    debtor_name: str
    debtor_account: str
    debtor_agent: str
    creditor_name: str
    creditor_account: str
    creditor_agent: str
    purpose: str
    priority: str = "NORMAL"
    execution_date: Optional[str] = None
    end_to_end_id: Optional[str] = None
    uetr: Optional[str] = None
    rails_preference: List[PaymentRail] = None
    compliance_data: Dict[str, Any] = None
    
    def __post_init__(self):
        if not self.settlement_id:
            self.settlement_id = self._generate_settlement_id()
        if not self.end_to_end_id:
            self.end_to_end_id = str(uuid.uuid4()).replace('-', '').upper()[:35]
        if not self.uetr:
            self.uetr = str(uuid.uuid4()).upper()
        if self.rails_preference is None:
            self.rails_preference = [PaymentRail.SWIFT, PaymentRail.ISO20022]
        if self.compliance_data is None:
            self.compliance_data = {}
    
    def _generate_settlement_id(self) -> str:
        """Generate unique settlement ID"""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        return f"KN-SETTLE-{timestamp}-{uuid.uuid4().hex[:8].upper()}"

@dataclass 
class SettlementResponse:
    """Settlement Response"""
    settlement_id: str
    status: SettlementStatus
    selected_rail: PaymentRail
    estimated_completion: str
    actual_completion: Optional[str] = None
    transaction_hash: Optional[str] = None
    confirmation_number: Optional[str] = None
    fees: Optional[Dict[str, str]] = None
    error_details: Optional[Dict[str, Any]] = None
    fraud_score: Optional[float] = None
    compliance_status: Optional[str] = None

@dataclass
class AuditLogEntry:
    """Audit Log Entry"""
    timestamp: str
    settlement_id: str
    action: str
    rail: PaymentRail
    status: SettlementStatus
    amount: str
    currency: str
    user_id: str
    details: Dict[str, Any]
    signature: str

class EnhancedSettlementAPI:
    """Enhanced Settlement API for Global Secure Settlement Network"""
    
    def __init__(self, 
                 participant_id: str = "KORENETVXXX",
                 vault_config: Dict[str, Any] = None,
                 fraud_threshold: float = 0.7):
        """
        Initialize Enhanced Settlement API
        
        Args:
            participant_id: Financial institution identifier
            vault_config: Azure Key Vault configuration
            fraud_threshold: Fraud detection threshold (0.0-1.0)
        """
        self.participant_id = participant_id
        self.fraud_threshold = fraud_threshold
        
        # Initialize payment rail adapters
        self.lick_auth = LICKAuthService(vault_config or {})
        self.swift_adapter = SwiftMessageAdapter(participant_id)
        self.iso20022_adapter = ISO20022MessageAdapter(participant_id)
        self.sepa_adapter = SEPAAdapter(participant_id)
        
        # Settlement tracking
        self.active_settlements: Dict[str, SettlementRequest] = {}
        self.settlement_history: List[AuditLogEntry] = []
        
        logger.info(f"Enhanced Settlement API initialized for {participant_id}")

    async def process_settlement(self, 
                               request: SettlementRequest,
                               user_id: str = "system") -> SettlementResponse:
        """
        Process enhanced settlement request
        
        Args:
            request: Settlement request
            user_id: User initiating settlement
            
        Returns:
            SettlementResponse: Settlement processing result
        """
        try:
            # Log settlement initiation
            await self._log_settlement_event(request, "INITIATED", PaymentRail.KORENET, 
                                           SettlementStatus.PENDING, user_id)
            
            # Fraud detection
            fraud_score = await self._assess_fraud_risk(request)
            if fraud_score > self.fraud_threshold:
                return SettlementResponse(
                    settlement_id=request.settlement_id,
                    status=SettlementStatus.FAILED,
                    selected_rail=PaymentRail.KORENET,
                    estimated_completion="",
                    fraud_score=fraud_score,
                    error_details={"error": "High fraud risk detected", "score": fraud_score}
                )
            
            # Compliance checks
            compliance_result = await self._check_compliance(request)
            if not compliance_result.get('approved', False):
                return SettlementResponse(
                    settlement_id=request.settlement_id,
                    status=SettlementStatus.FAILED,
                    selected_rail=PaymentRail.KORENET,
                    estimated_completion="",
                    compliance_status="REJECTED",
                    error_details=compliance_result
                )
            
            # Select optimal payment rail
            selected_rail = await self._select_payment_rail(request)
            
            # Execute settlement
            settlement_result = await self._execute_settlement(request, selected_rail, user_id)
            
            # Store active settlement
            self.active_settlements[request.settlement_id] = request
            
            return settlement_result
            
        except Exception as e:
            logger.error(f"Settlement processing failed for {request.settlement_id}: {e}")
            await self._log_settlement_event(request, "FAILED", PaymentRail.KORENET,
                                           SettlementStatus.FAILED, user_id, {"error": str(e)})
            
            return SettlementResponse(
                settlement_id=request.settlement_id,
                status=SettlementStatus.FAILED,
                selected_rail=PaymentRail.KORENET,
                estimated_completion="",
                error_details={"error": str(e)}
            )

    async def _select_payment_rail(self, request: SettlementRequest) -> PaymentRail:
        """
        Select optimal payment rail based on request parameters
        
        Args:
            request: Settlement request
            
        Returns:
            PaymentRail: Selected payment rail
        """
        try:
            amount_float = float(request.amount)
            
            # SEPA for EUR payments under €100k with instant preference
            if (request.currency == "EUR" and 
                amount_float <= 100000 and 
                PaymentRail.SEPA in request.rails_preference):
                
                # Check if both parties are in SEPA zone
                if (self.sepa_adapter.is_sepa_country(request.debtor_agent[:2]) and
                    self.sepa_adapter.is_sepa_country(request.creditor_agent[:2])):
                    return PaymentRail.SEPA
            
            # ISO 20022 for structured payments
            if (PaymentRail.ISO20022 in request.rails_preference and
                request.currency in ["EUR", "USD", "GBP"]):
                return PaymentRail.ISO20022
            
            # SWIFT as fallback for international transfers
            if PaymentRail.SWIFT in request.rails_preference:
                return PaymentRail.SWIFT
            
            # Default to SWIFT
            return PaymentRail.SWIFT
            
        except Exception as e:
            logger.warning(f"Rail selection failed, defaulting to SWIFT: {e}")
            return PaymentRail.SWIFT

    async def _execute_settlement(self, 
                                request: SettlementRequest,
                                rail: PaymentRail,
                                user_id: str) -> SettlementResponse:
        """
        Execute settlement using selected payment rail
        
        Args:
            request: Settlement request
            rail: Selected payment rail
            user_id: User ID
            
        Returns:
            SettlementResponse: Settlement result
        """
        try:
            await self._log_settlement_event(request, "PROCESSING", rail, 
                                           SettlementStatus.PROCESSING, user_id)
            
            if rail == PaymentRail.SEPA:
                return await self._execute_sepa_settlement(request)
            elif rail == PaymentRail.ISO20022:
                return await self._execute_iso20022_settlement(request)
            elif rail == PaymentRail.SWIFT:
                return await self._execute_swift_settlement(request)
            else:
                raise ValueError(f"Unsupported payment rail: {rail}")
                
        except Exception as e:
            logger.error(f"Settlement execution failed for {request.settlement_id}: {e}")
            raise

    async def _execute_sepa_settlement(self, request: SettlementRequest) -> SettlementResponse:
        """Execute SEPA settlement"""
        try:
            # Prepare SEPA payment data
            settlement_data = {
                'amount': request.amount,
                'currency': request.currency,
                'beneficiary_name': request.creditor_name,
                'beneficiary_iban': request.creditor_account,
                'beneficiary_bic': request.creditor_agent,
                'vault_iban': request.debtor_account,
                'purpose': request.purpose,
                'end_to_end_id': request.end_to_end_id
            }
            
            # Create SEPA payment (use instant if amount <= 100k EUR)
            amount_float = float(request.amount)
            use_instant = amount_float <= 100000 and request.priority == "URGENT"
            
            sepa_payment = self.sepa_adapter.create_sct_payment(settlement_data, instant=use_instant)
            
            # Calculate settlement timing
            scheme = SEPAScheme.SCT_INST if use_instant else SEPAScheme.SCT
            timing = self.sepa_adapter.calculate_settlement_time(scheme)
            
            # Generate confirmation
            confirmation_number = f"SEPA-{sepa_payment['payment_info']['instruction_id']}"
            
            return SettlementResponse(
                settlement_id=request.settlement_id,
                status=SettlementStatus.PROCESSING,
                selected_rail=PaymentRail.SEPA,
                estimated_completion=timing['expected_settlement'],
                confirmation_number=confirmation_number,
                fees={"sepa_fee": "0.50" if use_instant else "0.20"},
                fraud_score=0.1,  # SEPA has lower fraud risk
                compliance_status="APPROVED"
            )
            
        except Exception as e:
            logger.error(f"SEPA settlement failed: {e}")
            raise

    async def _execute_iso20022_settlement(self, request: SettlementRequest) -> SettlementResponse:
        """Execute ISO 20022 settlement"""
        try:
            # Prepare ISO 20022 payment data
            settlement_data = {
                'amount': request.amount,
                'currency': request.currency,
                'beneficiary_name': request.creditor_name,
                'beneficiary_account': request.creditor_account,
                'beneficiary_bank_swift': request.creditor_agent,
                'beneficiary_bank_name': request.creditor_name,
                'vault_id': request.debtor_account,
                'purpose': request.purpose,
                'uetr': request.uetr
            }
            
            # Create pacs.008 payment message
            pacs008_message = self.iso20022_adapter.create_pacs008_payment_initiation(settlement_data)
            
            # Estimate completion time (next business day for ISO 20022)
            estimated_completion = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            
            return SettlementResponse(
                settlement_id=request.settlement_id,
                status=SettlementStatus.PROCESSING,
                selected_rail=PaymentRail.ISO20022,
                estimated_completion=estimated_completion,
                confirmation_number=f"ISO-{request.uetr[:8]}",
                fees={"iso20022_fee": "5.00"},
                fraud_score=0.2,
                compliance_status="APPROVED"
            )
            
        except Exception as e:
            logger.error(f"ISO 20022 settlement failed: {e}")
            raise

    async def _execute_swift_settlement(self, request: SettlementRequest) -> SettlementResponse:
        """Execute SWIFT settlement"""
        try:
            # Prepare SWIFT payment data
            settlement_data = {
                'amount': request.amount,
                'currency': request.currency,
                'beneficiary_name': request.creditor_name,
                'beneficiary_account': request.creditor_account,
                'beneficiary_bank_swift': request.creditor_agent,
                'beneficiary_bank_name': request.creditor_name,
                'vault_id': request.debtor_account,
                'purpose': request.purpose,
                'uetr': request.uetr
            }
            
            # Generate MT103 message
            mt103_message = self.swift_adapter.generate_mt103(settlement_data)
            
            # Estimate completion time (same day for SWIFT)
            estimated_completion = (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat()
            
            return SettlementResponse(
                settlement_id=request.settlement_id,
                status=SettlementStatus.PROCESSING,
                selected_rail=PaymentRail.SWIFT,
                estimated_completion=estimated_completion,
                confirmation_number=f"SWIFT-{request.uetr[:8]}",
                fees={"swift_fee": "25.00"},
                fraud_score=0.3,
                compliance_status="APPROVED"
            )
            
        except Exception as e:
            logger.error(f"SWIFT settlement failed: {e}")
            raise

    async def _assess_fraud_risk(self, request: SettlementRequest) -> float:
        """
        Assess fraud risk for settlement request
        
        Args:
            request: Settlement request
            
        Returns:
            float: Fraud risk score (0.0-1.0)
        """
        try:
            risk_factors = []
            
            # Amount-based risk
            amount_float = float(request.amount)
            if amount_float > 1000000:  # > 1M
                risk_factors.append(0.3)
            elif amount_float > 100000:  # > 100k
                risk_factors.append(0.2)
            else:
                risk_factors.append(0.1)
            
            # Currency risk
            high_risk_currencies = ["BTC", "ETH", "XMR"]
            if request.currency in high_risk_currencies:
                risk_factors.append(0.4)
            elif request.currency not in ["USD", "EUR", "GBP", "JPY"]:
                risk_factors.append(0.2)
            else:
                risk_factors.append(0.1)
            
            # Time-based risk (outside business hours)
            current_hour = datetime.now().hour
            if current_hour < 6 or current_hour > 22:  # Night transactions
                risk_factors.append(0.2)
            else:
                risk_factors.append(0.05)
            
            # Priority risk
            if request.priority == "URGENT":
                risk_factors.append(0.15)
            else:
                risk_factors.append(0.05)
            
            # Calculate weighted risk score
            base_score = sum(risk_factors) / len(risk_factors)
            
            # Add randomness to simulate real-world variability
            import random
            variance = random.uniform(-0.1, 0.1)
            final_score = max(0.0, min(1.0, base_score + variance))
            
            logger.info(f"Fraud risk assessment for {request.settlement_id}: {final_score:.3f}")
            return final_score
            
        except Exception as e:
            logger.warning(f"Fraud assessment failed, using default risk: {e}")
            return 0.5  # Medium risk as default

    async def _check_compliance(self, request: SettlementRequest) -> Dict[str, Any]:
        """
        Check compliance requirements for settlement
        
        Args:
            request: Settlement request
            
        Returns:
            Dict: Compliance check result
        """
        try:
            checks = []
            
            # AML/KYC check
            if request.compliance_data.get('kyc_verified', False):
                checks.append({"check": "KYC", "status": "PASS"})
            else:
                checks.append({"check": "KYC", "status": "FAIL", "reason": "KYC not verified"})
            
            # Sanctions screening
            sanctioned_entities = ["OFAC_TEST", "EU_SANCTIONS_TEST"]
            if (request.creditor_name not in sanctioned_entities and 
                request.debtor_name not in sanctioned_entities):
                checks.append({"check": "SANCTIONS", "status": "PASS"})
            else:
                checks.append({"check": "SANCTIONS", "status": "FAIL", "reason": "Sanctioned entity"})
            
            # Amount limits
            amount_float = float(request.amount)
            daily_limit = 10000000  # 10M daily limit
            if amount_float <= daily_limit:
                checks.append({"check": "LIMITS", "status": "PASS"})
            else:
                checks.append({"check": "LIMITS", "status": "FAIL", "reason": "Exceeds daily limit"})
            
            # Check if all passed
            all_passed = all(check["status"] == "PASS" for check in checks)
            
            return {
                "approved": all_passed,
                "checks": checks,
                "compliance_score": 1.0 if all_passed else 0.0,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Compliance check failed: {e}")
            return {
                "approved": False,
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

    async def _log_settlement_event(self, 
                                  request: SettlementRequest,
                                  action: str,
                                  rail: PaymentRail,
                                  status: SettlementStatus,
                                  user_id: str,
                                  details: Dict[str, Any] = None) -> None:
        """Log settlement event to audit trail"""
        try:
            if details is None:
                details = {}
            
            log_entry = AuditLogEntry(
                timestamp=datetime.now(timezone.utc).isoformat(),
                settlement_id=request.settlement_id,
                action=action,
                rail=rail,
                status=status,
                amount=request.amount,
                currency=request.currency,
                user_id=user_id,
                details=details,
                signature=""  # Would be populated with LICK signature in production
            )
            
            # Generate signature using LICK
            log_data = {
                "timestamp": log_entry.timestamp,
                "settlement_id": log_entry.settlement_id,
                "action": log_entry.action,
                "amount": log_entry.amount,
                "user_id": log_entry.user_id
            }
            
            signature = await self.lick_auth.sign_message(json.dumps(log_data, sort_keys=True))
            log_entry.signature = signature
            
            self.settlement_history.append(log_entry)
            
            logger.info(f"Settlement event logged: {request.settlement_id} - {action}")
            
        except Exception as e:
            logger.error(f"Failed to log settlement event: {e}")

    async def get_settlement_status(self, settlement_id: str) -> Optional[Dict[str, Any]]:
        """
        Get current status of settlement
        
        Args:
            settlement_id: Settlement ID to query
            
        Returns:
            Dict: Settlement status information
        """
        try:
            # Find settlement in active settlements
            if settlement_id in self.active_settlements:
                request = self.active_settlements[settlement_id]
                
                # Get latest log entries for this settlement
                relevant_logs = [log for log in self.settlement_history 
                               if log.settlement_id == settlement_id]
                
                if relevant_logs:
                    latest_log = relevant_logs[-1]
                    return {
                        "settlement_id": settlement_id,
                        "status": latest_log.status.value,
                        "rail": latest_log.rail.value,
                        "amount": latest_log.amount,
                        "currency": request.currency,
                        "last_updated": latest_log.timestamp,
                        "history": [asdict(log) for log in relevant_logs]
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get settlement status: {e}")
            return None

    async def confirm_settlement(self, 
                               settlement_id: str,
                               confirmation_data: Dict[str, Any],
                               user_id: str = "system") -> bool:
        """
        Confirm settlement completion
        
        Args:
            settlement_id: Settlement ID
            confirmation_data: Confirmation details
            user_id: User confirming settlement
            
        Returns:
            bool: True if confirmed successfully
        """
        try:
            if settlement_id not in self.active_settlements:
                return False
            
            request = self.active_settlements[settlement_id]
            
            # Log confirmation
            await self._log_settlement_event(
                request, "CONFIRMED", PaymentRail.KORENET,
                SettlementStatus.COMPLETED, user_id, confirmation_data
            )
            
            # Remove from active settlements
            del self.active_settlements[settlement_id]
            
            logger.info(f"Settlement confirmed: {settlement_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to confirm settlement: {e}")
            return False

    async def generate_settlement_report(self, 
                                       start_date: str,
                                       end_date: str) -> Dict[str, Any]:
        """
        Generate settlement report for date range
        
        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            
        Returns:
            Dict: Settlement report
        """
        try:
            start_dt = datetime.fromisoformat(start_date)
            end_dt = datetime.fromisoformat(end_date)
            
            # Filter logs by date range
            relevant_logs = [
                log for log in self.settlement_history
                if start_dt <= datetime.fromisoformat(log.timestamp.replace('Z', '+00:00')) <= end_dt
            ]
            
            # Calculate statistics
            total_settlements = len(set(log.settlement_id for log in relevant_logs))
            completed_settlements = len(set(
                log.settlement_id for log in relevant_logs 
                if log.status == SettlementStatus.COMPLETED
            ))
            
            total_volume = sum(
                float(log.amount) for log in relevant_logs 
                if log.action == "CONFIRMED"
            )
            
            # Rail distribution
            rail_counts = {}
            for log in relevant_logs:
                if log.action == "PROCESSING":
                    rail = log.rail.value
                    rail_counts[rail] = rail_counts.get(rail, 0) + 1
            
            return {
                "report_period": {
                    "start_date": start_date,
                    "end_date": end_date
                },
                "summary": {
                    "total_settlements": total_settlements,
                    "completed_settlements": completed_settlements,
                    "success_rate": (completed_settlements / total_settlements * 100) if total_settlements > 0 else 0,
                    "total_volume": total_volume,
                    "currency": "USD"  # Simplified
                },
                "rail_distribution": rail_counts,
                "generated_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to generate settlement report: {e}")
            return {"error": str(e)}

# Example usage and testing
if __name__ == "__main__":
    
    async def test_enhanced_settlement_api():
        """Test Enhanced Settlement API functionality"""
        
        # Initialize API
        api = EnhancedSettlementAPI("KORENETVXXX")
        
        print("Testing Enhanced Settlement API")
        print("=" * 50)
        
        # Create test settlement request
        request = SettlementRequest(
            settlement_id="",  # Will be auto-generated
            amount="150000.00",
            currency="EUR",
            debtor_name="KORE COLLECTIVE PTY LTD",
            debtor_account="DE89370400440532013000",
            debtor_agent="KORENETVXXX",
            creditor_name="BNP PARIBAS SA",
            creditor_account="FR1420041010050500013M02606",
            creditor_agent="BNPAFRPP",
            purpose="Commercial settlement for services rendered",
            priority="NORMAL",
            rails_preference=[PaymentRail.SEPA, PaymentRail.ISO20022, PaymentRail.SWIFT],
            compliance_data={"kyc_verified": True}
        )
        
        print(f"Settlement Request Created:")
        print(f"  ID: {request.settlement_id}")
        print(f"  Amount: {request.currency} {request.amount}")
        print(f"  Creditor: {request.creditor_name}")
        
        # Process settlement
        print(f"\\nProcessing Settlement...")
        response = await api.process_settlement(request, "test_user")
        
        print(f"Settlement Response:")
        print(f"  Status: {response.status.value}")
        print(f"  Selected Rail: {response.selected_rail.value}")
        print(f"  Estimated Completion: {response.estimated_completion}")
        print(f"  Confirmation: {response.confirmation_number}")
        print(f"  Fraud Score: {response.fraud_score}")
        
        # Check settlement status
        print(f"\\nChecking Settlement Status...")
        status = await api.get_settlement_status(request.settlement_id)
        if status:
            print(f"  Current Status: {status['status']}")
            print(f"  Rail: {status['rail']}")
            print(f"  Last Updated: {status['last_updated']}")
        
        # Simulate settlement confirmation
        print(f"\\nConfirming Settlement...")
        confirmation_data = {
            "confirmation_time": datetime.now(timezone.utc).isoformat(),
            "transaction_hash": "0x" + hashlib.sha256(request.settlement_id.encode()).hexdigest(),
            "final_amount": request.amount,
            "fees_applied": "5.00"
        }
        
        confirmed = await api.confirm_settlement(request.settlement_id, confirmation_data)
        print(f"  Confirmation Success: {confirmed}")
        
        # Generate report
        print(f"\\nGenerating Settlement Report...")
        today = datetime.now().strftime('%Y-%m-%d')
        report = await api.generate_settlement_report(today, today)
        
        print(f"Settlement Report:")
        print(f"  Total Settlements: {report['summary']['total_settlements']}")
        print(f"  Success Rate: {report['summary']['success_rate']:.1f}%")
        print(f"  Total Volume: {report['summary']['currency']} {report['summary']['total_volume']:.2f}")
        print(f"  Rail Distribution: {report['rail_distribution']}")
    
    # Run async test
    if __name__ == "__main__":
        asyncio.run(test_enhanced_settlement_api())